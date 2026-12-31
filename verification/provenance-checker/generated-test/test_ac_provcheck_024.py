# hotdocs-criterion: sha256:320c057782eca0258e8deaeecc9ce665201a913b62cb2fcc0f416035df49627f
import hashlib
import json
import subprocess
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64
GATES = {"verifier": "v@1"}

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


def git(cwd, *args):
    proc = subprocess.run(
        GIT + list(args), cwd=str(cwd), capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def commit(cwd):
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "-m", "c")


def head(cwd):
    return git(cwd, "rev-parse", "HEAD").strip()


def component_md(dep, body="Foo does foo things."):
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + dep + "]\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        + body + "\n"
    )


def write_component(repo_root, dep, body="Foo does foo things."):
    p = repo_root / "specs" / "components" / "foo" / "component.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(component_md(dep, body))


def plant_adapters(repo_root):
    py = repo_root / "gen" / "kind-python" / "kind_python.py"
    py.parent.mkdir(parents=True, exist_ok=True)
    py_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    py.write_text(
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(py_result) + "\n"
    )

    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_text("# Fake asset kind\n\nA fixed definition.\n")

    fake = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake_result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    fake.write_text(
        "KIND = 'fake'\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(fake_result) + "\n"
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(py),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    F = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(definition),
        "adapter_sha256": sha(fake),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return [P, F]


def manifest(assets, generated_at="2026-01-01T00:00:00Z"):
    V = {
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
    L = {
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
    S = {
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
        "gate_versions": dict(GATES),
        "provenance_hit": False,
        "generated_at": generated_at,
        "verification_run_id": "foo-attempt-1",
        "verification_report": V,
        "license_scan": L,
        "secret_scan": S,
        "assets": assets,
        "drivers": [],
        "code_files": {},
        "indirect_code": None,
        "testing_hash": None,
    }


def write_manifests(repo_root, assets, generated_at="2026-01-01T00:00:00Z"):
    text = json.dumps(manifest(assets, generated_at), indent=2) + "\n"
    for p in (
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def build_fixture(repo_root, dep="comp-bar", with_component=True):
    repo_root.mkdir(parents=True, exist_ok=True)
    E = plant_adapters(repo_root)
    if with_component:
        write_component(repo_root, dep)
    write_manifests(repo_root, E)
    return E


def call(repo_root):
    return provenance_checker.check_provenance("comp-foo", H2, dict(GATES), repo_root)


def test_working_tree_depends_on_change_is_depends_on_changed(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-q")
    build_fixture(repo_root)
    commit(repo_root)

    write_component(repo_root, "comp-baz")

    result = call(repo_root)
    assert field(result, "reason") == "depends_on changed"
    assert field(result, "notes") == []


def test_modified_manifests_cannot_be_compared(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-q")
    E = build_fixture(repo_root)
    commit(repo_root)

    write_manifests(repo_root, E, generated_at="2026-01-02T00:00:00Z")
    write_component(repo_root, "comp-bar", body="Foo does foo things, reworded.")

    result = call(repo_root)
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: manifest not committed"
    ]


def test_spec_absent_at_manifest_commit(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-q")
    build_fixture(repo_root, with_component=False)
    commit(repo_root)
    c = head(repo_root)

    write_component(repo_root, "comp-bar")
    commit(repo_root)

    result = call(repo_root)
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: spec not available at " + c[:8]
    ]


def make_shallow_clone(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-q")
    build_fixture(repo_root)
    commit(repo_root)
    write_component(repo_root, "comp-baz")
    commit(repo_root)

    clone = tmp_path.resolve() / "clone"
    git(tmp_path.resolve(), "clone", "-q", "--depth", "1",
        "file://" + str(repo_root), str(clone))
    return clone


def test_shallow_boundary_with_same_set_cannot_be_compared(tmp_path):
    clone = make_shallow_clone(tmp_path)
    c = head(clone)

    result = call(clone)
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: history before " + c[:8]
        + " not available (shallow clone)"
    ]


def test_shallow_boundary_with_differing_set_is_depends_on_changed(tmp_path):
    clone = make_shallow_clone(tmp_path)
    write_component(clone, "comp-qux")

    result = call(clone)
    assert field(result, "reason") == "depends_on changed"
    assert field(result, "notes") == []


def test_not_a_git_repository(tmp_path, monkeypatch):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    build_fixture(repo_root)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(base))

    result = call(repo_root)
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: not a git repository"
    ]