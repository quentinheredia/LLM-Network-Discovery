"""Unit tests for LLM topology analyzer and evidence verification."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from sinapse.graph.schema import AnonymizedNode, AnonymizedTopologyGraph, GraphLink
from sinapse.llm.analyzer import EvidenceVerificationError, TopologyAnalyzer
from sinapse.llm.client import MockLLMClient


class _StaticLLMClient:
    def __init__(self, payload: dict[str, object]) -> None:
        self._payload = payload

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        return json.dumps(self._payload)


def _sample_anon_graph() -> AnonymizedTopologyGraph:
    return AnonymizedTopologyGraph(
        nodes=[
            AnonymizedNode(
                id="node-001",
                label="device-001",
                platform="linux",
                discovered=True,
                ospf_neighbor_count=1,
            ),
            AnonymizedNode(
                id="node-002",
                label="device-002",
                platform="linux",
                discovered=True,
                ospf_neighbor_count=1,
            ),
        ],
        links=[
            GraphLink(
                id="link-001",
                source_node_id="node-001",
                source_interface="eth1",
                target_node_id="node-002",
                target_interface="eth1",
            )
        ],
    )


def test_mock_llm_analyzer_returns_verified_report() -> None:
    analyzer = TopologyAnalyzer(MockLLMClient())
    report = analyzer.analyze(_sample_anon_graph())

    assert "2 node(s)" in report.summary
    assert len(report.findings) == 1
    assert set(report.findings[0].evidence_ids).issubset(_sample_anon_graph().evidence_ids())


def test_analyzer_rejects_hallucinated_evidence_id() -> None:
    bad_client = _StaticLLMClient(
        {
            "summary": "Hallucinated finding",
            "findings": [
                {
                    "title": "Ghost router",
                    "severity": "warning",
                    "description": "Claims node-999 is down.",
                    "evidence_ids": ["node-999"],
                }
            ],
        }
    )
    analyzer = TopologyAnalyzer(bad_client)
    with pytest.raises(EvidenceVerificationError, match="node-999"):
        analyzer.analyze(_sample_anon_graph())


def test_analyzer_rejects_finding_without_evidence() -> None:
    empty_evidence_client = _StaticLLMClient(
        {
            "summary": "Missing evidence",
            "findings": [
                {
                    "title": "Unsupported claim",
                    "severity": "info",
                    "description": "No evidence cited.",
                    "evidence_ids": [],
                }
            ],
        }
    )
    analyzer = TopologyAnalyzer(empty_evidence_client)
    with pytest.raises(ValidationError):
        analyzer.analyze(_sample_anon_graph())
