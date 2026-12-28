# hotdocs-criterion: sha256:9cfbe0642c3d4ec578258663d1d351a3fb221d9ca45601c6e8b8b2fe2e4fa157
"""AC-PROV-028: schemas/manifest.schema.json reports exactly the expected
errors for generation and attempt_history shape violations (R-PROV-024)."""

import copy

import pytest

import provenance_writer  # noqa: F401  (module under test, per testing.md)


SCHEMA_PATH = "schemas/manifest.schema.json"

A_KEYS = [
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
]


def make_A():
    return {
        "number": 1,
        "outcome": "passed",
        "retry_feedback": [],
        "error_category": None,
        "failed_requirements": [],
        "transcript_sha256": None,
    }


def make_S():
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:a",
        "versions": {"python": "3.14"},
        "lockfile_sha256": None,
    }


def make_D():
    return {
        "name": "browser",
        "definition_sha256": None,
        "adapter_sha256": "sha256:b",
        "versions": {},
        "lockfile_sha256": None,
    }


def make_G():
    return {
        "mode": "single",
        "generator_version": None,
        "transcript_sha256": None,
        "turns": None,
        "tool_calls": None,
        "isolation": None,
    }


def make_M():
    return {
        "spec_bundle_hash": None,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": make_G(),
        "attempts": 1,
        "attempt_history": [make_A()],
        "pipeline_version": "v1",
        "gate_versions": {"generator": "g"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": None,
        "license_scan": {},
        "secret_scan": {},
        "assets": [make_S()],
        "drivers": [make_D()],
        "code_files": {"gen/foo/foo.py": "sha256:c"},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }


def M_with(key, value):
    m = make_M()
    m[key] = copy.deepcopy(value)
    return m


def every_value_none(d):
    return {k: None for k in d}


def G_plus_x():
    g = make_G()
    g["x"] = 1
    return g


def A_plus_x():
    a = make_A()
    a["x"] = 1
    return a


def A_with_null_items():
    a = make_A()
    a["retry_feedback"] = [None]
    a["failed_requirements"] = [None]
    return a


CASES = [
    (
        "generation-empty",
        M_with("generation", {}),
        [
            "/generation: missing mode",
            "/generation: missing generator_version",
            "/generation: missing transcript_sha256",
            "/generation: missing turns",
            "/generation: missing tool_calls",
            "/generation: missing isolation",
        ],
    ),
    (
        "generation-all-none",
        M_with("generation", every_value_none(make_G())),
        ["/generation/mode: expected string"],
    ),
    (
        "generation-extra-key",
        M_with("generation", G_plus_x()),
        ["/generation: unexpected x"],
    ),
    (
        "attempt-history-none-entry",
        M_with("attempt_history", [None]),
        ["/attempt_history/0: expected object"],
    ),
    (
        "attempt-history-empty-entry",
        M_with("attempt_history", [{}]),
        ["/attempt_history/0: missing " + k for k in A_KEYS],
    ),
    (
        "attempt-history-all-none",
        M_with("attempt_history", [every_value_none(make_A())]),
        [
            "/attempt_history/0/number: expected integer",
            "/attempt_history/0/outcome: expected string",
            "/attempt_history/0/retry_feedback: expected array",
            "/attempt_history/0/failed_requirements: expected array",
        ],
    ),
    (
        "attempt-history-extra-key",
        M_with("attempt_history", [A_plus_x()]),
        ["/attempt_history/0: unexpected x"],
    ),
    (
        "attempt-history-null-items",
        M_with("attempt_history", [A_with_null_items()]),
        [
            "/attempt_history/0/retry_feedback/0: expected string",
            "/attempt_history/0/failed_requirements/0: expected string",
        ],
    ),
]


def test_valid_manifest_M_has_no_errors(asset_runner):
    run = asset_runner(SCHEMA_PATH)
    assert run("validate", [make_M()]) == []


@pytest.mark.parametrize(
    "instance, expected",
    [(inst, exp) for _, inst, exp in CASES],
    ids=[name for name, _, _ in CASES],
)
def test_ac_prov_028_generation_and_attempt_history_errors(asset_runner, instance, expected):
    run = asset_runner(SCHEMA_PATH)
    result = run("validate", [instance])
    assert list(result) == expected