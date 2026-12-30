"""SSH/Netmiko discovery package."""

from sinapse.discovery.crawler import NetworkCrawler
from sinapse.discovery.models import (
    CrawlError,
    DeviceFacts,
    InterfaceRecord,
    NeighborRecord,
    RawDiscoveryResult,
)
from sinapse.discovery.session import NetmikoReadOnlySession, ReadOnlySession

__all__ = [
    "CrawlError",
    "DeviceFacts",
    "InterfaceRecord",
    "NeighborRecord",
    "NetmikoReadOnlySession",
    "NetworkCrawler",
    "RawDiscoveryResult",
    "ReadOnlySession",
]
