# hotdocs-criterion: sha256:34c81b22c0f7d4ecee8eb239e887dbd4354efebdc0d22c2be9d4a6d951aa2852
import hashlib
import json
import shutil
import subprocess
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


def git(repo_root, *args):
    cmd = [
        "git",
        "-c", "user.name=t",
        "-c", "user.email=t@example.com",
        "-c", "commit.gpgsign=false",
    ] + list(args)
    return subprocess.run(
        cmd, cwd=str(repo_root), check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    python_provision = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    python_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(python_provision) + "\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_src)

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
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_src)
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fixed definition for the fake kind.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** - a thing.\n")

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [t]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "x",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nIt holds x.\n",
    )

    pa = sha_of(repo_root / "gen" / "kind-python" / "kind_python.py")
    d = sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py")
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": d,
        "adapter_sha256": a,
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    expected_assets = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "gate_versions": {"verifier": "v@1"},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": expected_assets,
        "drivers": [],
    }
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2) + "\n")

    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "fixture")
    tracked = git(repo_root, "ls-files", "--", "gen/foo/.provenance.json").stdout.strip()
    assert tracked == "gen/foo/.provenance.json"
    return repo_root


@pytest.fixture
def repo(tmp_path):
    return build_repo(tmp_path / "repo")


def test_committed_repo_with_only_hash_and_allowed_gate_difference_is_hash_formula_differs(repo):
    result = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_uncommitted_spec_change_keeps_spec_bundle_hash_differs(repo):
    req = repo / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md"
    req.write_text("y", encoding="utf-8")
    result = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_generator_gate_difference_keeps_spec_bundle_hash_differs(repo):
    result = provenance_checker.check_provenance("comp-foo", H2, {"generator": "g@2"}, repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_modified_manifest_in_working_tree_keeps_spec_bundle_hash_differs(repo, tmp_path):
    copy = tmp_path / "modified-copy"
    shutil.copytree(str(repo), str(copy), symlinks=True)
    manifest_path = copy / "gen" / "foo" / ".provenance.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_path.write_text(json.dumps(data, indent=4, sort_keys=True) + "\n\n", encoding="utf-8")
    status = git(copy, "status", "--porcelain", "--", "gen/foo/.provenance.json").stdout
    assert status.strip() != ""

    result = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, copy)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_copy_without_git_directory_keeps_spec_bundle_hash_differs(repo, tmp_path):
    copy = tmp_path / "nogit-copy"
    shutil.copytree(str(repo), str(copy), symlinks=True, ignore=shutil.ignore_patterns(".git"))
    assert not (copy / ".git").exists()

    result = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, copy)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"