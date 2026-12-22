# hotdocs-criterion: sha256:113fefc2afacd370f10747a99626ce9639ada95641249424414b91ecc61ac8b6
"""AC-PROV-027 (R-PROV-024): schemas/manifest.schema.json validates exactly
the provenance manifest's shape, with the exact errors the criterion lists."""

import copy

import pytest

import provenance_writer  # noqa: F401  (component under test)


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
    m = make_m()
    m[key] = value
    return m


def m_every_value_none():
    return {k: None for k in make_m()}


CASES = [
    ("valid", make_m, []),
    ("none", lambda: None, ["/: expected object"]),
    ("empty", lambda: {}, ["/: missing " + k for k in make_m()]),
    (
        "every_value_none",
        m_every_value_none,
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


def test_m_has_its_documented_key_order():
    assert list(make_m()) == [
        "spec_bundle_hash", "spec_bundle_parts", "model_pin", "prompt_version",
        "retry_feedback", "generation", "attempts", "attempt_history",
        "pipeline_version", "gate_versions", "provenance_hit", "generated_at",
        "verification_run_id", "verification_report", "license_scan",
        "secret_scan", "assets", "drivers", "code_files",
    ]


@pytest.mark.parametrize(
    "build,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_manifest_schema_validate(asset_runner, build, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [build()])
    assert list(result) == expected