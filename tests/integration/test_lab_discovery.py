"""Integration test against the local FRR Containerlab topology.

Run only when ``lab/topology.clab.yml`` is deployed:
    pytest -m integration
"""

from __future__ import annotations

import pytest

from sinapse.discovery.crawler import NetworkCrawler
from sinapse.discovery.session import NetmikoReadOnlySession
from sinapse.graph import anonymize_graph, build_topology_graph
from sinapse.llm import MockLLMClient, TopologyAnalyzer


@pytest.mark.integration
def test_frr_triangle_discovery_end_to_end() -> None:
    """Crawl from r1 (172.20.20.11) and expect 3 discovered nodes and 3 deduplicated links."""
    crawler = NetworkCrawler(
        session_factory=lambda ip: NetmikoReadOnlySession(
            host=ip,
            username="readonly",
            password="sinapse-lab",  # noqa: S106
            device_type="linux",
        ),
        allowed_cidrs=["172.20.20.0/24"],
        max_depth=3,
        max_devices=10,
    )

    result = crawler.crawl(["172.20.20.11"])
    graph = build_topology_graph(result)
    anon_graph, _ = anonymize_graph(graph)
    report = TopologyAnalyzer(MockLLMClient()).analyze(anon_graph)

    assert sorted(n.hostname for n in graph.nodes) == ["r1", "r2", "r3"]
    assert all(n.discovered for n in graph.nodes)
    assert len(graph.links) == 3
    assert result.errors == []
    assert "3 node(s)" in report.summary
