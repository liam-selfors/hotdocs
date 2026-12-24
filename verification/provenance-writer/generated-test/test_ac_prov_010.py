# hotdocs-criterion: sha256:8f3e8081b87a31b9dd63e74fe79a32c013b0c0c5d8425d2bcb79164572934aab
"""AC-PROV-010: after write_provenance, gen/<slug>/.provenance.json and
verification/<slug>/.provenance.json are byte-identical (R-PROV-010)."""

import json

import provenance_writer


def _paths(repo_root, slug):
    return (
        repo_root / "gen" / slug / ".provenance.json",
        repo_root / "verification" / slug / ".provenance.json",
    )


def _assert_identical(repo_root, slug):
    gen_path, ver_path = _paths(repo_root, slug)
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    gen_bytes = gen_path.read_bytes()
    ver_bytes = ver_path.read_bytes()
    assert gen_bytes, "gen manifest is empty"
    assert gen_bytes == ver_bytes
    parsed = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(parsed, dict)
    return parsed


def _minimal_inputs(component_id):
    return {
        "component_id": component_id,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def test_minimal_call_writes_byte_identical_copies(tmp_path):
    provenance_writer.write_provenance("comp-foo", _minimal_inputs("comp-foo"), tmp_path)
    _assert_identical(tmp_path, "foo")


def test_populated_call_writes_byte_identical_copies(tmp_path):
    slug = "widget"
    component_id = "comp-" + slug

    # A component.md giving depends_on, and code beside the manifest.
    comp_dir = tmp_path / "specs" / "components" / slug
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: " + component_id + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [comp-zeta, comp-alpha]\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n\n# Widget\n",
        encoding="utf-8",
    )
    code_dir = tmp_path / "gen" / slug
    code_dir.mkdir(parents=True)
    (code_dir / "widget.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    test_dir = tmp_path / "verification" / slug / "generated-test"
    test_dir.mkdir(parents=True)
    (test_dir / "test_ac_widget_001.py").write_text(
        "def test_x():\n    assert True\n", encoding="utf-8"
    )

    hash_a = "sha256:" + "a" * 64
    hash_b = "sha256:" + "b" * 64
    hash_c = "sha256:" + "c" * 64

    inputs = {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": hash_a,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"widget.py": "def run():\n    return 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": ["R-WIDGET-002"],
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": {
            "component_id": component_id,
            "criteria": [
                {"id": "AC-WIDGET-001", "covers": "R-WIDGET-001",
                 "kind": "compiled", "result": "pass"},
            ],
            "requirement_results": {"R-WIDGET-001": "pass"},
            "interface_drift": False,
            "interface_drift_findings": [],
            "mutation_score": 0.9,
            "mutation_error": None,
            "mutation_threshold": 0.8,
            "mutation_mutants": 10,
            "mutation_killed": 9,
            "mutation_survivors": ["widget.py:2: 1 -> 2"],
            "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": hash_b, "versions": {"python": "3.12.4"},
                        "lockfile_sha256": None}],
            "drivers": [],
            "overall": "pass",
        },
        "license_scan_result": {
            "component_id": component_id,
            "gate_version": "license_scanner@4.0.0-no-reference-corpus",
            "evaluated": False,
            "reason": "no-reference-corpus",
            "similarity_score": None,
            "block_threshold": None,
            "blocked": False,
            "matches": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "secret_scan_result": {
            "scope": "full",
            "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "digests": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": [
            {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
             "error_category": None, "failed_requirements": ["R-WIDGET-002"],
             "transcript_sha256": None},
            {"number": 2, "outcome": "passed", "retry_feedback": ["R-WIDGET-002"],
             "error_category": None, "failed_requirements": [],
             "transcript_sha256": None},
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": hash_a, "dependency_code": hash_c},
    }

    provenance_writer.write_provenance(component_id, inputs, tmp_path)
    _assert_identical(tmp_path, slug)


def test_stale_copy_in_one_location_is_replaced_so_both_match(tmp_path):
    slug = "foo"
    gen_path, ver_path = _paths(tmp_path, slug)
    gen_path.parent.mkdir(parents=True)
    ver_path.parent.mkdir(parents=True)
    gen_path.write_text('{"stale": "gen"}\n', encoding="utf-8")
    ver_path.write_text('{"stale": "verification"}\n', encoding="utf-8")

    provenance_writer.write_provenance("comp-foo", _minimal_inputs("comp-foo"), tmp_path)

    parsed = _assert_identical(tmp_path, slug)
    assert "stale" not in parsed