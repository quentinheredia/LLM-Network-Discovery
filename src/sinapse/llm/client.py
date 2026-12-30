"""Provider-agnostic LLM clients (Mock, local Ollama, Gemini API)."""

from __future__ import annotations

import json
from typing import Protocol

import httpx


class LLMClient(Protocol):
    """Minimal protocol for text-in / JSON-out LLM completion."""

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return a JSON string conforming to the requested analysis schema."""
        ...


class MockLLMClient:
    """Deterministic offline client for testing the full pipeline without an API key."""

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        # Extract graph JSON embedded in the prompt to cite real IDs deterministically.
        payload: dict[str, object] = {
            "summary": "Offline mock analysis of the anonymized topology graph.",
            "findings": [],
        }
        marker = "GRAPH_JSON:\n"
        if marker in user_prompt:
            raw_graph = user_prompt.split(marker, maxsplit=1)[1].strip()
            graph_data = json.loads(raw_graph)
            nodes = graph_data.get("nodes", [])
            links = graph_data.get("links", [])
            payload["summary"] = (
                f"Observed {len(nodes)} node(s) and {len(links)} link(s) in the anonymized graph."
            )
            if nodes:
                payload["findings"] = [
                    {
                        "title": "Discovered topology inventory",
                        "severity": "info",
                        "description": (
                            f"Topology contains {len(nodes)} nodes and {len(links)} links."
                        ),
                        "evidence_ids": [n["id"] for n in nodes[:3]],
                    }
                ]
        return json.dumps(payload)


class OllamaLLMClient:
    """Free local LLM client via Ollama's HTTP API."""

    def __init__(self, model: str = "llama3.2", base_url: str = "http://localhost:11434") -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        response = httpx.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "format": "json",
                "stream": False,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=60.0,
        )
        response.raise_for_status()
        data = response.json()
        return str(data["message"]["content"])


class GeminiLLMClient:
    """Google Gemini REST API client (supports free-tier API keys)."""

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash") -> None:
        self._api_key = api_key
        self.model = model

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        response = httpx.post(
            url,
            params={"key": self._api_key},
            json={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
            timeout=60.0,
        )
        response.raise_for_status()
        data = response.json()
        return str(data["candidates"][0]["content"]["parts"][0]["text"])
