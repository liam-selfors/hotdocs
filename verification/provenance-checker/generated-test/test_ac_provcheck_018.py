# hotdocs-criterion: sha256:0790d6e62889dc8d17c84c1d0891783cbaab2d2c4ee72a5dd0acc1e96023f193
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


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(root, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(root), check=True, capture_output=True, text=True,
    )


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def manifest_for(assets):
    return {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": 1, "tool_calls": 0,
                       "isolation": None},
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
        "depends_on": [],
    }


def write_manifest(root, manifest, indent):
    text = json.dumps(manifest, indent=indent) + "\n"
    write(root / "gen" / "foo" / ".provenance.json", text)
    write(root / "verification" / "foo" / ".provenance.json", text)


def build_repo(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")

    python_provision = {"ok": True, "reason": "", "versions": {"python": "3.12.4", "packages": PK},
                        "lockfile_sha256": None, "interpreter": "/fake/python"}
    kind_python = root / "gen" / "kind-python" / "kind_python.py"
    write(kind_python,
          "KIND = " + repr("python") + "\n"
          "\n"
          "def guidance():\n"
          "    return " + repr({"generator": "", "test_author": ""}) + "\n"
          "\n"
          "def provision(repo_root):\n"
          "    return " + repr(python_provision) + "\n")

    fake_def = root / "specs" / "architecture" / "asset-kind-fake.md"
    write(fake_def, "# Asset kind fake\n\nA fixed definition.\n")

    fake_provision = {"ok": True, "reason": "", "versions": {"fakec": "2.0.0"},
                      "lockfile_sha256": None}
    kind_fake = root / "gen" / "kind-fake" / "kind_fake.py"
    write(kind_fake,
          "KIND = " + repr("fake") + "\n"
          "\n"
          "def guidance():\n"
          "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
          "\n"
          "def provision(repo_root):\n"
          "    return " + repr(fake_provision) + "\n")

    write(root / "specs" / "components" / "foo" / "component.md",
          "---\n"
          "id: comp-foo\n"
          "title: Foo\n"
          "status: draft\n"
          "owners: [t]\n"
          "depends_on: []\n"
          "assets: [fake:static/a.fake]\n"
          "---\n"
          "\n"
          "# Foo\n")
    write(root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md", "x")
    write(root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
          "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nFoo does x.\n")

    P = {"kind": "python", "path": ".", "definition_sha256": None,
         "adapter_sha256": sha(kind_python),
         "versions": {"python": "3.12.4", "packages": PK}, "lockfile_sha256": None}
    F = {"kind": "fake", "path": "static/a.fake", "definition_sha256": sha(fake_def),
         "adapter_sha256": sha(kind_fake), "versions": {"fakec": "2.0.0"},
         "lockfile_sha256": None}
    manifest = manifest_for([P, F])
    write_manifest(root, manifest, 2)

    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "record manifest and spec")
    return root, manifest


@pytest.fixture(autouse=True)
def _no_parent_repo(tmp_path, monkeypatch):
    # Keep git from discovering any repository above the test's own directories.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))


def test_unchanged_spec_inputs_give_hash_formula_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_uncommitted_spec_change_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    (repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md").write_text("y")
    result = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_generator_change_modified_manifest_or_no_git_keep_spec_bundle_hash_differs(tmp_path):
    repo_root, manifest = build_repo(tmp_path / "repo")

    modified = tmp_path / "modified"
    shutil.copytree(str(repo_root), str(modified), symlinks=True)
    write_manifest(modified, manifest, 4)
    status = git(modified, "status", "--porcelain", "--", "gen/foo/.provenance.json").stdout
    assert status.strip() != ""

    nogit = tmp_path / "nogit"
    shutil.copytree(str(repo_root), str(nogit), symlinks=True)
    shutil.rmtree(str(nogit / ".git"))
    assert not (nogit / ".git").exists()

    reasons = []
    r1 = provenance_checker.check_provenance("comp-foo", H2, {"generator": "g@2"}, repo_root)
    reasons.append(("generator change", field(r1, "hit"), field(r1, "reason")))
    r2 = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, modified)
    reasons.append(("modified manifest", field(r2, "hit"), field(r2, "reason")))
    r3 = provenance_checker.check_provenance("comp-foo", H2, {"verifier": "v@2"}, nogit)
    reasons.append(("no git", field(r3, "hit"), field(r3, "reason")))

    for name, hit, reason in reasons:
        assert hit is False, name
        assert reason == "spec_bundle_hash differs", (name, reason)