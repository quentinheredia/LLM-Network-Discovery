"""Raw discovery DTOs produced by the crawler and parsers.

These models stay strictly local and are NEVER passed directly to the LLM.
They are transformed into ``AnonymizedTopologyGraph`` by ``sinapse.graph``.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class InterfaceRecord:
    """A single interface observed on a device."""

    name: str
    admin_up: bool
    oper_up: bool
    ip_addresses: tuple[str, ...] = ()
    mac_address: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class NeighborRecord:
    """An adjacent device observed via LLDP, CDP, or routing protocol (e.g., OSPF)."""

    local_interface: str
    remote_hostname: str
    remote_interface: str | None = None
    remote_mgmt_ip: str | None = None
    protocol: str = "lldp"


@dataclass(frozen=True)
class DeviceFacts:
    """Raw structured facts collected from a single crawled device."""

    mgmt_ip: str
    hostname: str
    platform: str
    os_version: str | None = None
    interfaces: tuple[InterfaceRecord, ...] = ()
    neighbors: tuple[NeighborRecord, ...] = ()
    ospf_neighbor_count: int = 0
    crawl_depth: int = 0


@dataclass
class CrawlError:
    """Non-fatal error encountered while crawling a specific target."""

    target_ip: str
    stage: str
    message: str


@dataclass
class RawDiscoveryResult:
    """Complete output of a seed-and-crawl run."""

    seed_ips: list[str]
    devices: list[DeviceFacts] = field(default_factory=list)
    errors: list[CrawlError] = field(default_factory=list)
