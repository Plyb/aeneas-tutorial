from __future__ import annotations

from pipeline.config import PipelineConfig
from pipeline.types import Failure, ProjectHandle, Property, Proof


class Orchestrator:
    def __init__(self, config: PipelineConfig) -> None:
        self.config = config

    def run_property(self, property: Property, project: ProjectHandle) -> Proof | Failure:
        """Stages 4-6 for a single property: prove, else disprove, else nothing.

        Must apply abort-on-malformed and the per-property token ceiling.
        """
        raise NotImplementedError

    def run_repo(self, lean_files: list[str], project: ProjectHandle) -> list[Proof | Failure]:
        """Stage 3 then run_property for each candidate, under the per-repo token ceiling.

        Must checkpoint on completion.
        """
        raise NotImplementedError

    def _abort_on_malformed(self, first_attempt: Proof | Failure) -> bool:
        raise NotImplementedError

    def _check_property_token_ceiling(self, property_id: str) -> None:
        raise NotImplementedError

    def _check_repo_token_ceiling(self, repo: str) -> None:
        raise NotImplementedError

    def _check_global_budget(self) -> None:
        """Hard stop with resumable state."""
        raise NotImplementedError

    def _cache_key(self, property_text: str, project_revision: str) -> str:
        """Content-hash cache key so re-runs during development don't re-pay."""
        raise NotImplementedError

    def _checkpoint(self, repo: str) -> None:
        raise NotImplementedError
