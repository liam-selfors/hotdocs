# hotdocs-criterion: sha256:7425e58215682626a2c3913fd44ec42f2e0ec337208226c413d2a05b1bf23545
"""AC-PROV-028: schemas/manifest.schema.json rejects malformed `generation`
and `attempt_history` values with exactly the expected errors (R-PROV-024)."""

import copy

import pytest

import provenance_writer  # noqa: F401  (the component under test)


SCHEMA_PATH = "schemas/manifest.schema.json"

A = {
    "number": 1,
    "outcome": "passed",
    "retry_feedback": [],
    "error_category": None,
    "failed_requirements": [],
    "transcript_sha256": None,
}
A_KEYS = [
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
]
S = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:a",
    "versions": {"python": "3.14"},
    "lockfile_sha256": None,
}
D = {
    "name": "browser",
    "definition_sha256": None,
    "adapter_sha256": "sha256:b",
    "versions": {},
    "lockfile_sha256": None,
}
G = {
    "mode": "single",
    "generator_version": None,
    "transcript_sha256": None,
    "turns": None,
    "tool_calls": None,
    "isolation": None,
}


def make_m():
    return {
        "spec_bundle_hash": None,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": copy.deepcopy(G),
        "attempts": 1,
        "attempt_history": [copy.deepcopy(A)],
        "pipeline_version": "v1",
        "gate_versions": {"generator": "g"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": None,
        "license_scan": {},
        "secret_scan": {},
        "assets": [copy.deepcopy(S)],
        "drivers": [copy.deepcopy(D)],
        "code_files": {"gen/foo/foo.py": "sha256:c"},
    }


def m_with(key, value):
    """M with key's value replaced by value (or key added last)."""
    m = make_m()
    m[key] = value
    return m


def every_value_none(obj):
    return {k: None for k in obj}


def plus_x(obj):
    out = copy.deepcopy(obj)
    out["x"] = 1
    return out


def a_with_none_lists():
    a = copy.deepcopy(A)
    a["retry_feedback"] = [None]
    a["failed_requirements"] = [None]
    return a


CASES = [
    (
        "generation-empty",
        m_with("generation", {}),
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
        m_with("generation", every_value_none(G)),
        ["/generation/mode: expected string"],
    ),
    (
        "generation-extra-key",
        m_with("generation", plus_x(G)),
        ["/generation: unexpected x"],
    ),
    (
        "attempt-history-none-entry",
        m_with("attempt_history", [None]),
        ["/attempt_history/0: expected object"],
    ),
    (
        "attempt-history-empty-entry",
        m_with("attempt_history", [{}]),
        ["/attempt_history/0: missing " + k for k in A_KEYS],
    ),
    (
        "attempt-history-all-none",
        m_with("attempt_history", [every_value_none(A)]),
        [
            "/attempt_history/0/number: expected integer",
            "/attempt_history/0/outcome: expected string",
            "/attempt_history/0/retry_feedback: expected array",
            "/attempt_history/0/failed_requirements: expected array",
        ],
    ),
    (
        "attempt-history-extra-key",
        m_with("attempt_history", [plus_x(A)]),
        ["/attempt_history/0: unexpected x"],
    ),
    (
        "attempt-history-none-list-items",
        m_with("attempt_history", [a_with_none_lists()]),
        [
            "/attempt_history/0/retry_feedback/0: expected string",
            "/attempt_history/0/failed_requirements/0: expected string",
        ],
    ),
]


def test_valid_manifest_has_no_errors(asset_runner):
    run = asset_runner(SCHEMA_PATH)
    assert list(run("validate", [make_m()])) == []


@pytest.mark.parametrize(
    "instance,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_manifest_schema_errors(asset_runner, instance, expected):
    run = asset_runner(SCHEMA_PATH)
    result = run("validate", [instance])
    assert list(result) == expected