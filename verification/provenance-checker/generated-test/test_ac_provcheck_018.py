# hotdocs-criterion: sha256:6e0719b97b8b0d3d20d87b873a13236bbac7ac6aa0210e007ce13dddd3e49aaa
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(repo_root, *args):
    return subprocess.run(
        [
            "git",
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "-c",
            "commit.gpgsign=false",
        ]
        + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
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
        "    return " + repr(provision_result) + "\n"
    )


def fake_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def manifest_text(assets, indent=2):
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
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
        "code_files": {},
    }
    return json.dumps(manifest, indent=indent, sort_keys=False) + "\n"


def write_manifests(repo_root, text):
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter_source())
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nFixed text.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_adapter_source())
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
    write(repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md", "x")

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
    assets = [p_entry, fake_entry]

    write_manifests(repo_root, manifest_text(assets))

    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "init")
    return assets


@pytest.fixture
def committed(tmp_path, monkeypatch):
    # Keep git from finding any repository above the temporary directory.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    repo_root = tmp_path / "repo"
    assets = build_repo(repo_root)
    return repo_root, assets


def test_unchanged_spec_inputs_give_hash_formula_differs(committed):
    repo_root, _ = committed
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_uncommitted_spec_change_gives_spec_bundle_hash_differs(committed):
    repo_root, _ = committed
    req = repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md"
    req.write_text("y", encoding="utf-8")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_generator_gate_change_gives_spec_bundle_hash_differs(committed):
    repo_root, _ = committed
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"generator": "g@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_modified_manifest_gives_spec_bundle_hash_differs(committed, tmp_path):
    repo_root, assets = committed
    copy = tmp_path / "modified"
    shutil.copytree(str(repo_root), str(copy))
    # Same content, different bytes: the manifest is modified in the working tree.
    write_manifests(copy, manifest_text(assets, indent=4))
    status = git(copy, "status", "--porcelain", "--", "gen/foo/.provenance.json").stdout
    assert status.strip() != ""
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, copy
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_not_a_git_repository_gives_spec_bundle_hash_differs(committed, tmp_path):
    repo_root, _ = committed
    copy = tmp_path / "nogit"
    shutil.copytree(str(repo_root), str(copy))
    shutil.rmtree(str(copy / ".git"))
    assert not (copy / ".git").exists()
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, copy
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"