"""Mermaid diagram renderer for normalized and anonymized topology graphs."""

from __future__ import annotations

from sinapse.graph.schema import AnonymizedNode, AnonymizedTopologyGraph, TopologyGraph


def _mermaid_node_id(node_id: str) -> str:
    """Convert a graph node ID (e.g., ``node-001``) into a valid Mermaid identifier."""
    return node_id.replace("-", "_")


def render_mermaid(graph: TopologyGraph | AnonymizedTopologyGraph) -> str:
    """Render a topology graph as a deterministic Mermaid ``graph LR`` diagram."""
    lines: list[str] = ["graph LR"]

    for node in graph.nodes:
        mermaid_id = _mermaid_node_id(node.id)
        if isinstance(node, AnonymizedNode):
            label = node.label
        else:
            label = node.hostname
            if node.mgmt_ip:
                label = f"{label} ({node.mgmt_ip})"
        if not node.discovered:
            label = f"{label} [undiscovered]"
        safe_label = label.replace('"', "'")
        lines.append(f'    {mermaid_id}["{safe_label}"]')

    for link in graph.links:
        src = _mermaid_node_id(link.source_node_id)
        dst = _mermaid_node_id(link.target_node_id)
        target_if = link.target_interface or "?"
        edge_label = f"{link.source_interface} -- {target_if} ({link.protocol})"
        safe_edge = edge_label.replace('"', "'")
        lines.append(f'    {src} ---|"{safe_edge}"| {dst}')

    return "\n".join(lines) + "\n"
