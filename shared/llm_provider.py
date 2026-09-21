"""
Provider-neutral LLM interface.

Design rule (see marketplace README, "Deterministic vs LLM responsibilities"):
the system must never depend entirely on an LLM being available. Every
caller of this module must handle `available=False` gracefully and fall
back to a deterministic heuristic -- never fabricate a semantic judgment
and never silently pretend a heuristic result came from a model.

This module intentionally does NOT hard-code a specific vendor SDK. It
looks for a generic HTTPS-callable provider configured via environment
variables so the marketplace stays portable across whichever agent runtime
invokes it (per agentskills.io's provider-neutral design goal).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Optional

import requests


@dataclass
class LLMResponse:
    text: str
    available: bool
    provider: str = "none"
    error: Optional[str] = None


class LLMProvider:
    """Thin wrapper. If no provider is configured, `available` is False on
    every response and callers must use their own deterministic fallback --
    this class never invents an answer."""

    def __init__(self):
        self.api_key = os.environ.get("AUDIT_LLM_API_KEY")
        self.api_url = os.environ.get("AUDIT_LLM_API_URL", "https://api.anthropic.com/v1/messages")
        self.model = os.environ.get("AUDIT_LLM_MODEL", "claude-sonnet-4-6")
        self.provider_name = os.environ.get("AUDIT_LLM_PROVIDER", "anthropic")

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, prompt: str, max_tokens: int = 512, system: str = "") -> LLMResponse:
        if not self.configured:
            return LLMResponse(text="", available=False, provider="none", error="No AUDIT_LLM_API_KEY configured")

        try:
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            payload = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system:
                payload["system"] = system
            resp = requests.post(self.api_url, headers=headers, json=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
            return LLMResponse(text=text, available=True, provider=self.provider_name)
        except Exception as exc:  # noqa: BLE001 -- deliberately broad: any failure degrades gracefully
            return LLMResponse(text="", available=False, provider=self.provider_name, error=str(exc))

    def classify_json(self, prompt: str, system: str = "") -> tuple[Optional[dict[str, Any]], LLMResponse]:
        """Ask for a strict-JSON response and parse it. Returns (None, response)
        if unavailable or unparseable -- callers must handle None explicitly."""
        resp = self.generate(prompt, system=system)
        if not resp.available or not resp.text:
            return None, resp
        cleaned = resp.text.strip()
        cleaned = cleaned.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return json.loads(cleaned), resp
        except json.JSONDecodeError:
            return None, resp
