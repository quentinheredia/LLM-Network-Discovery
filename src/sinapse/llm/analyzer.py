"""Topology analyzer that enforces evidence citations against the input graph."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from sinapse.graph.schema import AnonymizedTopologyGraph
from sinapse.llm.client import LLMClient
from sinapse.llm.prompts import SYSTEM_PROMPT, build_user_prompt


class EvidenceVerificationError(ValueError):
    """Raised when an LLM finding cites missing or non-existent graph evidence."""


class Finding(BaseModel):
    """A single evidence-backed finding returned by the LLM."""

    title: str
    severity: Literal["info", "warning", "critical"] = "info"
    description: str
    evidence_ids: list[str] = Field(min_length=1)


class AnalysisReport(BaseModel):
    """Structured LLM analysis report verified against graph evidence IDs."""

    summary: str
    findings: list[Finding] = Field(default_factory=list)


class TopologyAnalyzer:
    """Runs LLM analysis on an ``AnonymizedTopologyGraph`` and verifies all citations."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def analyze(self, graph: AnonymizedTopologyGraph) -> AnalysisReport:
        """Analyze ``graph`` and ensure every finding cites valid evidence IDs."""
        raw_json = self.client.complete_json(SYSTEM_PROMPT, build_user_prompt(graph))
        report = AnalysisReport.model_validate_json(raw_json)
        self._verify_evidence(graph, report)
        return report

    @staticmethod
    def _verify_evidence(graph: AnonymizedTopologyGraph, report: AnalysisReport) -> None:
        valid_ids = graph.evidence_ids()
        for finding in report.findings:
            unknown = [eid for eid in finding.evidence_ids if eid not in valid_ids]
            if unknown:
                raise EvidenceVerificationError(
                    f"Finding {finding.title!r} cited unknown evidence IDs: {unknown}"
                )
