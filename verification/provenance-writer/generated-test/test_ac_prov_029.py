# hotdocs-criterion: sha256:ad30a874e99f10e9924694b83812f55e25daba860e1036d246a5f47841475162
"""AC-PROV-029: schemas/manifest.schema.json reports exactly the expected
errors for malformed `assets` and `drivers` entries (R-PROV-024)."""

import copy

import pytest

import provenance_writer  # noqa: F401  (module under test)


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
    return copy.deepcopy(
        {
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
        }
    )


def m_with(key, value):
    m = make_m()
    m[key] = copy.deepcopy(value)
    return m


def every_value_none(x):
    return {k: None for k in x}


def plus_x(x):
    out = copy.deepcopy(x)
    out["x"] = 1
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
        ["/assets/0: missing " + k for k in S],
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
        m_with("assets", [plus_x(S)]),
        ["/assets/0: unexpected x"],
    ),
    (
        "assets-version-none",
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
        ["/drivers/0: missing " + k for k in D],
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
        m_with("drivers", [plus_x(D)]),
        ["/drivers/0: unexpected x"],
    ),
    (
        "drivers-version-none",
        m_with("drivers", [with_versions(D, {"node": None})]),
        ["/drivers/0/versions/node: expected string"],
    ),
]


def test_valid_manifest_m_has_no_errors(asset_runner):
    run = asset_runner("schemas/manifest.schema.json")
    assert run("validate", [make_m()]) == []


@pytest.mark.parametrize(
    "instance,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_manifest_schema_assets_and_drivers_errors(asset_runner, instance, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected