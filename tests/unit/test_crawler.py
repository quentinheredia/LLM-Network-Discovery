"""Unit tests for the seed-and-crawl discovery engine."""

from __future__ import annotations

import json
from types import TracebackType

from sinapse.discovery.crawler import NetworkCrawler
from sinapse.safety.allowlist import CommandAllowList


class _FakeSession:
    """In-memory fake ReadOnlySession enforcing the real CommandAllowList."""

    def __init__(self, host: str, responses: dict[str, str], device_type: str = "linux") -> None:
        self.host = host
        self.device_type = device_type
        self._responses = responses
        self._allowlist = CommandAllowList.default()

    def __enter__(self) -> _FakeSession:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        return None

    def run_readonly(self, command: str) -> str:
        normalized = self._allowlist.validate(self.device_type, command)
        return self._responses[normalized]


def _device_responses(
    hostname: str,
    neighbors: list[tuple[str, str, str, str]],
    ospf_count: int = 1,
) -> dict[str, str]:
    """Build canned FRR/LLDP command outputs for a simulated router."""
    lldp_entries = [
        {
            local_if: {
                "chassis": {remote_host: {"mgmt-ip": remote_ip}},
                "port": {"id": {"value": remote_if}},
            }
        }
        for local_if, remote_host, remote_if, remote_ip in neighbors
    ]
    ospf_neighbors = {
        f"10.0.0.{idx + 1}": [{"state": "Full/DR"}] for idx in range(ospf_count)
    }
    return {
        "hostname": f"{hostname}\n",
        'vtysh -c "show version"': "FRRouting 10.1.0 (linux)\nCopyright 1996-2005\n",
        'vtysh -c "show interface json"': json.dumps(
            {
                "eth1": {
                    "administrativeStatus": "up",
                    "operationalStatus": "up",
                    "ipAddresses": [{"address": "10.0.12.1/30"}],
                }
            }
        ),
        "lldpctl -f json": json.dumps({"lldp": {"interface": lldp_entries}}),
        'vtysh -c "show ip ospf neighbor json"': json.dumps({"neighbors": ospf_neighbors}),
    }


def test_scope_check_enforces_allowed_cidrs() -> None:
    crawler = NetworkCrawler(
        session_factory=lambda _ip: (_ for _ in ()).throw(RuntimeError("not called")),
        allowed_cidrs=["172.20.20.0/24"],
    )
    assert crawler.is_in_scope("172.20.20.11") is True
    assert crawler.is_in_scope("8.8.8.8") is False
    assert crawler.is_in_scope("not-an-ip") is False


def test_crawl_handles_cycles_without_infinite_loop() -> None:
    """Verify r1 -> r2 -> r3 -> r1 visits each device exactly once."""
    topology = {
        "172.20.20.11": _device_responses(
            "r1",
            [
                ("eth1", "r2", "eth1", "172.20.20.12"),
                ("eth2", "r3", "eth2", "172.20.20.13"),
            ],
            ospf_count=2,
        ),
        "172.20.20.12": _device_responses(
            "r2",
            [
                ("eth1", "r1", "eth1", "172.20.20.11"),
                ("eth2", "r3", "eth1", "172.20.20.13"),
            ],
            ospf_count=2,
        ),
        "172.20.20.13": _device_responses(
            "r3",
            [
                ("eth1", "r2", "eth2", "172.20.20.12"),
                ("eth2", "r1", "eth2", "172.20.20.11"),
            ],
            ospf_count=2,
        ),
    }
    visited_calls: list[str] = []

    def factory(ip: str) -> _FakeSession:
        visited_calls.append(ip)
        return _FakeSession(ip, topology[ip])

    crawler = NetworkCrawler(
        session_factory=factory,
        allowed_cidrs=["172.20.20.0/24"],
        max_depth=5,
        max_devices=10,
    )
    result = crawler.crawl(["172.20.20.11"])

    assert sorted(d.hostname for d in result.devices) == ["r1", "r2", "r3"]
    assert len(visited_calls) == 3
    assert result.errors == []


def test_crawl_respects_max_depth_and_max_devices() -> None:
    """Verify crawl stops cleanly when max_depth or max_devices is reached."""
    chain = {
        "172.20.20.11": _device_responses("r1", [("eth1", "r2", "eth1", "172.20.20.12")]),
        "172.20.20.12": _device_responses("r2", [("eth2", "r3", "eth1", "172.20.20.13")]),
        "172.20.20.13": _device_responses("r3", [("eth2", "r4", "eth1", "172.20.20.14")]),
        "172.20.20.14": _device_responses("r4", []),
    }

    depth_limited = NetworkCrawler(
        session_factory=lambda ip: _FakeSession(ip, chain[ip]),
        allowed_cidrs=["172.20.20.0/24"],
        max_depth=1,
        max_devices=10,
    )
    depth_result = depth_limited.crawl(["172.20.20.11"])
    assert [d.hostname for d in depth_result.devices] == ["r1", "r2"]

    device_limited = NetworkCrawler(
        session_factory=lambda ip: _FakeSession(ip, chain[ip]),
        allowed_cidrs=["172.20.20.0/24"],
        max_depth=5,
        max_devices=2,
    )
    device_result = device_limited.crawl(["172.20.20.11"])
    assert [d.hostname for d in device_result.devices] == ["r1", "r2"]


def test_crawl_isolates_unreachable_device_errors() -> None:
    """Verify a failed SSH target records a CrawlError without aborting healthy peers."""
    topology = {
        "172.20.20.11": _device_responses(
            "r1",
            [
                ("eth1", "r2", "eth1", "172.20.20.12"),
                ("eth2", "r3", "eth1", "172.20.20.13"),
            ],
        ),
        "172.20.20.13": _device_responses("r3", []),
    }

    def factory(ip: str) -> _FakeSession:
        if ip == "172.20.20.12":
            raise ConnectionError("SSH timeout to 172.20.20.12")
        return _FakeSession(ip, topology[ip])

    crawler = NetworkCrawler(
        session_factory=factory,
        allowed_cidrs=["172.20.20.0/24"],
    )
    result = crawler.crawl(["172.20.20.11"])

    assert [d.hostname for d in result.devices] == ["r1", "r3"]
    assert len(result.errors) == 1
    assert result.errors[0].target_ip == "172.20.20.12"
    assert result.errors[0].stage == "discover"


def test_crawl_skips_out_of_scope_neighbors_and_seeds() -> None:
    """Verify out-of-scope neighbors are never SSHed to and out-of-scope seeds record errors."""
    topology = {
        "172.20.20.11": _device_responses(
            "r1",
            [("eth1", "isp-edge", "eth0", "8.8.8.8")],
        ),
    }
    attempted_ips: list[str] = []

    def factory(ip: str) -> _FakeSession:
        attempted_ips.append(ip)
        return _FakeSession(ip, topology[ip])

    crawler = NetworkCrawler(
        session_factory=factory,
        allowed_cidrs=["172.20.20.0/24"],
    )
    result = crawler.crawl(["172.20.20.11", "192.0.2.1"])

    assert attempted_ips == ["172.20.20.11"]
    assert [d.hostname for d in result.devices] == ["r1"]
    assert len(result.errors) == 1
    assert result.errors[0].target_ip == "192.0.2.1"
    assert result.errors[0].stage == "scope"
