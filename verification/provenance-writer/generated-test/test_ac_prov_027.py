# hotdocs-criterion: sha256:0e4f108abffe74bbf1d4b56b1aad02b62938108d6231afbfb19f86c7dcc6b939
"""AC-PROV-027 (covers R-PROV-024): schemas/manifest.schema.json validates
exactly the provenance manifest shape, place by place."""

import copy

import pytest

import provenance_writer  # noqa: F401  (the component under test)


REQUIRED = [
    "spec_bundle_hash",
    "spec_bundle_parts",
    "model_pin",
    "prompt_version",
    "retry_feedback",
    "generation",
    "attempts",
    "attempt_history",
    "pipeline_version",
    "gate_versions",
    "provenance_hit",
    "generated_at",
    "verification_run_id",
    "verification_report",
    "license_scan",
    "secret_scan",
    "assets",
    "drivers",
    "code_files",
    "depends_on",
    "indirect_code",
    "testing_hash",
]

P = "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"


def _hash(ch):
    return "sha256:" + ch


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
    "adapter_sha256": _hash("a"),
    "versions": {"python": "3.14"},
    "lockfile_sha256": None,
}
D = {
    "name": "browser",
    "definition_sha256": None,
    "adapter_sha256": _hash("b"),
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
    "code_files": {"gen/foo/foo.py": _hash("c")},
    "depends_on": [],
    "indirect_code": None,
    "testing_hash": None,
}


def m_with(key, value):
    instance = copy.deepcopy(M)
    instance[key] = value
    return instance


def every_value_none(obj):
    return {k: None for k in obj}


CASES = [
    ("valid", lambda: copy.deepcopy(M), []),
    ("none", lambda: None, ["/: expected object"]),
    ("empty", lambda: {}, ["/: missing " + k for k in REQUIRED]),
    (
        "every_value_none",
        lambda: every_value_none(M),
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
    ("extra", lambda: m_with("extra", 1), ["/: unexpected extra"]),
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
        "code_files_value",
        lambda: m_with("code_files", {"a.py": None}),
        ["/code_files/a.py: expected string"],
    ),
    (
        "depends_on_item",
        lambda: m_with("depends_on", [None]),
        ["/depends_on/0: expected string"],
    ),
    (
        "indirect_code_value",
        lambda: m_with("indirect_code", {"ledger": None}),
        ["/indirect_code/ledger: expected string"],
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
        lambda: m_with("spec_bundle_parts", {"spec": "s", "dependency_code": "d", "x": 1}),
        ["/spec_bundle_parts: unexpected x"],
    ),
]


@pytest.mark.parametrize(
    "build, expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_prov_027_manifest_schema(asset_runner, build, expected):
    run = asset_runner("schemas/manifest.schema.json")
    instance = build()
    result = run("validate", [instance])
    assert list(result) == expected