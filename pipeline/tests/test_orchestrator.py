"""Orchestrator guard tests, exercised against StubAdapter (no paid calls). See 4a step 4."""

import pytest


def test_abort_on_malformed_skips_remaining_attempts():
    pytest.skip("TODO: 4a — attempt 1 MALFORMED must skip attempts 2-4")


def test_per_property_token_ceiling_logs_exhausted():
    pytest.skip("TODO: 4a")


def test_per_repo_token_ceiling():
    pytest.skip("TODO: 4a")


def test_global_budget_kill_switch_is_resumable():
    pytest.skip("TODO: 4a")


def test_content_hash_cache_avoids_repeat_attempts():
    pytest.skip("TODO: 4a")


def test_checkpoint_after_every_repo():
    pytest.skip("TODO: 4a")
