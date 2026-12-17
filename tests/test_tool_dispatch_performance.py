"""Tests for zenvi-core tool validation caching, snapshot fast path, and concurrency."""

from __future__ import annotations

import os
from unittest.mock import patch


def test_validate_args_caches_jsonschema_validator_per_tool():
    from classes.agent_tools import schema as schema_mod

    schema_mod._VALIDATOR_CACHE.clear()
    tool_name = next(iter(schema_mod.TOOL_SCHEMAS))
    schema = schema_mod.TOOL_SCHEMAS[tool_name]
    assert schema is not None

    with patch.object(schema_mod, "Draft202012Validator", wraps=schema_mod.Draft202012Validator) as spy:
        schema_mod.validate_args(tool_name, {})
        schema_mod.validate_args(tool_name, {})
        schema_mod.validate_args(tool_name, {})

    assert spy.call_count == 1, f"Expected 1 validator construction, got {spy.call_count}"


def test_validate_args_skips_renormalize_when_normalized_flag_is_true():
    from classes.agent_tools import schema as schema_mod

    tool_name = next(iter(schema_mod.TOOL_SCHEMAS))
    with patch.object(schema_mod, "normalize_args", wraps=schema_mod.normalize_args) as spy:
        schema_mod.validate_args(tool_name, {}, normalized=True)
    assert spy.call_count == 0


def test_api_client_tool_slots_matches_backend_parallel_cap():
    api_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src",
        "classes",
        "api_client.py",
    )
    with open(api_path, encoding="utf-8") as fh:
        src = fh.read()
    assert "threading.Semaphore(8)" in src
