# LLM Network Discovery (`sinapse`)

Strictly read-only SSH network discovery engine with normalized graph output, Mermaid diagram rendering, and evidence-backed LLM topology analysis.

`sinapse` connects to network devices over SSH, walks LLDP neighbors outward from one or more seed management IPs, builds a deterministic topology graph, anonymizes sensitive identifiers before calling an LLM, and verifies that every LLM finding cites real graph evidence IDs. It never modifies device configuration.

## Architecture

```mermaid
flowchart LR
    Seed["Seed IP(s)"] --> Crawler["NetworkCrawler (BFS + CIDR scope)"]
    Crawler --> Session["NetmikoReadOnlySession"]
    Session --> Allowlist["CommandAllowList (default-deny)"]
    Crawler --> Normalizer["build_topology_graph()"]
    Normalizer --> LocalOut["topology.json + topology.mmd (local)"]
    Normalizer --> Anonymizer["anonymize_graph()"]
    Anonymizer --> AnonOut["topology_anonymized.json"]
    AnonOut --> Analyzer["TopologyAnalyzer (Mock / Ollama / Gemini)"]
    Analyzer --> Report["analysis.json (evidence-verified)"]
```

## Safety & Isolation Guarantees

- **Default-deny read-only command allow-list (`sinapse.safety.allowlist`)**: Every SSH command is checked for forbidden shell metacharacters (newlines, `;`, `&&`, `||`, `$(...)`, backticks, pipes, redirects), normalized for whitespace, and matched against an explicit per-platform allow-list before execution.
- **Single Netmiko boundary (`sinapse.discovery.session`)**: `NetmikoReadOnlySession` is the only module that imports `netmiko`, and it never exposes `send_config_set()` or `config_mode()`.
- **Bounded, scoped crawling (`sinapse.discovery.crawler`)**: Breadth-first discovery enforces `allowed_cidrs`, `max_depth`, `max_devices`, cycle detection by IP and hostname, and per-device error isolation.
- **LLM data isolation (`sinapse.graph.anonymizer`)**: `TopologyAnalyzer` only accepts `AnonymizedTopologyGraph`. Real hostnames, management IPs, interface descriptions, and raw IP prefixes are replaced with opaque tokens (`device-001`, `subnet-001`) while keeping the redaction map strictly local.
- **Evidence verification (`sinapse.llm.analyzer`)**: Every finding returned by the LLM must cite at least one valid node, interface, or link ID present in the input graph; hallucinated or empty citations raise `EvidenceVerificationError` / `ValidationError`.

## Quickstart

### Prerequisites

- Python 3.11+
- (Optional) Docker + [Containerlab](https://containerlab.dev/) for the local 3-router FRR testbed

### Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Configure

Copy `.env.example` to `.env` and adjust as needed (all settings use the `SINAPSE_` prefix):

```bash
cp .env.example .env
```

| Environment Variable | Default | Description |
| --- | --- | --- |
| `SINAPSE_SSH_USERNAME` | `readonly` | SSH username |
| `SINAPSE_SSH_PASSWORD` | `""` | SSH password (`SecretStr`) |
| `SINAPSE_SSH_PORT` | `22` | SSH port |
| `SINAPSE_SSH_TIMEOUT` | `15` | Connection timeout in seconds |
| `SINAPSE_DEVICE_TYPE` | `linux` | Netmiko device type |
| `SINAPSE_MAX_DEPTH` | `3` | Maximum BFS hop depth (`0`–`20`) |
| `SINAPSE_MAX_DEVICES` | `50` | Maximum discovered devices (`1`–`500`) |
| `SINAPSE_ALLOWED_CIDRS` | `["172.20.20.0/24","10.0.0.0/8"]` | JSON list of permitted management CIDRs |
| `SINAPSE_LLM_PROVIDER` | `mock` | LLM backend: `mock`, `ollama`, or `gemini` |
| `SINAPSE_LLM_MODEL` | `llama3.2` | Model name (e.g. `llama3.2` for Ollama, `gemini-2.0-flash` for Gemini) |
| `SINAPSE_OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama server URL |
| `SINAPSE_GEMINI_API_KEY` | `""` | Gemini API key (`SecretStr`, used when provider is `gemini`) |

### Run Discovery

```bash
# Crawl from a seed IP using the default offline mock analyzer
sinapse --seed 172.20.20.11 --output output

# Crawl multiple seeds and skip LLM analysis
sinapse --seed 172.20.20.11 --seed 172.20.20.12 --output output --no-llm
```

Generated artifacts in `output/`:

- `topology.json` — Normalized local topology graph with real hostnames and IPs
- `topology_anonymized.json` — Redacted graph safe for LLM input
- `topology.mmd` — Mermaid `graph LR` topology diagram
- `analysis.json` — Evidence-verified LLM summary and findings (unless `--no-llm` is passed)

## Local FRR Containerlab Testbed

A 3-node FRR triangle (`r1` -- `r2` -- `r3` -- `r1`) running OSPF, LLDP (`lldpd`), and read-only SSH (`readonly` / `sinapse-lab`) is included in [`lab/`](lab/README.md).

```bash
docker build -t sinapse-frr:local lab/
sudo containerlab deploy -t lab/topology.clab.yml

# Run the CLI against the lab
SINAPSE_SSH_PASSWORD=sinapse-lab sinapse --seed 172.20.20.11 --output output

# Or run the integration test
pytest -m integration

# Tear down when finished
sudo containerlab destroy -t lab/topology.clab.yml --cleanup
```

## Development & Testing

```bash
ruff check src tests
mypy src
pytest tests/unit -m "not integration"
```

## Project Layout

```text
├── .github/workflows/ci.yml        # Ruff, mypy, and unit-test CI workflow
├── lab/                            # 3-node FRR Containerlab topology & configs
├── src/sinapse/
│   ├── cli.py                      # Typer CLI entry point
│   ├── config.py                   # Pydantic settings (SINAPSE_*)
│   ├── safety/
│   │   └── allowlist.py            # Default-deny read-only command allow-list
│   ├── discovery/
│   │   ├── models.py               # Raw local discovery dataclasses
│   │   ├── session.py              # Read-only Netmiko SSH session wrapper
│   │   ├── parsers.py              # FRR & lldpctl JSON parsers
│   │   └── crawler.py              # Scoped, bounded BFS crawler
│   ├── graph/
│   │   ├── schema.py               # TopologyGraph & AnonymizedTopologyGraph schemas
│   │   ├── normalizer.py           # Deterministic IDs & link deduplication
│   │   ├── anonymizer.py           # Redaction layer for LLM isolation
│   │   └── renderer.py             # Mermaid diagram renderer
│   └── llm/
│       ├── client.py               # Mock, Ollama, and Gemini JSON clients
│       ├── prompts.py              # Evidence-backed analysis prompt templates
│       └── analyzer.py             # TopologyAnalyzer with citation verification
└── tests/
    ├── unit/                       # Offline unit tests (allowlist, session, parsers, crawler, graph, LLM)
    └── integration/                # Containerlab end-to-end discovery test
```
