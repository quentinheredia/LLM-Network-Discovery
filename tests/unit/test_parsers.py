"""Unit tests for FRR and LLDP output parsers."""

from __future__ import annotations

import json

from sinapse.discovery.parsers import (
    parse_frr_interfaces,
    parse_frr_ospf_neighbor_count,
    parse_lldpctl_neighbors,
)


def test_parse_frr_interfaces() -> None:
    raw = json.dumps(
        {
            "eth2": {
                "administrativeStatus": "up",
                "operationalStatus": "down",
                "ipAddresses": [{"address": "10.0.13.1/30"}],
                "hardwareAddress": "02:42:ac:14:14:02",
                "interfaceDescription": "to-r3",
            },
            "eth1": {
                "administrativeStatus": "up",
                "operationalStatus": "up",
                "ipAddresses": [{"address": "10.0.12.1/30"}],
                "description": "to-r2",
            },
        }
    )

    interfaces = parse_frr_interfaces(raw)
    assert [i.name for i in interfaces] == ["eth1", "eth2"]
    assert interfaces[0].admin_up is True
    assert interfaces[0].oper_up is True
    assert interfaces[0].ip_addresses == ("10.0.12.1/30",)
    assert interfaces[0].description == "to-r2"
    assert interfaces[1].oper_up is False
    assert interfaces[1].mac_address == "02:42:ac:14:14:02"
    assert interfaces[1].description == "to-r3"


def test_parse_lldpctl_neighbors_handles_single_dict_and_list_mgmt_ip() -> None:
    raw = json.dumps(
        {
            "lldp": {
                "interface": {
                    "eth1": {
                        "chassis": {"r2": {"mgmt-ip": ["172.20.20.12", "fe80::1"]}},
                        "port": {"id": {"value": "eth1"}},
                    }
                }
            }
        }
    )

    neighbors = parse_lldpctl_neighbors(raw)
    assert len(neighbors) == 1
    assert neighbors[0].local_interface == "eth1"
    assert neighbors[0].remote_hostname == "r2"
    assert neighbors[0].remote_interface == "eth1"
    assert neighbors[0].remote_mgmt_ip == "172.20.20.12"
    assert neighbors[0].protocol == "lldp"


def test_parse_frr_ospf_neighbor_count() -> None:
    raw = json.dumps(
        {
            "neighbors": {
                "10.255.0.2": [{"state": "Full/DR"}],
                "10.255.0.3": [{"state": "Full/Backup"}, {"state": "Full/DR"}],
            }
        }
    )
    assert parse_frr_ospf_neighbor_count(raw) == 3
    assert parse_frr_ospf_neighbor_count(json.dumps({})) == 0
