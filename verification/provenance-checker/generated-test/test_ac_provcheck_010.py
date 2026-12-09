# hotdocs-criterion: sha256:b3c9389a4dcf32eb8711a16ec606910762357f95c32acf5bb7593f716acb31c3
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _python_adapter_source():
    versions = {"python": "3.12.4", "packages": PK}
    result = {
        "ok": True,
        "reason": "",
        "versions": versions,
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(result) + "\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {" + repr("names") + ": []}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def _build_repo(repo_root: Path) -> None:
    # Fake python adapter (implicit python asset).
    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    adapter_path = kind_dir / "kind_python.py"
    adapter_path.write_text(_python_adapter_source())
    pa = "sha256:" + hashlib.sha256(adapter_path.read_bytes()).hexdigest()

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    # Component frontmatter: not sealed, no assets line.
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "mutation_score": 0.95,
        "mutation_error": None,
        "assets": [python_entry],
        "drivers": [],
        "overall": "pass",
    }

    manifest = {
        "spec_bundle_hash": "sha256:0a1b",
        "gate_versions": {"license_scanner": "1"},
        "verification_report": verification_report,
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
    }
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest, indent=2))


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _build_repo(root)
    return root


def test_hit_json_equals_form(repo_root, capsys):
    rc = provenance_checker.main([
        "check",
        "comp-foo",
        "--spec-bundle-hash=sha256:0a1b",
        "--gate-versions=" + json.dumps({"license_scanner": "1"}),
        "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert rc == 0, out
    doc = json.loads(out)
    assert field(doc, "hit") is True


def test_miss_text_next_argument_form(repo_root, capsys):
    rc = provenance_checker.main([
        "check",
        "comp-foo",
        "--spec-bundle-hash",
        "sha256:ffff",
        "--gate-versions",
        json.dumps({"license_scanner": "1"}),
        "--repo-root",
        str(repo_root),
        "--format",
        "text",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "miss" in out


def _usage_cases(repo_root):
    gv = json.dumps({"license_scanner": "1"})
    rr = "--repo-root=" + str(repo_root)
    return {
        "missing spec-bundle-hash": [
            "check", "comp-foo", "--gate-versions=" + gv, rr, "--format=json",
        ],
        "hash without sha256 prefix": [
            "check", "comp-foo", "--spec-bundle-hash=0a1b", "--gate-versions=" + gv, rr,
        ],
        "gate-versions not an object": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", "--gate-versions", "[1]", rr,
        ],
        "bogus format": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", "--gate-versions=" + gv, rr,
            "--format=bogus",
        ],
        "unknown argument": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", "--gate-versions=" + gv, rr,
            "--hotdocs-smoke-unknown",
        ],
        "repo-root last with no value": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", "--gate-versions=" + gv,
            "--repo-root",
        ],
    }


@pytest.mark.parametrize(
    "case",
    [
        "missing spec-bundle-hash",
        "hash without sha256 prefix",
        "gate-versions not an object",
        "bogus format",
        "unknown argument",
        "repo-root last with no value",
    ],
)
def test_usage_errors_return_2(repo_root, capsys, monkeypatch, case):
    monkeypatch.chdir(repo_root)
    argv = _usage_cases(repo_root)[case]
    rc = provenance_checker.main(argv)
    capsys.readouterr()
    assert rc == 2, case