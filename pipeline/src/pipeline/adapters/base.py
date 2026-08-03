from __future__ import annotations

from typing import Protocol

from pipeline.types import Failure, ProjectHandle, Property, Proof



class Adapter(Protocol):
    def propose_properties(self, lean_files: list[str]) -> list[Property]:
        """Stage 3: read Aeneas-generated Lean, emit candidate properties + negations."""
        ...

    def attempt_proof(self, property: Property, project: ProjectHandle) -> Proof | Failure:
        """Stage 4: attempt to prove `property` within one pass."""
        ...

    def attempt_disproof(self, property: Property, project: ProjectHandle) -> Proof | Failure:
        """Stage 5: attempt to prove the negation of `property` within one pass."""
        ...
