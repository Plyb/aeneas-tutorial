from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class FailureKind(Enum):
    MALFORMED = "malformed"
    UNPROVED = "unproved"


class Outcome(Enum):
    PROVED = "proved"
    DISPROVED = "disproved"
    EXHAUSTED = "exhausted"
    MALFORMED = "malformed"
    PREFILTERED = "prefiltered"


@dataclass
class CallMetrics:
    turns_used: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cached_tokens_in: int = 0
    wall_clock_s: float = 0.0


@dataclass
class Property:
    property_id: str
    statement: str
    negation: str


@dataclass
class Proof:
    property_id: str
    proof_text: str
    metrics: CallMetrics = field(default_factory=CallMetrics)


@dataclass
class Failure:
    property_id: str
    kind: FailureKind
    detail: str
    metrics: CallMetrics = field(default_factory=CallMetrics)


class ProjectHandle(Protocol):
    """Placeholder for whatever identifies a Lean project/revision to an adapter.
    """
