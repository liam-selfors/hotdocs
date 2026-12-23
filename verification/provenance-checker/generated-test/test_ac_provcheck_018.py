# hotdocs-criterion: sha256:2621e523667ebdb74b18fb750670b53bbf6388e3b63205f53f9c9aef8c378541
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

GIT = [
    "git",
    "-c", "user.name=t",
    "-c", "user.email=t@example.com",
    "-c", "commit.gpgsign=false",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(repo_root, *args):
    subprocess.run(
        GIT + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source():
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )


def fake_adapter_source():
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }) + "\n"
    )


def write_manifest(repo_root, manifest, indent=None):
    text = json.dumps(manifest, indent=indent)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    py_adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(py_adapter, python_adapter_source())

    fake_def = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    write(fake_def, "# Asset kind fake\n\nA fixed definition text.\n")
    fake_adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    write(fake_adapter, fake_adapter_source())

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "x",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\n",
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(py_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    F = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(fake_def),
        "adapter_sha256": sha(fake_adapter),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, F]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "gate_versions": {"verifier": "v@1"},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": E,
        "drivers": [],
        "code_files": {},
    }
    write_manifest(repo_root, manifest)

    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "fixture")
    return repo_root, manifest


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch):
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_CEILING_DIRECTORIES", "GIT_OBJECT_DIRECTORY"):
        monkeypatch.delenv(name, raising=False)


def test_committed_repo_with_only_allowed_gate_difference_is_hash_formula_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_uncommitted_spec_change_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    (repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md").write_text("y")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_generator_change_modified_manifest_or_no_git_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, manifest = build_repo(tmp_path / "repo")

    modified = tmp_path / "modified"
    shutil.copytree(str(repo_root), str(modified))
    write_manifest(modified, manifest, indent=2)

    nogit = tmp_path / "nogit"
    shutil.copytree(str(repo_root), str(nogit))
    shutil.rmtree(str(nogit / ".git"))
    assert not (nogit / ".git").exists()

    reasons = []
    r1 = provenance_checker.check_provenance(
        "comp-foo", H2, {"generator": "g@2"}, repo_root
    )
    reasons.append(field(r1, "reason"))
    r2 = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, modified
    )
    reasons.append(field(r2, "reason"))
    r3 = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, nogit
    )
    reasons.append(field(r3, "reason"))

    assert reasons == [
        "spec_bundle_hash differs",
        "spec_bundle_hash differs",
        "spec_bundle_hash differs",
    ]