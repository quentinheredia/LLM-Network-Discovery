"""Anonymization layer enforcing LLM data isolation.

Replaces real hostnames, IP prefixes, and interface descriptions with opaque tokens
while preserving topology structure and evidence IDs.
"""

from __future__ import annotations

from ipaddress import ip_interface

from sinapse.graph.schema import (
    AnonymizedInterface,
    AnonymizedNode,
    AnonymizedTopologyGraph,
    TopologyGraph,
)


def anonymize_graph(graph: TopologyGraph) -> tuple[AnonymizedTopologyGraph, dict[str, str]]:
    """Return an ``AnonymizedTopologyGraph`` and a local-only redaction map.

    The redaction map (``{token: real_value}``) must NEVER be sent to the LLM.
    """
    redaction_map: dict[str, str] = {}
    subnet_to_token: dict[str, str] = {}

    anon_nodes: list[AnonymizedNode] = []
    for idx, node in enumerate(graph.nodes, start=1):
        label = f"device-{idx:03d}"
        redaction_map[label] = node.hostname

        anon_interfaces: list[AnonymizedInterface] = []
        for iface in node.interfaces:
            subnet_tokens: list[str] = []
            for raw_ip in iface.ip_addresses:
                try:
                    net_str = str(ip_interface(raw_ip).network)
                except ValueError:
                    net_str = "invalid-prefix"
                if net_str not in subnet_to_token:
                    token = f"subnet-{len(subnet_to_token) + 1:03d}"
                    subnet_to_token[net_str] = token
                    redaction_map[token] = net_str
                subnet_tokens.append(subnet_to_token[net_str])

            anon_interfaces.append(
                AnonymizedInterface(
                    id=iface.id,
                    name=iface.name,
                    admin_up=iface.admin_up,
                    oper_up=iface.oper_up,
                    subnet_tokens=subnet_tokens,
                )
            )

        anon_nodes.append(
            AnonymizedNode(
                id=node.id,
                label=label,
                platform=node.platform,
                discovered=node.discovered,
                ospf_neighbor_count=node.ospf_neighbor_count,
                interfaces=anon_interfaces,
            )
        )

    anon_graph = AnonymizedTopologyGraph(
        schema_version=graph.schema_version,
        nodes=anon_nodes,
        links=list(graph.links),
        crawl_error_count=graph.crawl_error_count,
    )
    return anon_graph, redaction_map
