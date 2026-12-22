# hotdocs-criterion: sha256:c909858c7e30d6fabe780eef1b29b332bab7dc38ad95ad7d9e8ccba8abffac25
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
GATES = {"license_scanner": "1"}
GATES_JSON = json.dumps(GATES)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _build_repo(repo_root):
    repo_root = Path(repo_root)

    # Fake python adapter (D344), so no real environment is needed.
    adapter_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("") + ", "
        + repr("test_author") + ": " + repr("") + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\n"
        "        " + repr("ok") + ": True,\n"
        "        " + repr("reason") + ": " + repr("") + ",\n"
        "        " + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4")
        + ", " + repr("packages") + ": " + repr(PK) + "},\n"
        "        " + repr("lockfile_sha256") + ": None,\n"
        "        " + repr("interpreter") + ": " + repr("/fake/python") + ",\n"
        "    }\n"
    )
    adapter = _write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_src)

    # comp-foo's component.md: no assets, no drivers, not sealed.
    component_md = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", component_md)

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    manifest = {
        "spec_bundle_hash": "sha256:0a1b",
        "gate_versions": dict(GATES),
        "verification_report": {"criteria": [], "overall": "pass"},
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
    }
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))
    return repo_root


def test_json_hit_returns_0_and_hit_true(tmp_path, capsys):
    repo_root = _build_repo(tmp_path / "repo")
    capsys.readouterr()
    code = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash=sha256:0a1b",
        "--gate-versions=" + GATES_JSON,
        "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out)
    assert field(data, "hit") is True


def test_text_miss_with_space_separated_flags_returns_0(tmp_path, capsys):
    repo_root = _build_repo(tmp_path / "repo")
    capsys.readouterr()
    code = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash", "sha256:ffff",
        "--gate-versions", GATES_JSON,
        "--repo-root", str(repo_root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert "miss" in out


def _usage_cases(repo):
    hash_arg = "--spec-bundle-hash=sha256:0a1b"
    gates_arg = "--gate-versions=" + GATES_JSON
    root_arg = "--repo-root=" + repo
    return {
        "missing_hash": ["check", "comp-foo", gates_arg, root_arg, "--format=json"],
        "hash_without_prefix": ["check", "comp-foo", "--spec-bundle-hash=0a1b",
                                gates_arg, root_arg, "--format=json"],
        "gate_versions_not_object": ["check", "comp-foo", hash_arg,
                                     "--gate-versions", "[1]", root_arg, "--format=json"],
        "bogus_format": ["check", "comp-foo", hash_arg, gates_arg, root_arg,
                         "--format=bogus"],
        "unknown_argument": ["check", "comp-foo", hash_arg, gates_arg, root_arg,
                             "--format=json", "--hotdocs-smoke-unknown"],
        "repo_root_last_no_value": ["check", "comp-foo", hash_arg, gates_arg,
                                    "--format=json", "--repo-root"],
    }


@pytest.mark.parametrize("case", [
    "missing_hash",
    "hash_without_prefix",
    "gate_versions_not_object",
    "bogus_format",
    "unknown_argument",
    "repo_root_last_no_value",
])
def test_usage_errors_return_2(tmp_path, capsys, case):
    repo_root = _build_repo(tmp_path / "repo")
    argv = _usage_cases(str(repo_root))[case]
    code = provenance_checker.main(argv)
    capsys.readouterr()
    assert code == 2