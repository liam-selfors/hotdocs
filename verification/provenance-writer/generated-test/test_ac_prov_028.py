# hotdocs-criterion: sha256:ee7311826d6b9bfc550dff2bbf4b3089c8c9012c372e401ce03745ee3b497e65
"""AC-PROV-028 (R-PROV-024): schemas/manifest.schema.json rejects broken
`generation` and `attempt_history` values with exactly the listed errors."""

import copy

import pytest


A = {
    "number": 1,
    "outcome": "passed",
    "retry_feedback": [],
    "error_category": None,
    "failed_requirements": [],
    "transcript_sha256": None,
}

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
        "depends_on": [],
    }


def m_with(key, value):
    m = make_m()
    m[key] = value
    return m


def all_none(x):
    return {k: None for k in x}


def plus_x(x):
    y = copy.deepcopy(x)
    y["x"] = 1
    return y


def a_with_null_items():
    a = copy.deepcopy(A)
    a["retry_feedback"] = [None]
    a["failed_requirements"] = [None]
    return a


CASES = [
    (
        "generation-empty",
        lambda: m_with("generation", {}),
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
        lambda: m_with("generation", all_none(G)),
        ["/generation/mode: expected string"],
    ),
    (
        "generation-extra-key",
        lambda: m_with("generation", plus_x(G)),
        ["/generation: unexpected x"],
    ),
    (
        "attempt-history-none-entry",
        lambda: m_with("attempt_history", [None]),
        ["/attempt_history/0: expected object"],
    ),
    (
        "attempt-history-empty-entry",
        lambda: m_with("attempt_history", [{}]),
        ["/attempt_history/0: missing " + k for k in A],
    ),
    (
        "attempt-history-all-none",
        lambda: m_with("attempt_history", [all_none(A)]),
        [
            "/attempt_history/0/number: expected integer",
            "/attempt_history/0/outcome: expected string",
            "/attempt_history/0/retry_feedback: expected array",
            "/attempt_history/0/failed_requirements: expected array",
        ],
    ),
    (
        "attempt-history-extra-key",
        lambda: m_with("attempt_history", [plus_x(A)]),
        ["/attempt_history/0: unexpected x"],
    ),
    (
        "attempt-history-null-items",
        lambda: m_with("attempt_history", [a_with_null_items()]),
        [
            "/attempt_history/0/retry_feedback/0: expected string",
            "/attempt_history/0/failed_requirements/0: expected string",
        ],
    ),
]


def test_valid_manifest_has_no_errors(asset_runner):
    run = asset_runner("schemas/manifest.schema.json")
    assert list(run("validate", [make_m()])) == []


@pytest.mark.parametrize(
    "build, expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_prov_028(asset_runner, build, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [build()])
    assert isinstance(result, list)
    assert result == expected