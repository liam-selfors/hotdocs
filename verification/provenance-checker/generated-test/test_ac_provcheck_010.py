# hotdocs-criterion: sha256:c5517ebe2d40ee03e3610ac9bcace480d610b4292bfe9163a78922dbcc5f2026
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _python_adapter_source():
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("") + ", "
        + repr("test_author") + ": " + repr("") + "}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, "
        + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4") + ", "
        + repr("packages") + ": " + repr(PK) + "}, "
        + repr("lockfile_sha256") + ": None, "
        + repr("interpreter") + ": " + repr("/fake/python") + "}\n"
    )


def _build_repo(repo_root: Path):
    # Fake python asset-kind adapter.
    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True, exist_ok=True)
    adapter = kind_dir / "kind_python.py"
    adapter.write_text(_python_adapter_source(), encoding="utf-8")
    pa = "sha256:" + hashlib.sha256(adapter.read_bytes()).hexdigest()
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    # Component frontmatter: no assets, no drivers, not sealed.
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )

    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001",
             "kind": "generated-test", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 1,
        "mutation_killed": 1,
        "mutation_survivors": [],
        "assets": [p_entry],
        "drivers": [],
        "overall": "pass",
    }

    manifest = {
        "spec_bundle_hash": "sha256:0a1b",
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": 1,
                       "tool_calls": 0, "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {"license_scanner": "1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report,
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }
    text = json.dumps(manifest, indent=2)
    for sub in ("gen", "verification"):
        d = repo_root / sub / "foo"
        d.mkdir(parents=True, exist_ok=True)
        (d / ".provenance.json").write_text(text, encoding="utf-8")


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _build_repo(root)
    return root


def test_json_hit_with_equals_form(repo_root, capsys):
    rc = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash=sha256:0a1b",
        "--gate-versions=" + json.dumps({"license_scanner": "1"}),
        "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    result = json.loads(out)
    assert field(result, "hit") is True


def test_text_miss_with_separate_values(repo_root, capsys):
    rc = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash", "sha256:ffff",
        "--gate-versions", json.dumps({"license_scanner": "1"}),
        "--repo-root", str(repo_root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "miss" in out


def _usage_cases(root):
    gv = json.dumps({"license_scanner": "1"})
    r = str(root)
    return [
        # missing --spec-bundle-hash
        ["check", "comp-foo", "--gate-versions=" + gv, "--repo-root=" + r],
        # hash without sha256: prefix
        ["check", "comp-foo", "--spec-bundle-hash=0a1b",
         "--gate-versions=" + gv, "--repo-root=" + r],
        # gate versions not a JSON object
        ["check", "comp-foo", "--spec-bundle-hash=sha256:0a1b",
         "--gate-versions", "[1]", "--repo-root=" + r],
        # invalid --format
        ["check", "comp-foo", "--spec-bundle-hash=sha256:0a1b",
         "--gate-versions=" + gv, "--repo-root=" + r, "--format=bogus"],
        # unknown argument
        ["check", "comp-foo", "--spec-bundle-hash=sha256:0a1b",
         "--gate-versions=" + gv, "--repo-root=" + r,
         "--hotdocs-smoke-unknown"],
        # --repo-root last with no value
        ["check", "comp-foo", "--spec-bundle-hash=sha256:0a1b",
         "--gate-versions=" + gv, "--repo-root"],
    ]


@pytest.mark.parametrize("index", range(6))
def test_usage_errors_return_2(repo_root, capsys, index):
    argv = _usage_cases(repo_root)[index]
    rc = provenance_checker.main(argv)
    capsys.readouterr()
    assert rc == 2