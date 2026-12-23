# hotdocs-criterion: sha256:cc6dd7b6b863907b88d974ff01d9fa4cfd9cd6f7fc97c2f1247482e66d3647b6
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
    "depends_on": [],
}

S_KEYS = list(S.keys())
D_KEYS = list(D.keys())


def m_with(key, value):
    instance = copy.deepcopy(M)
    instance[key] = copy.deepcopy(value)
    return instance


def every_value_none(obj):
    return {k: None for k in obj}


def plus_x(obj):
    out = copy.deepcopy(obj)
    out["x"] = 1
    return out


def with_versions(obj, versions):
    out = copy.deepcopy(obj)
    out["versions"] = versions
    return out


CASES = [
    (
        "assets-none-item",
        m_with("assets", [None]),
        ["/assets/0: expected object"],
    ),
    (
        "assets-empty-item",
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
        "assets-unexpected-key",
        m_with("assets", [plus_x(S)]),
        ["/assets/0: unexpected x"],
    ),
    (
        "assets-version-not-string",
        m_with("assets", [with_versions(S, {"python": None})]),
        ["/assets/0/versions/python: expected string"],
    ),
    (
        "drivers-none-item",
        m_with("drivers", [None]),
        ["/drivers/0: expected object"],
    ),
    (
        "drivers-empty-item",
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
        "drivers-unexpected-key",
        m_with("drivers", [plus_x(D)]),
        ["/drivers/0: unexpected x"],
    ),
    (
        "drivers-version-not-string",
        m_with("drivers", [with_versions(D, {"node": None})]),
        ["/drivers/0/versions/node: expected string"],
    ),
]


def test_valid_manifest_m_validates(asset_runner):
    run = asset_runner("schemas/manifest.schema.json")
    assert run("validate", [copy.deepcopy(M)]) == []


@pytest.mark.parametrize(
    "instance,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_prov_029_asset_and_driver_entries(asset_runner, instance, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected