# hotdocs-criterion: sha256:56f24034b8bba999bedaa9bc43071aa3aff7d3df41f37f1106ce599b7f7ae403
import hashlib
import json
import subprocess
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64
GATES = {"verifier": "v@1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(repo_root, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root), check=True, capture_output=True, text=True,
    )


def commit(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")
    return git(repo_root, "rev-parse", "HEAD").stdout.strip()


KIND_PYTHON_SRC = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return dict(generator='', test_author='')\n"
    "\n"
    "def provision(repo_root):\n"
    "    return dict(ok=True, reason='', versions=dict(python='3.12.4', packages="
    + repr(PK) + "), lockfile_sha256=None, interpreter='/fake/python')\n"
)

KIND_FAKE_SRC = (
    "KIND = 'fake'\n"
    "\n"
    "def guidance():\n"
    "    return dict(generator='G.', test_author='T.')\n"
    "\n"
    "def provision(repo_root):\n"
    "    return dict(ok=True, reason='', versions=dict(fakec='2.0.0'), lockfile_sha256=None)\n"
)

BODY = "# Foo\n\nFoo does a thing.\n"
REWORDED_BODY = "# Foo\n\nFoo does one particular thing, reworded.\n"


def component_md(depends_on, body=BODY):
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + depends_on + "]\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        + body
    )


def plant_base(repo_root):
    (repo_root / "gen" / "kind-python").mkdir(parents=True)
    kp = repo_root / "gen" / "kind-python" / "kind_python.py"
    kp.write_text(KIND_PYTHON_SRC)
    (repo_root / "gen" / "kind-fake").mkdir(parents=True)
    kf = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    kf.write_text(KIND_FAKE_SRC)
    (repo_root / "specs" / "architecture").mkdir(parents=True)
    df = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    df.write_text("# Asset kind fake\n\nA fixed definition text.\n")
    P = {"kind": "python", "path": ".", "definition_sha256": None,
         "adapter_sha256": sha(kp),
         "versions": {"python": "3.12.4", "packages": PK},
         "lockfile_sha256": None}
    F = {"kind": "fake", "path": "static/a.fake", "definition_sha256": sha(df),
         "adapter_sha256": sha(kf), "versions": {"fakec": "2.0.0"},
         "lockfile_sha256": None}
    return [P, F]


def plant_component(repo_root, depends_on="comp-bar", body=BODY):
    d = repo_root / "specs" / "components" / "foo"
    d.mkdir(parents=True, exist_ok=True)
    (d / "component.md").write_text(component_md(depends_on, body))


def write_manifests(repo_root, E, generated_at="2026-01-01T00:00:00Z"):
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": 1, "tool_calls": 0,
                       "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": dict(GATES),
        "provenance_hit": False,
        "generated_at": generated_at,
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": E,
        "drivers": [],
        "code_files": {},
    }
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    for top in ("gen", "verification"):
        d = repo_root / top / "foo"
        d.mkdir(parents=True, exist_ok=True)
        (d / ".provenance.json").write_text(text)


def call(repo_root):
    return provenance_checker.check_provenance("comp-foo", H2, dict(GATES), repo_root)


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-q")
    return repo_root


def test_changed_depends_on_in_working_tree_is_depends_on_changed(tmp_path):
    repo_root = make_repo(tmp_path)
    E = plant_base(repo_root)
    plant_component(repo_root, "comp-bar")
    write_manifests(repo_root, E)
    commit(repo_root)

    plant_component(repo_root, "comp-baz")

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "depends_on changed"
    assert field(result, "notes") == []


def test_modified_manifests_note_manifest_not_committed(tmp_path):
    repo_root = make_repo(tmp_path)
    E = plant_base(repo_root)
    plant_component(repo_root, "comp-bar")
    write_manifests(repo_root, E)
    commit(repo_root)

    write_manifests(repo_root, E, generated_at="2026-02-02T00:00:00Z")
    plant_component(repo_root, "comp-bar", body=REWORDED_BODY)

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: manifest not committed"
    ]


def test_spec_missing_at_manifest_commit_notes_spec_not_available(tmp_path):
    repo_root = make_repo(tmp_path)
    E = plant_base(repo_root)
    write_manifests(repo_root, E)
    c = commit(repo_root)

    plant_component(repo_root, "comp-bar")
    later = commit(repo_root)
    assert later != c

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: spec not available at " + c[:8]
    ]


def test_not_a_git_repository_notes_it(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    E = plant_base(repo_root)
    plant_component(repo_root, "comp-bar")
    write_manifests(repo_root, E)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(repo_root.parent))

    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "notes") == [
        "couldn't compare depends_on: not a git repository"
    ]