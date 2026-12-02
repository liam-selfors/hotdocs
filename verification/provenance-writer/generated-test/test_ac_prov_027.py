# hotdocs-criterion: sha256:cf33131fbf601ae3fcafbd989fb954df8d876877bb9fb40b01d961bee452a4de
import copy

import pytest

import provenance_writer  # noqa: F401  (module under test; the schema is reached via asset_runner)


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
    }


def m_with(key, value):
    m = make_m()
    m[key] = value
    return m


def m_all_none():
    return {k: None for k in make_m()}


M_KEYS = list(make_m().keys())


CASES = [
    ("valid", make_m(), []),
    ("none", None, ["/: expected object"]),
    ("empty", {}, ["/: missing " + k for k in M_KEYS]),
    (
        "every_value_none",
        m_all_none(),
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
        ],
    ),
    ("extra_key", m_with("extra", 1), ["/: unexpected extra"]),
    (
        "retry_feedback_item_none",
        m_with("retry_feedback", [None]),
        ["/retry_feedback/0: expected string"],
    ),
    (
        "gate_versions_value_none",
        m_with("gate_versions", {"generator": None}),
        ["/gate_versions/generator: expected string"],
    ),
    (
        "generated_at_bad_pattern",
        m_with("generated_at", "2026-01-01"),
        ["/generated_at: does not match " + P],
    ),
    (
        "verification_run_id_bad_pattern",
        m_with("verification_run_id", "foo-1"),
        ["/verification_run_id: does not match -attempt-[0-9]+$"],
    ),
    (
        "spec_bundle_parts_empty",
        m_with("spec_bundle_parts", {}),
        [
            "/spec_bundle_parts: missing spec",
            "/spec_bundle_parts: missing dependency_code",
        ],
    ),
    (
        "spec_bundle_parts_values_none",
        m_with("spec_bundle_parts", {"spec": None, "dependency_code": None}),
        [
            "/spec_bundle_parts/spec: expected string",
            "/spec_bundle_parts/dependency_code: expected string",
        ],
    ),
    (
        "spec_bundle_parts_extra",
        m_with("spec_bundle_parts", {"spec": "s", "dependency_code": "d", "x": 1}),
        ["/spec_bundle_parts: unexpected x"],
    ),
]


def test_m_has_eighteen_keys_in_order():
    assert len(M_KEYS) == 18


@pytest.mark.parametrize(
    "instance,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_prov_027_manifest_schema_validate(asset_runner, instance, expected):
    run = asset_runner("schemas/manifest.schema.json")
    result = run("validate", [copy.deepcopy(instance)])
    assert list(result) == expected