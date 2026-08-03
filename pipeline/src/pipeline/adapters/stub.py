from __future__ import annotations

from pipeline.adapters.base import ProjectHandle
from pipeline.types import Failure, Property, Proof


class StubAdapter:
    def propose_properties(self, lean_files: list[str]) -> list[Property]:
        raise NotImplementedError

    def attempt_proof(self, property: Property, project: ProjectHandle) -> Proof | Failure:
        raise NotImplementedError

    def attempt_disproof(self, property: Property, project: ProjectHandle) -> Proof | Failure:
        raise NotImplementedError
