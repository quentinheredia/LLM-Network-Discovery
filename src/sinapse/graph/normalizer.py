"""Graph normalization: canonical node IDs and undirected link deduplication."""

from __future__ import annotations

from sinapse.discovery.models import RawDiscoveryResult
from sinapse.graph.schema import GraphLink, GraphNode, InterfaceSummary, TopologyGraph


def build_topology_graph(result: RawDiscoveryResult) -> TopologyGraph:
    """Convert a ``RawDiscoveryResult`` into a deduplicated ``TopologyGraph``."""
    # Sort deterministically by hostname so IDs are reproducible across runs.
    sorted_devices = sorted(result.devices, key=lambda d: (d.hostname.lower(), d.mgmt_ip))

    hostname_to_id: dict[str, str] = {}
    ip_to_id: dict[str, str] = {}
    nodes: list[GraphNode] = []

    for idx, device in enumerate(sorted_devices, start=1):
        node_id = f"node-{idx:03d}"
        hostname_to_id[device.hostname.lower()] = node_id
        ip_to_id[device.mgmt_ip] = node_id

        interfaces = [
            InterfaceSummary(
                id=f"{node_id}:if:{iface.name}",
                name=iface.name,
                admin_up=iface.admin_up,
                oper_up=iface.oper_up,
                ip_addresses=list(iface.ip_addresses),
                description=iface.description,
            )
            for iface in sorted(device.interfaces, key=lambda i: i.name)
        ]

        nodes.append(
            GraphNode(
                id=node_id,
                hostname=device.hostname,
                mgmt_ip=device.mgmt_ip,
                platform=device.platform,
                os_version=device.os_version,
                discovered=True,
                ospf_neighbor_count=device.ospf_neighbor_count,
                interfaces=interfaces,
            )
        )

    # Collect inferred (undiscovered) neighbor nodes and deduplicate bidirectional links.
    seen_link_keys: set[tuple[tuple[str, str], tuple[str, str]]] = set()
    links: list[GraphLink] = []

    for device in sorted_devices:
        src_id = hostname_to_id[device.hostname.lower()]
        for neighbor in device.neighbors:
            dst_id = hostname_to_id.get(neighbor.remote_hostname.lower())
            if dst_id is None and neighbor.remote_mgmt_ip:
                dst_id = ip_to_id.get(neighbor.remote_mgmt_ip)

            if dst_id is None:
                dst_id = f"node-{len(nodes) + 1:03d}"
                hostname_to_id[neighbor.remote_hostname.lower()] = dst_id
                if neighbor.remote_mgmt_ip:
                    ip_to_id[neighbor.remote_mgmt_ip] = dst_id
                nodes.append(
                    GraphNode(
                        id=dst_id,
                        hostname=neighbor.remote_hostname,
                        mgmt_ip=neighbor.remote_mgmt_ip,
                        discovered=False,
                    )
                )

            ep_a = (src_id, neighbor.local_interface)
            ep_b = (dst_id, neighbor.remote_interface or "unknown")
            canonical_key = (ep_a, ep_b) if ep_a <= ep_b else (ep_b, ep_a)
            if canonical_key in seen_link_keys:
                continue
            seen_link_keys.add(canonical_key)

            link_id = f"link-{len(links) + 1:03d}"
            links.append(
                GraphLink(
                    id=link_id,
                    source_node_id=src_id,
                    source_interface=neighbor.local_interface,
                    target_node_id=dst_id,
                    target_interface=neighbor.remote_interface,
                    protocol=neighbor.protocol,
                )
            )

    return TopologyGraph(
        nodes=nodes,
        links=links,
        crawl_error_count=len(result.errors),
    )
