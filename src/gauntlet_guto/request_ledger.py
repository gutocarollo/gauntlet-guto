"""Run-scoped verbatim request inbox with an immutable first anchor."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path

from .binding import RunBinding
from .contracts import canonical_json


@dataclass(frozen=True, slots=True)
class RequestRecord:
    seq: int
    kind: str
    text: str


class RequestLedger:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _directory(self, binding: RunBinding) -> Path:
        return binding.scoped_path(self.root)

    def capture(self, binding: RunBinding, text: str) -> RequestRecord:
        if not text:
            raise ValueError("request text must not be empty")
        directory = self._directory(binding)
        directory.mkdir(parents=True, exist_ok=True)
        binding_path = directory / "binding.json"
        if binding_path.exists():
            if json.loads(binding_path.read_text()) != binding.to_dict():
                raise ValueError("binding key collision")
        else:
            binding_path.write_text(canonical_json(binding.to_dict()) + "\n")

        existing = self.records(binding)
        kind = "anchor" if not existing else "amendment"
        if kind == "anchor":
            anchor_path = directory / "anchor.txt"
            descriptor = os.open(anchor_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())

        record = RequestRecord(seq=len(existing) + 1, kind=kind, text=text)
        payload = canonical_json(
            {"seq": record.seq, "kind": record.kind, "text": record.text}
        )
        with (directory / "inbox.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(payload + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return record

    def anchor(self, binding: RunBinding) -> str | None:
        path = self._directory(binding) / "anchor.txt"
        return path.read_text() if path.is_file() else None

    def records(self, binding: RunBinding) -> tuple[RequestRecord, ...]:
        path = self._directory(binding) / "inbox.jsonl"
        if not path.is_file():
            return ()
        records: list[RequestRecord] = []
        for expected, line in enumerate(path.read_text().splitlines(), start=1):
            value = json.loads(line)
            if value["seq"] != expected:
                raise ValueError(f"request inbox sequence gap at {expected}")
            records.append(RequestRecord(**value))
        return tuple(records)
