"""Durable, provider-neutral contracts for a Gauntlet run."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
import re
from typing import Any


DEFAULT_BUDGET_SECONDS = 7_200
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class ContractError(ValueError):
    """Raised when a run contract is incomplete, unsafe, or inconsistent."""


class ContractHashMismatchError(ContractError):
    """Raised when persisted content does not match its recorded hash."""


class RunStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    SATISFIED = "SATISFIED"
    PARTIAL = "PARTIAL"
    STOPPED = "STOPPED"


def validate_identifier(value: str, *, field_name: str) -> str:
    """Validate an identifier before it is ever used as a path component."""

    if not isinstance(value, str) or not _IDENTIFIER_PATTERN.fullmatch(value):
        raise ContractError(
            f"{field_name} must match {_IDENTIFIER_PATTERN.pattern!r}; got {value!r}"
        )
    return value


def _non_empty(value: str, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{field_name} must be a non-empty string")
    return value


def _sorted_unique(values: Sequence[str], *, field_name: str) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise ContractError(f"{field_name} must be a sequence of strings, not one string")
    normalized: list[str] = []
    for value in values:
        normalized.append(_non_empty(value, field_name=field_name))
    return tuple(sorted(set(normalized)))


def _canonicalize(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise TypeError("canonical JSON requires string mapping keys")
        return {key: _canonicalize(value[key]) for key in sorted(value)}
    if isinstance(value, (list, tuple)):
        return [_canonicalize(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = (_canonicalize(item) for item in value)
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return _canonicalize(to_dict())
    raise TypeError(f"unsupported canonical JSON value: {type(value).__name__}")


def canonical_json(value: Any) -> str:
    """Serialize JSON deterministically for hashing and durable artifacts."""

    return json.dumps(
        _canonicalize(value),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )


@dataclass(frozen=True, slots=True)
class ProofContract:
    """The concrete observation required to accept one criterion."""

    proof_type: str
    procedure: str
    success_condition: str

    def __post_init__(self) -> None:
        _non_empty(self.proof_type, field_name="proof_type")
        _non_empty(self.procedure, field_name="procedure")
        _non_empty(self.success_condition, field_name="success_condition")

    def to_dict(self) -> dict[str, str]:
        return {
            "proof_type": self.proof_type,
            "procedure": self.procedure,
            "success_condition": self.success_condition,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ProofContract:
        return cls(
            proof_type=value["proof_type"],
            procedure=value["procedure"],
            success_condition=value["success_condition"],
        )


@dataclass(frozen=True, slots=True)
class Criterion:
    """One acceptance statement bound to one proof contract."""

    id: str
    statement: str
    proof_contract: ProofContract

    def __post_init__(self) -> None:
        validate_identifier(self.id, field_name="criterion.id")
        _non_empty(self.statement, field_name="criterion.statement")
        if not isinstance(self.proof_contract, ProofContract):
            raise ContractError("criterion.proof_contract must be a ProofContract")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "statement": self.statement,
            "proof_contract": self.proof_contract.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> Criterion:
        return cls(
            id=value["id"],
            statement=value["statement"],
            proof_contract=ProofContract.from_dict(value["proof_contract"]),
        )


AcceptanceCriterion = Criterion


@dataclass(frozen=True, slots=True)
class Boundaries:
    """Approved scope limits, normalized as unordered semantic sets."""

    in_scope: tuple[str, ...] = ()
    out_of_scope: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "in_scope",
            _sorted_unique(self.in_scope, field_name="boundaries.in_scope"),
        )
        object.__setattr__(
            self,
            "out_of_scope",
            _sorted_unique(self.out_of_scope, field_name="boundaries.out_of_scope"),
        )
        object.__setattr__(
            self,
            "constraints",
            _sorted_unique(self.constraints, field_name="boundaries.constraints"),
        )

    def to_dict(self) -> dict[str, list[str]]:
        return {
            "in_scope": list(self.in_scope),
            "out_of_scope": list(self.out_of_scope),
            "constraints": list(self.constraints),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> Boundaries:
        return cls(
            in_scope=tuple(value.get("in_scope", ())),
            out_of_scope=tuple(value.get("out_of_scope", ())),
            constraints=tuple(value.get("constraints", ())),
        )


@dataclass(frozen=True, slots=True)
class RunContract:
    """Versioned, hash-bound definition approved before autonomous work."""

    run_id: str
    session_id: str
    request_verbatim: str
    objective: str
    criteria: tuple[Criterion, ...]
    boundaries: Boundaries = field(default_factory=Boundaries)
    budget_seconds: int = DEFAULT_BUDGET_SECONDS
    version: int = 1
    contract_hash: str = field(init=False)

    def __post_init__(self) -> None:
        validate_identifier(self.run_id, field_name="run_id")
        validate_identifier(self.session_id, field_name="session_id")
        _non_empty(self.request_verbatim, field_name="request_verbatim")
        _non_empty(self.objective, field_name="objective")
        if not isinstance(self.boundaries, Boundaries):
            raise ContractError("boundaries must be a Boundaries value")
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise ContractError("version must be a positive integer")
        if self.budget_seconds != DEFAULT_BUDGET_SECONDS:
            raise ContractError(
                f"budget_seconds must be the MVP hard budget of {DEFAULT_BUDGET_SECONDS}"
            )

        criteria_input = tuple(self.criteria)
        if not criteria_input:
            raise ContractError("criteria must contain at least one Criterion")
        if not all(isinstance(item, Criterion) for item in criteria_input):
            raise ContractError("criteria must contain only Criterion values")
        criteria = tuple(sorted(criteria_input, key=lambda item: item.id))
        criterion_ids = tuple(item.id for item in criteria)
        if len(set(criterion_ids)) != len(criterion_ids):
            raise ContractError("criterion ids must be unique")
        object.__setattr__(self, "criteria", criteria)
        object.__setattr__(self, "contract_hash", self._calculate_hash())

    @property
    def hash(self) -> str:
        """Convenience alias for callers that display an approval hash."""

        return self.contract_hash

    def _payload(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "request_verbatim": self.request_verbatim,
            "objective": self.objective,
            "criteria": [criterion.to_dict() for criterion in self.criteria],
            "boundaries": self.boundaries.to_dict(),
            "budget_seconds": self.budget_seconds,
            "version": self.version,
        }

    def _calculate_hash(self) -> str:
        return hashlib.sha256(canonical_json(self._payload()).encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {**self._payload(), "contract_hash": self.contract_hash}

    def canonical_json(self) -> str:
        return canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> RunContract:
        contract = cls(
            run_id=value["run_id"],
            session_id=value["session_id"],
            request_verbatim=value["request_verbatim"],
            objective=value["objective"],
            criteria=tuple(Criterion.from_dict(item) for item in value["criteria"]),
            boundaries=Boundaries.from_dict(value.get("boundaries", {})),
            budget_seconds=value.get("budget_seconds", DEFAULT_BUDGET_SECONDS),
            version=value.get("version", 1),
        )
        recorded_hash = value.get("contract_hash", value.get("hash"))
        if recorded_hash is not None and recorded_hash != contract.contract_hash:
            raise ContractHashMismatchError(
                "recorded contract hash does not match canonical contract content"
            )
        return contract

    @classmethod
    def from_json(cls, value: str | bytes) -> RunContract:
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ContractError("run contract JSON must contain an object")
        return cls.from_dict(parsed)


@dataclass(frozen=True, slots=True)
class RunState:
    """Small mutable-by-replacement state stored independently for each run."""

    run_id: str
    session_id: str
    status: RunStatus
    contract_hash: str
    contract_version: int
    created_at: str
    updated_at: str
    approved_hash: str | None = None
    approved_version: int | None = None
    approved_at: str | None = None

    def __post_init__(self) -> None:
        validate_identifier(self.run_id, field_name="run_id")
        validate_identifier(self.session_id, field_name="session_id")
        if not isinstance(self.status, RunStatus):
            object.__setattr__(self, "status", RunStatus(self.status))
        if not re.fullmatch(r"[0-9a-f]{64}", self.contract_hash):
            raise ContractError("contract_hash must be a lowercase SHA-256 hex digest")
        if (
            isinstance(self.contract_version, bool)
            or not isinstance(self.contract_version, int)
            or self.contract_version < 1
        ):
            raise ContractError("contract_version must be a positive integer")
        _non_empty(self.created_at, field_name="created_at")
        _non_empty(self.updated_at, field_name="updated_at")
        approval_values = (
            self.approved_hash,
            self.approved_version,
            self.approved_at,
        )
        if any(value is not None for value in approval_values) and not all(
            value is not None for value in approval_values
        ):
            raise ContractError(
                "approved_hash, approved_version, and approved_at must be set together"
            )
        if self.approved_hash is not None:
            if not re.fullmatch(r"[0-9a-f]{64}", self.approved_hash):
                raise ContractError(
                    "approved_hash must be a lowercase SHA-256 hex digest"
                )
            if (
                isinstance(self.approved_version, bool)
                or not isinstance(self.approved_version, int)
                or self.approved_version < 1
            ):
                raise ContractError("approved_version must be a positive integer")
            _non_empty(self.approved_at, field_name="approved_at")
        if self.status is RunStatus.DRAFT and any(
            value is not None for value in approval_values
        ):
            raise ContractError("DRAFT state must not carry an approval")

    def approved_for(self, contract: RunContract) -> bool:
        """Return whether this non-draft state proves this exact contract approval."""

        return (
            self.status is not RunStatus.DRAFT
            and self.run_id == contract.run_id
            and self.session_id == contract.session_id
            and self.contract_hash == contract.contract_hash
            and self.contract_version == contract.version
            and self.approved_hash == contract.contract_hash
            and self.approved_version == contract.version
            and self.approved_at is not None
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "status": self.status.value,
            "contract_hash": self.contract_hash,
            "contract_version": self.contract_version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "approved_hash": self.approved_hash,
            "approved_version": self.approved_version,
            "approved_at": self.approved_at,
        }

    def canonical_json(self) -> str:
        return canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> RunState:
        return cls(
            run_id=value["run_id"],
            session_id=value["session_id"],
            status=RunStatus(value["status"]),
            contract_hash=value["contract_hash"],
            contract_version=value["contract_version"],
            created_at=value["created_at"],
            updated_at=value["updated_at"],
            approved_hash=value.get("approved_hash"),
            approved_version=value.get("approved_version"),
            approved_at=value.get("approved_at"),
        )

    @classmethod
    def from_json(cls, value: str | bytes) -> RunState:
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ContractError("run state JSON must contain an object")
        return cls.from_dict(parsed)
