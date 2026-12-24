# hotdocs-criterion: sha256:ee0dc5ec6abe1c405fb4d25ea3e5513cd993ce45bd16e818ba0b39e781933569
"""AC-PROV-027 (covers R-PROV-024): schemas/manifest.schema.json validates
exactly the manifest shape, reporting exactly the expected errors."""

import copy

import pytest

import provenance_writer  # noqa: F401  (the component under test)


P = "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"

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


def m():
    return copy.deepcopy(M)


def m_with(key, value):
    instance = m()
    instance[key] = value
    return instance


def m_all_none():
    return {k: None for k in M}


CASES = [
    ("valid", lambda: m(), []),
    ("none", lambda: None, ["/: expected object"]),
    ("empty", lambda: {}, ["/: missing " + k for k in M]),
    (
        "every_value_none",
        m_all_none,
        [
            "/generation: expected object",
            "/attempts: expected integer",
            "/attempt_history: expected array",
            "/pipeline_version: expected string",
            "/gate_versions: expected object",
            "/provenance_hit: expected boolean",
            "/generated_at: expected string",
            "/verification_run_id: expected string",
            "/license_scan: expected object",
            "/secret_scan: expected object",
            "/assets: expected array",
            "/drivers: expected array",
            "/code_files: expected object",
            "/depends_on: expected array",
        ],
    ),
    ("extra_key", lambda: m_with("extra", 1), ["/: unexpected extra"]),
    (
        "retry_feedback_item",
        lambda: m_with("retry_feedback", [None]),
        ["/retry_feedback/0: expected string"],
    ),
    (
        "gate_versions_value",
        lambda: m_with("gate_versions", {"generator": None}),
        ["/gate_versions/generator: expected string"],
    ),
    (
        "generated_at_pattern",
        lambda: m_with("generated_at", "2026-01-01"),
        ["/generated_at: does not match " + P],
    ),
    (
        "verification_run_id_pattern",
        lambda: m_with("verification_run_id", "foo-1"),
        ["/verification_run_id: does not match -attempt-[0-9]+$"],
    ),
    (
        "spec_bundle_parts_empty",
        lambda: m_with("spec_bundle_parts", {}),
        [
            "/spec_bundle_parts: missing spec",
            "/spec_bundle_parts: missing dependency_code",
        ],
    ),
    (
        "spec_bundle_parts_none_values",
        lambda: m_with("spec_bundle_parts", {"spec": None, "dependency_code": None}),
        [
            "/spec_bundle_parts/spec: expected string",
            "/spec_bundle_parts/dependency_code: expected string",
        ],
    ),
    (
        "spec_bundle_parts_extra",
        lambda: m_with(
            "spec_bundle_parts", {"spec": "s", "dependency_code": "d", "x": 1}
        ),
        ["/spec_bundle_parts: unexpected x"],
    ),
]


@pytest.mark.parametrize(
    "name,build,expected", CASES, ids=[c[0] for c in CASES]
)
def test_manifest_schema_validate(asset_runner, name, build, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [build()])
    assert result == expected, (name, result)