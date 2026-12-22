# hotdocs-criterion: sha256:6e20ef09936e7a947d5da6f11c4b6186cc721cfcc435da92c944c272bb855542
"""AC-PROV-029 (covers R-PROV-024): schemas/manifest.schema.json rejects
malformed `assets` and `drivers` entries with exactly the documented errors."""

import copy

import pytest

import provenance_writer  # noqa: F401  (the component under test)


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

M = {
    "spec_bundle_hash": None,
    "spec_bundle_parts": None,
    "model_pin": None,
    "prompt_version": None,
    "retry_feedback": None,
    "generation": G,
    "attempts": 1,
    "attempt_history": [A],
    "pipeline_version": "v1",
    "gate_versions": {"generator": "g"},
    "provenance_hit": False,
    "generated_at": "2026-01-01T00:00:00Z",
    "verification_run_id": "foo-attempt-1",
    "verification_report": None,
    "license_scan": {},
    "secret_scan": {},
    "assets": [S],
    "drivers": [D],
    "code_files": {"gen/foo/foo.py": "sha256:c"},
}

S_KEYS = ["kind", "path", "definition_sha256", "adapter_sha256", "versions", "lockfile_sha256"]
D_KEYS = ["name", "definition_sha256", "adapter_sha256", "versions", "lockfile_sha256"]


def m_with(key, value):
    """M with key's value replaced by value (or key added last)."""
    instance = copy.deepcopy(M)
    instance[key] = copy.deepcopy(value)
    return instance


def every_value_none(x):
    return {k: None for k in x}


def plus(x, key, value):
    out = copy.deepcopy(x)
    out[key] = value
    return out


def with_versions(x, versions):
    out = copy.deepcopy(x)
    out["versions"] = versions
    return out


CASES = [
    (
        "assets-none-entry",
        m_with("assets", [None]),
        ["/assets/0: expected object"],
    ),
    (
        "assets-empty-entry",
        m_with("assets", [{}]),
        ["/assets/0: missing " + k for k in S_KEYS],
    ),
    (
        "assets-every-value-none",
        m_with("assets", [every_value_none(S)]),
        [
            "/assets/0/kind: expected string",
            "/assets/0/path: expected string",
            "/assets/0/adapter_sha256: expected string",
            "/assets/0/versions: expected object",
        ],
    ),
    (
        "assets-extra-key",
        m_with("assets", [plus(S, "x", 1)]),
        ["/assets/0: unexpected x"],
    ),
    (
        "assets-version-not-string",
        m_with("assets", [with_versions(S, {"python": None})]),
        ["/assets/0/versions/python: expected string"],
    ),
    (
        "drivers-none-entry",
        m_with("drivers", [None]),
        ["/drivers/0: expected object"],
    ),
    (
        "drivers-empty-entry",
        m_with("drivers", [{}]),
        ["/drivers/0: missing " + k for k in D_KEYS],
    ),
    (
        "drivers-every-value-none",
        m_with("drivers", [every_value_none(D)]),
        [
            "/drivers/0/name: expected string",
            "/drivers/0/adapter_sha256: expected string",
            "/drivers/0/versions: expected object",
        ],
    ),
    (
        "drivers-extra-key",
        m_with("drivers", [plus(D, "x", 1)]),
        ["/drivers/0: unexpected x"],
    ),
    (
        "drivers-version-not-string",
        m_with("drivers", [with_versions(D, {"node": None})]),
        ["/drivers/0/versions/node: expected string"],
    ),
]


def test_valid_manifest_m_has_no_errors(asset_runner):
    run = asset_runner("schemas/manifest.schema.json")
    assert run("validate", [copy.deepcopy(M)]) == []


@pytest.mark.parametrize(
    "instance,expected",
    [(case[1], case[2]) for case in CASES],
    ids=[case[0] for case in CASES],
)
def test_ac_prov_029_assets_and_drivers_entries(asset_runner, instance, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [instance])
    assert result == expected