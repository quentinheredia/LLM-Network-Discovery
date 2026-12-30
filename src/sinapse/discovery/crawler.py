"""Seed-and-crawl network discovery engine.

Handles:
- Cycles (e.g., r1 -> r2 -> r3 -> r1) via visited sets of IPs and hostnames.
- Max crawl depth and max device count limits.
- CIDR scope enforcement (never SSH to an IP outside ``allowed_cidrs``).
- Graceful error isolation: a failed/unreachable neighbor records a ``CrawlError``
  without aborting the rest of the crawl.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network

from sinapse.discovery.models import CrawlError, DeviceFacts, RawDiscoveryResult
from sinapse.discovery.parsers import (
    parse_frr_interfaces,
    parse_frr_ospf_neighbor_count,
    parse_lldpctl_neighbors,
)
from sinapse.discovery.session import ReadOnlySession

SessionFactory = Callable[[str], ReadOnlySession]

_CMD_HOSTNAME = "hostname"
_CMD_VERSION = 'vtysh -c "show version"'
_CMD_INTERFACES = 'vtysh -c "show interface json"'
_CMD_LLDP = "lldpctl -f json"
_CMD_OSPF_NEIGHBORS = 'vtysh -c "show ip ospf neighbor json"'


class NetworkCrawler:
    """Breadth-first seed-and-crawl discovery engine."""

    def __init__(
        self,
        session_factory: SessionFactory,
        allowed_cidrs: list[str],
        max_depth: int = 3,
        max_devices: int = 50,
    ) -> None:
        self.session_factory = session_factory
        self.allowed_networks: list[IPv4Network | IPv6Network] = [
            ip_network(cidr, strict=False) for cidr in allowed_cidrs
        ]
        self.max_depth = max_depth
        self.max_devices = max_devices

    def is_in_scope(self, ip: str) -> bool:
        """Return True if ``ip`` is a valid IP inside ``self.allowed_networks``."""
        try:
            addr = ip_address(ip)
        except ValueError:
            return False
        return any(addr.version == net.version and addr in net for net in self.allowed_networks)

    def discover_device(self, ip: str, depth: int) -> DeviceFacts:
        """Connect to a single device, run read-only commands, and parse ``DeviceFacts``."""
        with self.session_factory(ip) as session:
            hostname = session.run_readonly(_CMD_HOSTNAME).strip() or ip
            raw_version = session.run_readonly(_CMD_VERSION).strip()
            os_version = raw_version.splitlines()[0].strip() if raw_version else None
            interfaces = parse_frr_interfaces(session.run_readonly(_CMD_INTERFACES))
            neighbors = parse_lldpctl_neighbors(session.run_readonly(_CMD_LLDP))
            ospf_neighbor_count = parse_frr_ospf_neighbor_count(
                session.run_readonly(_CMD_OSPF_NEIGHBORS)
            )
            platform = session.device_type

        return DeviceFacts(
            mgmt_ip=ip,
            hostname=hostname,
            platform=platform,
            os_version=os_version,
            interfaces=interfaces,
            neighbors=neighbors,
            ospf_neighbor_count=ospf_neighbor_count,
            crawl_depth=depth,
        )

    def crawl(self, seed_ips: list[str]) -> RawDiscoveryResult:
        """Perform a bounded BFS crawl starting from ``seed_ips``."""
        result = RawDiscoveryResult(seed_ips=list(seed_ips))
        queue: deque[tuple[str, int]] = deque()
        seen_ips: set[str] = set()
        seen_hostnames: set[str] = set()

        for seed in seed_ips:
            if not self.is_in_scope(seed):
                result.errors.append(
                    CrawlError(
                        target_ip=seed,
                        stage="scope",
                        message="Seed IP is outside allowed CIDRs",
                    )
                )
                continue
            if seed not in seen_ips:
                seen_ips.add(seed)
                queue.append((seed, 0))

        while queue and len(result.devices) < self.max_devices:
            target_ip, depth = queue.popleft()
            try:
                facts = self.discover_device(target_ip, depth)
            except Exception as exc:
                result.errors.append(
                    CrawlError(
                        target_ip=target_ip,
                        stage="discover",
                        message=str(exc),
                    )
                )
                continue

            hostname_key = facts.hostname.lower()
            if hostname_key in seen_hostnames:
                continue
            seen_hostnames.add(hostname_key)
            result.devices.append(facts)

            if depth >= self.max_depth:
                continue

            for neighbor in facts.neighbors:
                next_ip = neighbor.remote_mgmt_ip
                if not next_ip or next_ip in seen_ips:
                    continue
                if neighbor.remote_hostname.lower() in seen_hostnames:
                    continue
                if not self.is_in_scope(next_ip):
                    continue
                seen_ips.add(next_ip)
                queue.append((next_ip, depth + 1))

        return result
