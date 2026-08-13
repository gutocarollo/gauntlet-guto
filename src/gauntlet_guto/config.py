"""Validated runtime configuration with optional features disabled by default."""

from __future__ import annotations

from dataclasses import dataclass
import re
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class MemoryConfig:
    enabled: bool = False
    endpoint: str = "http://127.0.0.1:8898/mcp/"
    bank_prefix: str = "gauntlet-guto"
    recall_timeout_ms: int = 2_000
    recall_max_tokens: int = 800
    failure_threshold: int = 2

    def __post_init__(self) -> None:
        parsed = urlparse(self.endpoint)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            raise ValueError("memory endpoint must be an HTTP loopback address")
        if not parsed.path:
            raise ValueError("memory endpoint must include an MCP path")
        if not isinstance(self.bank_prefix, str) or not re.fullmatch(
            r"[A-Za-z0-9._-]+", self.bank_prefix
        ):
            raise ValueError("memory bank_prefix must be a safe non-empty identifier")
        if isinstance(self.recall_timeout_ms, bool) or not isinstance(self.recall_timeout_ms, int):
            raise ValueError("memory recall_timeout_ms must be an integer")
        if not 1 <= self.recall_timeout_ms <= 2_000:
            raise ValueError("memory recall_timeout_ms must be between 1 and 2000")
        if isinstance(self.recall_max_tokens, bool) or not isinstance(self.recall_max_tokens, int):
            raise ValueError("memory recall_max_tokens must be an integer")
        if not 1 <= self.recall_max_tokens <= 1_000:
            raise ValueError("memory recall_max_tokens must be between 1 and 1000")
        if self.failure_threshold != 2:
            raise ValueError("memory failure_threshold is fixed at 2 for the MVP")

    def bank_id(self, repository_identity: str) -> str:
        return f"{self.bank_prefix}::{repository_identity}"
