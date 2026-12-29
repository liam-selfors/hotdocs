# hotdocs-criterion: sha256:2140abed51e479d3616683eee4f4a455a381b3aa7487ef8a1ff87f9edbea68a8
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "c" * 64
H2 = "sha256:" + "d" * 64

GIT = [
    "git",
    "-c", "user.name=t",
    "-c", "user.email=t@example.com",
    "-c", "commit.gpgsign=false",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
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


def V():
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


def L():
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


def S():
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


def python_adapter_source():
    return (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
        + repr(PK)
        + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
    )


def fake_adapter_source():
    return (
        "KIND = 'fake'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
    )


def build_manifest(assets):
    return {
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
        "verification_report": V(),
        "license_scan": L(),
        "secret_scan": S(),
        "assets": assets,
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }


def write_manifest_copies(repo_root, text):
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter_source())
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_adapter_source())
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fake kind for tests.\n",
    )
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
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\n",
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(repo_root / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
        "adapter_sha256": sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, fake_entry]

    manifest = build_manifest(E)
    write_manifest_copies(repo_root, json.dumps(manifest, indent=2) + "\n")

    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "fixture")
    return repo_root, manifest


def test_committed_repo_unchanged_spec_is_hash_formula_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_uncommitted_spec_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    write(repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md", "y")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_generator_difference_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"generator": "g@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_modified_manifest_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, manifest = build_repo(tmp_path / "repo")
    # Same content, different bytes: modified in the working tree, uncommitted.
    write_manifest_copies(repo_root, json.dumps(manifest, indent=4) + "\n")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_not_a_git_repository_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    shutil.rmtree(repo_root / ".git")
    assert not (repo_root / ".git").exists()
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo_root
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"