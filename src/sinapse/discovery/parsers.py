"""Structured output parsers for FRR / Linux read-only commands."""

from __future__ import annotations

import json
from typing import Any

from sinapse.discovery.models import InterfaceRecord, NeighborRecord


def parse_frr_interfaces(raw_json: str) -> tuple[InterfaceRecord, ...]:
    """Parse ``vtysh -c "show interface json"`` output into ``InterfaceRecord`` tuples."""
    data: dict[str, Any] = json.loads(raw_json)
    records: list[InterfaceRecord] = []

    for if_name, info in sorted(data.items()):
        if not isinstance(info, dict):
            continue
        ips = tuple(
            addr["address"]
            for addr in info.get("ipAddresses", [])
            if isinstance(addr, dict) and "address" in addr
        )
        records.append(
            InterfaceRecord(
                name=if_name,
                admin_up=str(info.get("administrativeStatus", "")).lower() == "up",
                oper_up=str(info.get("operationalStatus", "")).lower() == "up",
                ip_addresses=ips,
                mac_address=info.get("hardwareAddress"),
                description=info.get("interfaceDescription") or info.get("description"),
            )
        )
    return tuple(records)


def parse_lldpctl_neighbors(raw_json: str) -> tuple[NeighborRecord, ...]:
    """Parse ``lldpctl -f json`` output into ``NeighborRecord`` tuples."""
    data: dict[str, Any] = json.loads(raw_json)
    lldp = data.get("lldp", {})
    interfaces = lldp.get("interface", [])
    if isinstance(interfaces, dict):
        interfaces = [interfaces]

    neighbors: list[NeighborRecord] = []
    for entry in interfaces:
        if not isinstance(entry, dict):
            continue
        for local_if, details in entry.items():
            if not isinstance(details, dict):
                continue
            chassis_block = details.get("chassis", {})
            remote_hostname = next(iter(chassis_block.keys()), "unknown")
            chassis_info = chassis_block.get(remote_hostname, {})
            mgmt_ip = chassis_info.get("mgmt-ip")
            if isinstance(mgmt_ip, list):
                mgmt_ip = mgmt_ip[0] if mgmt_ip else None

            port_block = details.get("port", {})
            remote_if = None
            if isinstance(port_block, dict):
                port_id = port_block.get("id", {})
                if isinstance(port_id, dict):
                    remote_if = port_id.get("value")
                if not remote_if:
                    remote_if = port_block.get("descr")

            neighbors.append(
                NeighborRecord(
                    local_interface=local_if,
                    remote_hostname=remote_hostname,
                    remote_interface=remote_if,
                    remote_mgmt_ip=mgmt_ip,
                    protocol="lldp",
                )
            )
    return tuple(neighbors)


def parse_frr_ospf_neighbor_count(raw_json: str) -> int:
    """Count OSPF neighbors from ``vtysh -c "show ip ospf neighbor json"``."""
    data: dict[str, Any] = json.loads(raw_json)
    neighbors = data.get("neighbors", {})
    if not isinstance(neighbors, dict):
        return 0
    return sum(len(entries) for entries in neighbors.values() if isinstance(entries, list))
