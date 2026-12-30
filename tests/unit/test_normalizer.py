"""Unit tests for topology graph normalization and anonymization."""

from __future__ import annotations

from sinapse.discovery.models import (
    DeviceFacts,
    InterfaceRecord,
    NeighborRecord,
    RawDiscoveryResult,
)
from sinapse.graph import anonymize_graph, build_topology_graph, render_mermaid


def _sample_discovery() -> RawDiscoveryResult:
    r1 = DeviceFacts(
        mgmt_ip="172.20.20.11",
        hostname="core-r1.corp.internal",
        platform="linux",
        os_version="FRR 10.1.0",
        interfaces=(
            InterfaceRecord(
                name="eth1",
                admin_up=True,
                oper_up=True,
                ip_addresses=("10.0.12.1/30",),
                description="uplink-to-core-r2",
            ),
        ),
        neighbors=(
            NeighborRecord(
                local_interface="eth1",
                remote_hostname="core-r2.corp.internal",
                remote_interface="eth1",
                remote_mgmt_ip="172.20.20.12",
            ),
        ),
        ospf_neighbor_count=1,
    )
    r2 = DeviceFacts(
        mgmt_ip="172.20.20.12",
        hostname="core-r2.corp.internal",
        platform="linux",
        os_version="FRR 10.1.0",
        interfaces=(
            InterfaceRecord(
                name="eth1",
                admin_up=True,
                oper_up=True,
                ip_addresses=("10.0.12.2/30",),
                description="uplink-to-core-r1",
            ),
        ),
        neighbors=(
            NeighborRecord(
                local_interface="eth1",
                remote_hostname="core-r1.corp.internal",
                remote_interface="eth1",
                remote_mgmt_ip="172.20.20.11",
            ),
        ),
        ospf_neighbor_count=1,
    )
    return RawDiscoveryResult(seed_ips=["172.20.20.11"], devices=[r2, r1])


def test_normalizer_deduplicates_bidirectional_links_and_sorts_deterministically() -> None:
    graph = build_topology_graph(_sample_discovery())

    assert [n.hostname for n in graph.nodes] == [
        "core-r1.corp.internal",
        "core-r2.corp.internal",
    ]
    assert [n.id for n in graph.nodes] == ["node-001", "node-002"]
    assert len(graph.links) == 1
    assert graph.links[0].id == "link-001"


def test_anonymizer_strips_hostnames_ips_and_descriptions() -> None:
    graph = build_topology_graph(_sample_discovery())
    anon_graph, redaction_map = anonymize_graph(graph)
    serialized = anon_graph.model_dump_json()

    assert "core-r1" not in serialized
    assert "core-r2" not in serialized
    assert "172.20.20.11" not in serialized
    assert "10.0.12.1" not in serialized
    assert "uplink-to-core" not in serialized

    # Both ends of the /30 link should share the same anonymized subnet token.
    r1_tokens = anon_graph.nodes[0].interfaces[0].subnet_tokens
    r2_tokens = anon_graph.nodes[1].interfaces[0].subnet_tokens
    assert r1_tokens == r2_tokens == ["subnet-001"]
    assert redaction_map["subnet-001"] == "10.0.12.0/30"


def test_render_mermaid_outputs_nodes_and_edges() -> None:
    graph = build_topology_graph(_sample_discovery())
    diagram = render_mermaid(graph)

    assert diagram.startswith("graph LR\n")
    assert 'node_001["core-r1.corp.internal (172.20.20.11)"]' in diagram
    assert 'node_002["core-r2.corp.internal (172.20.20.12)"]' in diagram
    assert 'node_001 ---|"eth1 -- eth1 (lldp)"| node_002' in diagram

    anon_graph, _ = anonymize_graph(graph)
    anon_diagram = render_mermaid(anon_graph)
    assert "core-r1" not in anon_diagram
    assert 'node_001["device-001"]' in anon_diagram
