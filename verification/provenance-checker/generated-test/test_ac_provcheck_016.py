# hotdocs-criterion: sha256:e6609512bb06a1d39017fe551622de7e3a93860cd40e3ebebf8225185aed94ea
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


H = "sha256:" + "a" * 64
H2 = "sha256:" + "b" * 64
S = "sha256:" + "c" * 64
S2 = "sha256:" + "d" * 64
D = "sha256:" + "e" * 64
D2 = "sha256:" + "f" * 64
PK = "sha256:" + "a" * 64


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def license_scan():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_scan():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def build_repo(repo_root, with_parts=True):
    repo_root = Path(repo_root)

    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True)
    py_provision = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    py_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(py_provision) + "\n"
    )
    (py_dir / "kind_python.py").write_text(py_src)

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Fake asset kind\n\nFixed text.\n")

    fake_dir = repo_root / "gen" / "kind-fake"
    fake_dir.mkdir(parents=True)
    fake_provision = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    fake_src = (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(fake_provision) + "\n"
    )
    (fake_dir / "kind_fake.py").write_text(fake_src)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(py_dir / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    E = [
        P,
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(arch / "asset-kind-fake.md"),
            "adapter_sha256": sha(fake_dir / "kind_fake.py"),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": {"spec": S, "dependency_code": D} if with_parts else None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": E,
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    data = json.dumps(manifest, indent=2)
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(data)
    ver_foo = repo_root / "verification" / "foo"
    ver_foo.mkdir(parents=True)
    (ver_foo / ".provenance.json").write_text(data)
    return repo_root


def test_dependency_code_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {}, repo_root, {"spec": S, "dependency_code": D2}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


@pytest.mark.parametrize(
    "with_parts,parts",
    [
        (True, {"spec": S2, "dependency_code": D2}),
        (True, None),
        (False, {"spec": S, "dependency_code": D2}),
    ],
    ids=["spec-differs", "no-parts-given", "manifest-has-no-parts"],
)
def test_spec_bundle_hash_differs(tmp_path, with_parts, parts):
    repo_root = build_repo(tmp_path / "repo", with_parts=with_parts)
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {}, repo_root, parts
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_verifier_change_still_dependency_code_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@1"}, repo_root,
        {"spec": S, "dependency_code": D2},
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_generator_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"generator": "g@2"}, repo_root,
        {"spec": S, "dependency_code": D2},
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_matching_hash_hits_despite_parts(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H, {}, repo_root, {"spec": S, "dependency_code": D2}
    )
    assert field(result, "hit") is True
    assert field(result, "reason") is None