# hotdocs-criterion: sha256:5cb5a98808172a37ab32199159247c068cc754f1fc2991deaebd686907e3b8e4
import hashlib
import json
import subprocess
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "H"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path.read_bytes()


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def commit(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")


PYTHON_ADAPTER = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
    + repr(PK)
    + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
    "\n"
    "def layout_errors(asset_file):\n"
    "    return []\n"
    "\n"
    "def surface(asset_file):\n"
    "    return {'names': []}\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        return None\n"
    "    return run\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return []\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    return None\n"
)

FAKE_ADAPTER = (
    "KIND = 'fake'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'G.', 'test_author': 'T.'}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "def layout_errors(asset_file):\n"
    "    return []\n"
    "\n"
    "def surface(asset_file):\n"
    "    return {'names': []}\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        return None\n"
    "    return run\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return []\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    return None\n"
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


def build_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    git(repo_root, "init", "-q")

    python_bytes = write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    definition_bytes = write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fixed definition.\n",
    )
    fake_bytes = write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_ADAPTER)
    write(repo_root / "specs" / "components" / "foo" / "component.md", COMPONENT_MD)
    write(repo_root / "gen" / "bar" / "bar.py", "x = 1\n")
    write(repo_root / "gen" / "bar" / ".provenance.json", "{}")

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_of(python_bytes),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha256_of(definition_bytes),
        "adapter_sha256": sha256_of(fake_bytes),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    expected_assets = [p_entry, fake_entry]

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
        "assets": expected_assets,
        "drivers": [],
        "code_files": {},
        "depends_on": ["comp-bar"],
        "indirect_code": None,
        "testing_hash": None,
    }
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)

    commit(repo_root)


def call(repo_root):
    return provenance_checker.check_provenance(
        "comp-foo", "H2", {"verifier": "v@2"}, repo_root
    )


def test_ac_provcheck_022_hash_formula_differs(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"

    write(repo_root / "gen" / "bar" / ".provenance.json", "{\"a\": 1}")
    commit(repo_root)

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_ac_provcheck_022_dependency_code_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root)

    write(repo_root / "gen" / "bar" / "bar.py", "x = 2\n")
    commit(repo_root)

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"