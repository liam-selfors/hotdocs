# hotdocs-criterion: sha256:55210e1e025917c915874bef73080966924ddaafda003ef4a232af832b3a9d22
import hashlib
import json
import os
import subprocess
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


H = "sha256:" + "a" * 64
H2 = "sha256:" + "b" * 64
PK = "sha256:" + "a" * 64


def _env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(cwd), check=True, capture_output=True, text=True, env=_env(),
    )


def commit(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")
    return git(repo_root, "rev-parse", "HEAD").stdout.strip()


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


KIND_PYTHON_SRC = (
    "KIND = " + repr("python") + "\n"
    "PK = " + repr("sha256:") + " + " + repr("a") + " * 64\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("") + ", "
    + repr("test_author") + ": " + repr("") + "}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
    + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4") + ", "
    + repr("packages") + ": PK}, " + repr("lockfile_sha256") + ": None, "
    + repr("interpreter") + ": " + repr("/fake/python") + "}\n"
)

KIND_FAKE_SRC = (
    "KIND = " + repr("fake") + "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("G.") + ", "
    + repr("test_author") + ": " + repr("T.") + "}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
    + repr("versions") + ": {" + repr("fakec") + ": " + repr("2.0.0") + "}, "
    + repr("lockfile_sha256") + ": None}\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: [comp-bar]\n"
    "assets: [fake:static/a.fake]\n"
    "---\n"
    "\n"
    "# Foo\n"
)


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


def build_root(repo_root):
    repo_root.mkdir(parents=True)
    git(repo_root, "init", "-q")

    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
          "# Asset kind: fake\n\nA fixed definition.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", KIND_FAKE_SRC)
    write(repo_root / "specs" / "components" / "foo" / "component.md", COMPONENT_MD)
    write(repo_root / "gen" / "bar" / "bar.py", "x = 1\n")
    write(repo_root / "gen" / "bar" / ".provenance.json", "{}")

    P = {
        "kind": "python", "path": ".", "definition_sha256": None,
        "adapter_sha256": sha(repo_root / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake", "path": "static/a.fake",
        "definition_sha256": sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
        "adapter_sha256": sha(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": None,
                       "tool_calls": None, "isolation": None},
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
        "indirect_code": None,
        "testing_hash": None,
    }
    text = json.dumps(manifest, indent=2) + "\n"
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)

    root_commit = commit(repo_root)
    return root_commit


def clone(repo_root, dest, depth):
    git(repo_root, "clone", "-q", "--depth", str(depth),
        "file://" + str(repo_root), str(dest))
    return dest


def is_shallow(clone_dir):
    out = git(clone_dir, "rev-parse", "--git-path", "shallow").stdout.strip()
    p = Path(out)
    if not p.is_absolute():
        p = clone_dir / p
    return p.is_file()


def manifest_commit(clone_dir):
    return git(clone_dir, "log", "-1", "--format=%H", "--",
               "gen/foo/.provenance.json").stdout.strip()


def call(clone_dir):
    return provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, clone_dir)


def test_spec_change_with_shallow_boundary_keeps_spec_bundle_hash_differs(tmp_path):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    build_root(repo_root)
    cmd = repo_root / "specs" / "components" / "foo" / "component.md"
    cmd.write_text(cmd.read_text() + "Reworded.\n")
    second = commit(repo_root)

    c1 = clone(repo_root, base / "clone1", 1)
    assert is_shallow(c1)
    assert manifest_commit(c1) == second

    result = call(c1)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_spec_change_with_full_clone_keeps_spec_bundle_hash_differs(tmp_path):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    root_commit = build_root(repo_root)
    cmd = repo_root / "specs" / "components" / "foo" / "component.md"
    cmd.write_text(cmd.read_text() + "Reworded.\n")
    commit(repo_root)

    c3 = clone(repo_root, base / "clone3", 3)
    assert not is_shallow(c3)
    assert manifest_commit(c3) == root_commit

    result = call(c3)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_readme_only_change_with_full_clone_is_hash_formula_differs(tmp_path):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    root_commit = build_root(repo_root)
    write(repo_root / "README.md", "Readme.\n")
    commit(repo_root)

    c3 = clone(repo_root, base / "clone3", 3)
    assert not is_shallow(c3)
    assert manifest_commit(c3) == root_commit

    result = call(c3)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"