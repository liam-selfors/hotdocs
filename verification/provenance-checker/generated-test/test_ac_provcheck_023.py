# hotdocs-criterion: sha256:05631e20508fb4cedfbdeac84fbace2dfb7ebec33180bc9c2365056badb51e19
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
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


def component_md(depends_on_line, reworded):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        + depends_on_line + "\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "Foo does a thing.\n"
    )
    if reworded:
        text += "\n# Foo, reworded\n"
    return text


def build_repo(tmp_path, manifest_depends_on, depends_on_line, reworded):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # Fake python adapter.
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

    # Fake asset kind.
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Asset kind fake\n\nFixed text.\n")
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

    # component.md
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(component_md(depends_on_line, reworded))

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(py_dir / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    E = [
        P,
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha_of(arch / "asset-kind-fake.md"),
            "adapter_sha256": sha_of(fake_dir / "kind_fake.py"),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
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
        "gate_versions": {"verifier": "v@1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": E,
        "drivers": [],
        "code_files": {},
        "depends_on": manifest_depends_on,
        "indirect_code": None,
        "testing_hash": None,
    }
    data = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_bytes(data)
    ver_foo = repo_root / "verification" / "foo"
    ver_foo.mkdir(parents=True)
    (ver_foo / ".provenance.json").write_bytes(data)
    return repo_root


@pytest.mark.parametrize(
    "manifest_depends_on, depends_on_line, reworded, expected_reason",
    [
        (["comp-bar"], "depends_on: [comp-baz]", False, "depends_on changed"),
        (["comp-bar"], "depends_on: [comp-bar]", True, "spec_bundle_hash differs"),
        (["comp-baz"], "depends_on: [comp-baz]", True, "spec_bundle_hash differs"),
    ],
    ids=["depends_on-changed", "prose-reworded", "manifest-already-updated"],
)
def test_ac_provcheck_023(
    tmp_path, monkeypatch, manifest_depends_on, depends_on_line, reworded, expected_reason
):
    repo_root = build_repo(tmp_path, manifest_depends_on, depends_on_line, reworded)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(repo_root.parent))

    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@1"}, repo_root
    )

    assert field(result, "hit") is False
    assert field(result, "reason") == expected_reason
    assert field(result, "notes") == []