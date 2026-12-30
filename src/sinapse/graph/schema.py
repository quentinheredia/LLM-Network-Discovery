"""Pydantic schemas for normalized and anonymized topology graphs.

Hard constraint (LLM Data Isolation):
- ``TopologyGraph`` contains real hostnames/IPs and stays local.
- ``AnonymizedTopologyGraph`` is the ONLY graph type accepted by ``sinapse.llm``.
- Every node, interface, and link carries a unique ``id`` that LLM findings must cite.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class InterfaceSummary(BaseModel):
    """Normalized interface metadata on a node."""

    id: str
    name: str
    admin_up: bool
    oper_up: bool
    ip_addresses: list[str] = Field(default_factory=list)
    description: str | None = None


class GraphNode(BaseModel):
    """A discovered (or inferred neighbor) network device."""

    id: str
    hostname: str
    mgmt_ip: str | None = None
    platform: str = "unknown"
    os_version: str | None = None
    discovered: bool = True
    ospf_neighbor_count: int = 0
    interfaces: list[InterfaceSummary] = Field(default_factory=list)


class GraphLink(BaseModel):
    """A deduplicated undirected link between two nodes."""

    id: str
    source_node_id: str
    source_interface: str
    target_node_id: str
    target_interface: str | None = None
    protocol: str = "lldp"


class TopologyGraph(BaseModel):
    """Normalized topology graph with real device identifiers (local only)."""

    schema_version: str = "1.0"
    nodes: list[GraphNode] = Field(default_factory=list)
    links: list[GraphLink] = Field(default_factory=list)
    crawl_error_count: int = 0

    def evidence_ids(self) -> set[str]:
        """Return every valid node, interface, and link ID in this graph."""
        ids: set[str] = set()
        for node in self.nodes:
            ids.add(node.id)
            for iface in node.interfaces:
                ids.add(iface.id)
        for link in self.links:
            ids.add(link.id)
        return ids


class AnonymizedInterface(BaseModel):
    """Anonymized interface view safe to pass to an LLM."""

    id: str
    name: str
    admin_up: bool
    oper_up: bool
    subnet_tokens: list[str] = Field(default_factory=list)


class AnonymizedNode(BaseModel):
    """Anonymized device node safe to pass to an LLM."""

    id: str
    label: str
    platform: str
    discovered: bool
    ospf_neighbor_count: int
    interfaces: list[AnonymizedInterface] = Field(default_factory=list)


class AnonymizedTopologyGraph(BaseModel):
    """Strict LLM input boundary: no hostnames, raw IPs, descriptions, or credentials."""

    schema_version: str = "1.0"
    anonymized: bool = True
    nodes: list[AnonymizedNode] = Field(default_factory=list)
    links: list[GraphLink] = Field(default_factory=list)
    crawl_error_count: int = 0

    def evidence_ids(self) -> set[str]:
        """Return every valid evidence ID the LLM is allowed to cite."""
        ids: set[str] = set()
        for node in self.nodes:
            ids.add(node.id)
            for iface in node.interfaces:
                ids.add(iface.id)
        for link in self.links:
            ids.add(link.id)
        return ids
