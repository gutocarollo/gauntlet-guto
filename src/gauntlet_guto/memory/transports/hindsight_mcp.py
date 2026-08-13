"""Minimal MCP Streamable HTTP client for the local Hindsight recall tool."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import json
from threading import Lock
from typing import Any, Protocol
from urllib.request import Request, urlopen

from gauntlet_guto.contracts import canonical_json


class RecallTransport(Protocol):
    async def recall(self, **arguments: object) -> object: ...


class RetainTransport(Protocol):
    async def create_bank(self, bank_id: str) -> object: ...

    async def retain_event(self, bank_id: str, payload: Mapping[str, Any]) -> object: ...


class MCPProtocolError(RuntimeError):
    """Raised for malformed JSON-RPC or tool responses."""


class HindsightMCPTransport:
    """Calls one tool on an already-running loopback MCP server.

    This transport starts no process and has no model-provider integration. The
    caller owns the hard coroutine deadline; the socket also has the same cap.
    """

    _PROTOCOL_VERSION = "2025-06-18"

    def __init__(self, endpoint: str, *, timeout_ms: int = 2_000) -> None:
        self.endpoint = endpoint
        self.timeout_seconds = timeout_ms / 1_000
        self._session_id: str | None = None
        self._request_id = 0
        self._initialize_lock = Lock()
        self._id_lock = Lock()

    async def recall(self, **arguments: object) -> object:
        return await asyncio.to_thread(self._call_tool, "recall", arguments)

    async def create_bank(self, bank_id: str) -> object:
        return await asyncio.to_thread(
            self._call_tool,
            "create_bank",
            {"bank_id": bank_id, "name": bank_id},
        )

    async def retain_event(self, bank_id: str, payload: Mapping[str, Any]) -> object:
        evidence_refs = payload.get("evidence_refs", [])
        tags = payload.get("tags", [])
        return await asyncio.to_thread(
            self._call_tool,
            "retain",
            {
                "bank_id": bank_id,
                "content": canonical_json(payload),
                "context": "gauntlet derived event",
                "document_id": payload["document_id"],
                "metadata": {
                    "artifact_sha": str(payload["artifact_sha"]),
                    "evidence_refs": canonical_json(evidence_refs),
                    "event_id": str(payload["event_id"]),
                },
                "tags": list(tags) if isinstance(tags, list) else [],
                "timestamp": payload.get("occurred_at"),
                "update_mode": "replace",
            },
        )

    def _call_tool(self, name: str, arguments: Mapping[str, object]) -> object:
        self._ensure_initialized()
        response = self._post(
            {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": dict(arguments)},
            }
        )
        result = response.get("result")
        if not isinstance(result, Mapping):
            raise MCPProtocolError("MCP tools/call response has no result object")
        if result.get("isError") is True:
            raise MCPProtocolError("MCP tool returned an error")
        structured = result.get("structuredContent")
        if structured is not None:
            return structured
        content = result.get("content")
        if not isinstance(content, list):
            raise MCPProtocolError("MCP tool response has no supported content")
        for block in content:
            if isinstance(block, Mapping) and block.get("type") == "text":
                text = block.get("text")
                if not isinstance(text, str):
                    continue
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    return text
        raise MCPProtocolError("MCP tool response contains no text or structured content")

    def _ensure_initialized(self) -> None:
        if self._session_id is not None:
            return
        with self._initialize_lock:
            if self._session_id is not None:
                return
            response, session_id = self._post_with_session(
                {
                    "jsonrpc": "2.0",
                    "id": self._next_id(),
                    "method": "initialize",
                    "params": {
                        "protocolVersion": self._PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": "gauntlet-guto", "version": "0.1.0"},
                    },
                }
            )
            if not isinstance(response.get("result"), Mapping):
                raise MCPProtocolError("MCP initialize response has no result")
            self._session_id = session_id or "stateless"
            self._post(
                {
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                    "params": {},
                },
                expect_response=False,
            )

    def _next_id(self) -> int:
        with self._id_lock:
            self._request_id += 1
            return self._request_id

    def _post(
        self,
        payload: Mapping[str, Any],
        *,
        expect_response: bool = True,
    ) -> dict[str, Any]:
        response, _ = self._post_with_session(payload, expect_response=expect_response)
        return response

    def _post_with_session(
        self,
        payload: Mapping[str, Any],
        *,
        expect_response: bool = True,
    ) -> tuple[dict[str, Any], str | None]:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self._session_id and self._session_id != "stateless":
            headers["Mcp-Session-Id"] = self._session_id
        request = Request(
            self.endpoint,
            data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urlopen(request, timeout=self.timeout_seconds) as opened:
            raw = opened.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise MCPProtocolError("MCP response exceeds 4 MiB")
            session_id = opened.headers.get("Mcp-Session-Id")
            content_type = opened.headers.get("Content-Type", "")
        if not expect_response and not raw:
            return {}, session_id
        return self._decode_response(raw, content_type), session_id

    @staticmethod
    def _decode_response(raw: bytes, content_type: str) -> dict[str, Any]:
        candidates: list[bytes]
        if "text/event-stream" in content_type:
            candidates = [
                line.removeprefix(b"data:").strip()
                for line in raw.splitlines()
                if line.startswith(b"data:") and line.removeprefix(b"data:").strip()
            ]
        else:
            candidates = [raw]
        for candidate in candidates:
            try:
                parsed = json.loads(candidate)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if isinstance(parsed, dict):
                if "error" in parsed:
                    raise MCPProtocolError("MCP JSON-RPC error response")
                return parsed
        raise MCPProtocolError("MCP response is not valid JSON-RPC")
