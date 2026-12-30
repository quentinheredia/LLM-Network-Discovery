"""Prompt templates enforcing evidence-backed network topology analysis."""

from __future__ import annotations

from sinapse.graph.schema import AnonymizedTopologyGraph

SYSTEM_PROMPT = """\
You are a network architecture analyst reviewing an ANONYMIZED topology graph.
Rules:
1. Base every claim strictly on the provided JSON graph. Do not invent devices, IPs, or links.
2. Return valid JSON matching this exact schema:
   {
     "summary": "Plain-language overview of the topology",
     "findings": [
       {
         "title": "Short finding title",
         "severity": "info | warning | critical",
         "description": "Concise explanation",
         "evidence_ids": ["node-001", "link-001"]
       }
     ]
   }
3. Every finding MUST include at least one valid ID from the graph (node, interface, or link ID)
   in `evidence_ids`. Findings without valid evidence IDs will be rejected.
"""


def build_user_prompt(graph: AnonymizedTopologyGraph) -> str:
    """Serialize an ``AnonymizedTopologyGraph`` into the LLM user prompt."""
    return (
        "Analyze the following anonymized network topology graph for connectivity, "
        "redundancy, interface anomalies (e.g., admin-up/oper-down), and undiscovered edges.\n\n"
        f"GRAPH_JSON:\n{graph.model_dump_json(indent=2)}"
    )
