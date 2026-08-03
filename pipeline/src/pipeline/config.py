from __future__ import annotations

from dataclasses import dataclass

from pipeline.adapters.base import Adapter
from pipeline.adapters.stub import StubAdapter


@dataclass(frozen=True)
class PipelineConfig:
    prove_attempts: int
    disprove_attempts: int
    turns_per_attempt: int
    adapter: Adapter
    target: tuple[str, ...]


DEV_CONFIG = PipelineConfig(
    prove_attempts=1,
    disprove_attempts=1,
    turns_per_attempt=10,
    adapter=StubAdapter(),
    target=("varinteger",),
)

FINAL_CONFIG = PipelineConfig(
    prove_attempts=4,
    disprove_attempts=4,
    turns_per_attempt=30,
    adapter=StubAdapter(), # TODO
    target=(),  # TODO: candidate set, populated in Phase 6
)

ACTIVE_CONFIG = DEV_CONFIG
