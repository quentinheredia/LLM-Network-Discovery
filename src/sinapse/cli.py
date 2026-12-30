"""Command-line entry point for Sinapse LLM Network Discovery."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from sinapse.config import Settings
from sinapse.discovery.crawler import NetworkCrawler
from sinapse.discovery.session import NetmikoReadOnlySession
from sinapse.graph import anonymize_graph, build_topology_graph, render_mermaid
from sinapse.llm import GeminiLLMClient, LLMClient, MockLLMClient, OllamaLLMClient, TopologyAnalyzer

app = typer.Typer(help="Sinapse: strictly read-only SSH network discovery & LLM analysis.")
console = Console()


def _build_llm_client(settings: Settings) -> LLMClient:
    if settings.llm_provider == "ollama":
        return OllamaLLMClient(model=settings.llm_model, base_url=settings.ollama_base_url)
    if settings.llm_provider == "gemini":
        return GeminiLLMClient(
            api_key=settings.gemini_api_key.get_secret_value(),
            model=settings.llm_model,
        )
    return MockLLMClient()


@app.command()
def discover(
    seeds: Annotated[
        list[str],
        typer.Option(..., "--seed", "-s", help="Seed management IP(s) to crawl."),
    ],
    output_dir: Annotated[
        Path,
        typer.Option("--output", "-o", help="Output directory."),
    ] = Path("output"),
    no_llm: Annotated[
        bool,
        typer.Option("--no-llm", help="Skip LLM analysis and output graph only."),
    ] = False,
) -> None:
    """Run read-only discovery from seed IP(s), build the graph, and optionally analyze it."""
    settings = Settings()
    output_dir.mkdir(parents=True, exist_ok=True)

    crawler = NetworkCrawler(
        session_factory=lambda ip: NetmikoReadOnlySession(
            host=ip,
            username=settings.ssh_username,
            password=settings.ssh_password.get_secret_value(),
            device_type=settings.device_type,
            port=settings.ssh_port,
            timeout=settings.ssh_timeout,
        ),
        allowed_cidrs=settings.allowed_cidrs,
        max_depth=settings.max_depth,
        max_devices=settings.max_devices,
    )

    result = crawler.crawl(seeds)
    graph = build_topology_graph(result)
    anon_graph, _redaction_map = anonymize_graph(graph)

    (output_dir / "topology.json").write_text(graph.model_dump_json(indent=2))
    (output_dir / "topology_anonymized.json").write_text(anon_graph.model_dump_json(indent=2))
    (output_dir / "topology.mmd").write_text(render_mermaid(graph))
    console.print(
        f"[green]Discovered {len(graph.nodes)} nodes and {len(graph.links)} links.[/green]"
    )

    if not no_llm:
        analyzer = TopologyAnalyzer(_build_llm_client(settings))
        report = analyzer.analyze(anon_graph)
        (output_dir / "analysis.json").write_text(report.model_dump_json(indent=2))
        console.print(f"[cyan]Summary:[/cyan] {report.summary}")
