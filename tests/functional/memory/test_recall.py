from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import time

import pytest

from gauntlet_guto.config import MemoryConfig
from gauntlet_guto.memory.circuit_breaker import CircuitBreaker
from gauntlet_guto.memory.contracts import MemoryQuery, RecallStatus
from gauntlet_guto.memory.facade import MemoryFacade
from gauntlet_guto.memory.transports.hindsight_mcp import HindsightMCPTransport


SHA_ONE = "1" * 64


@dataclass
class FakeTransport:
    responses: list[object] = field(default_factory=list)
    delay: float = 0.0
    error: Exception | None = None
    calls: list[dict[str, object]] = field(default_factory=list)

    async def recall(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return self.responses.pop(0) if self.responses else {"memories": []}


def _query(
    *,
    repository_identity: str = "repo-one",
    run_id: str = "run-one",
    max_tokens: int = 800,
) -> MemoryQuery:
    return MemoryQuery(
        repository_identity=repository_identity,
        run_id=run_id,
        criterion_id="criterion-one",
        text="Which previous attempt failed and why?",
        max_tokens=max_tokens,
    )


def _memory(text: str = "The previous parser rejected an invalid payload.") -> dict[str, object]:
    return {
        "text": text,
        "id": "memory-one",
        "metadata": {
            "artifact_sha": SHA_ONE,
            "evidence_refs": ["artifacts/evidence/T15/junit.xml"],
        },
        "occurred_at": "2026-08-13T20:10:00Z",
    }


def test_f_hin_001_slow_transport_times_out_without_raising_to_the_loop() -> None:
    transport = FakeTransport(delay=0.20)
    facade = MemoryFacade(
        MemoryConfig(enabled=True, recall_timeout_ms=25),
        transport=transport,
    )

    started = time.monotonic()
    outcome = asyncio.run(facade.recall(_query()))
    elapsed = time.monotonic() - started

    assert outcome.status is RecallStatus.TIMED_OUT
    assert outcome.hints == ()
    assert elapsed < 0.15


def test_two_failures_open_breaker_for_only_that_run_and_third_call_is_skipped() -> None:
    transport = FakeTransport(error=ConnectionRefusedError("private endpoint detail"))
    facade = MemoryFacade(MemoryConfig(enabled=True), transport=transport)

    first = asyncio.run(facade.recall(_query()))
    second = asyncio.run(facade.recall(_query()))
    third = asyncio.run(facade.recall(_query()))
    other_run = asyncio.run(facade.recall(_query(run_id="run-two")))

    assert first.status is RecallStatus.FAILED
    assert second.status is RecallStatus.FAILED
    assert third.status is RecallStatus.CIRCUIT_OPEN
    assert other_run.status is RecallStatus.FAILED
    assert len(transport.calls) == 3


def test_breaker_is_scoped_by_repository_as_well_as_run_id() -> None:
    transport = FakeTransport(error=ConnectionRefusedError("unavailable"))
    facade = MemoryFacade(MemoryConfig(enabled=True), transport=transport)

    asyncio.run(facade.recall(_query()))
    asyncio.run(facade.recall(_query()))
    other_repository = asyncio.run(
        facade.recall(_query(repository_identity="other-repo"))
    )

    assert other_repository.status is RecallStatus.FAILED
    assert len(transport.calls) == 3


def test_success_resets_consecutive_failure_count() -> None:
    class FailThenSucceed:
        def __init__(self) -> None:
            self.calls = 0

        async def recall(self, **kwargs: object) -> object:
            self.calls += 1
            if self.calls in {1, 3}:
                raise OSError("temporary")
            return {"memories": [_memory()]}

    facade = MemoryFacade(MemoryConfig(enabled=True), transport=FailThenSucceed())

    assert asyncio.run(facade.recall(_query())).status is RecallStatus.FAILED
    assert asyncio.run(facade.recall(_query())).status is RecallStatus.AVAILABLE
    assert asyncio.run(facade.recall(_query())).status is RecallStatus.FAILED
    assert asyncio.run(facade.recall(_query())).status is RecallStatus.AVAILABLE


def test_q_hin_001_strict_scope_cap_and_provenance_are_enforced() -> None:
    transport = FakeTransport(responses=[{"memories": [_memory("word " * 2_000)]}])
    facade = MemoryFacade(MemoryConfig(enabled=True, recall_max_tokens=1_000), transport=transport)

    outcome = asyncio.run(facade.recall(_query(max_tokens=1_000)))

    assert outcome.status is RecallStatus.AVAILABLE
    assert len(outcome.hints) == 1
    assert len(outcome.hints[0].text.encode("utf-8")) <= 1_000
    assert outcome.hints[0].untrusted is True
    assert outcome.hints[0].stale_possible is True
    assert outcome.hints[0].source_sha == SHA_ONE
    assert transport.calls == [
        {
            "bank_id": "gauntlet-guto::repo-one",
            "query": "Which previous attempt failed and why?",
            "tags": ("repo:repo-one", "criterion:criterion-one"),
            "tags_match": "all_strict",
            "budget": "low",
            "max_tokens": 1_000,
            "types": ("world", "experience", "observation"),
            "prefer_observations": False,
        }
    ]


def test_invalid_unprovenanced_payload_fails_open() -> None:
    transport = FakeTransport(responses=[{"memories": [{"text": "claim", "id": "m"}]}])
    facade = MemoryFacade(MemoryConfig(enabled=True), transport=transport)

    outcome = asyncio.run(facade.recall(_query()))

    assert outcome.status is RecallStatus.FAILED
    assert outcome.hints == ()
    assert outcome.error_code == "INVALID_PAYLOAD"


def test_empty_recall_is_not_a_failure_and_does_not_open_breaker() -> None:
    transport = FakeTransport()
    facade = MemoryFacade(MemoryConfig(enabled=True), transport=transport)

    outcomes = [asyncio.run(facade.recall(_query())) for _ in range(3)]

    assert [outcome.status for outcome in outcomes] == [RecallStatus.EMPTY] * 3
    assert len(transport.calls) == 3


def test_memory_config_rejects_remote_endpoint_and_excessive_limits() -> None:
    with pytest.raises(ValueError, match="loopback"):
        MemoryConfig(enabled=True, endpoint="https://memory.example.com/mcp/")
    with pytest.raises(ValueError, match="2000"):
        MemoryConfig(enabled=True, recall_timeout_ms=2_001)
    with pytest.raises(ValueError, match="1000"):
        MemoryConfig(enabled=True, recall_max_tokens=1_001)


def test_r_hin_001_production_memory_path_has_no_hidden_agent_or_expensive_operation() -> None:
    memory_root = Path(__file__).parents[3] / "src" / "gauntlet_guto" / "memory"
    production = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(memory_root.rglob("*.py"))
    ).lower()

    forbidden = (
        "claude",
        "codex exec",
        "anthropic",
        "openai_api_key",
        "z.ai",
        "glm-",
        "survey",
        "transcript",
        "deepen",
        "auto" + "reflect",
    )
    assert all(term not in production for term in forbidden)


def test_breaker_threshold_is_fixed_at_two_failures() -> None:
    breaker = CircuitBreaker(failure_threshold=2)

    breaker.record_failure("run-one")
    assert breaker.is_open("run-one") is False
    breaker.record_failure("run-one")
    assert breaker.is_open("run-one") is True


def test_streamable_http_transport_performs_only_mcp_initialize_and_recall() -> None:
    observed: list[dict[str, object]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 - stdlib callback name
            size = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(size))
            observed.append(
                {
                    "method": payload["method"],
                    "session": self.headers.get("Mcp-Session-Id"),
                    "payload": payload,
                }
            )
            if payload["method"] == "initialize":
                body = json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": payload["id"],
                        "result": {
                            "protocolVersion": "2025-06-18",
                            "capabilities": {},
                            "serverInfo": {"name": "fake", "version": "1"},
                        },
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Mcp-Session-Id", "session-one")
            elif payload["method"] == "notifications/initialized":
                body = b""
                self.send_response(202)
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": payload["id"],
                    "result": {"structuredContent": {"memories": [_memory()]}},
                }
                body = f"event: message\ndata: {json.dumps(response)}\n\n".encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        transport = HindsightMCPTransport(
            f"http://127.0.0.1:{server.server_port}/mcp/",
            timeout_ms=1_000,
        )
        result = asyncio.run(
            transport.recall(
                bank_id="gauntlet-guto::repo-one",
                query="past failure",
                tags=("repo:repo-one", "criterion:criterion-one"),
                tags_match="all_strict",
                budget="low",
                max_tokens=800,
                types=("world", "experience", "observation"),
                prefer_observations=False,
            )
        )
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()

    assert result == {"memories": [_memory()]}
    assert [entry["method"] for entry in observed] == [
        "initialize",
        "notifications/initialized",
        "tools/call",
    ]
    assert observed[0]["session"] is None
    assert observed[1]["session"] == "session-one"
    assert observed[2]["session"] == "session-one"
    tool_call = observed[2]["payload"]
    assert isinstance(tool_call, dict)
    assert tool_call["params"]["name"] == "recall"
