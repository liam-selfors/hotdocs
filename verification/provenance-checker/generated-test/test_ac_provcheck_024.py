# hotdocs-criterion: sha256:baa754bce0022709e3d46654b1d0afdf03e0d6645c156807214cc1be8bf91f21
import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
GATES = {"verifier": "v@1"}
PK = "sha256:" + "a" * 64

GIT_CFG = [
    "git",
    "-c", "user.name=t",
    "-c", "user.email=t@example.com",
    "-c", "commit.gpgsign=false",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch):
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_CEILING_DIRECTORIES",
        "GIT_NAMESPACE",
    ):
        monkeypatch.delenv(name, raising=False)


def git(cwd, *args):
    return subprocess.run(
        GIT_CFG + list(args),
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )


def commit(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")


def head(repo_root):
    return git(repo_root, "rev-parse", "HEAD").stdout.strip()


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


PY_PROVISION = {
    "ok": True,
    "reason": "",
    "versions": {"python": "3.12.4", "packages": PK},
    "lockfile_sha256": None,
    "interpreter": "/fake/python",
}

FAKE_PROVISION = {
    "ok": True,
    "reason": "",
    "versions": {"fakec": "2.0.0"},
    "lockfile_sha256": None,
}

PY_SRC = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return " + repr({"generator": "", "test_author": ""}) + "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return " + repr(PY_PROVISION) + "\n"
)

FAKE_SRC = (
    "KIND = 'fake'\n"
    "\n"
    "def guidance():\n"
    "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return " + repr(FAKE_PROVISION) + "\n"
)


def component_md(depends, body="Foo does one thing."):
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + depends + "]\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        + body + "\n"
    )


def component_path(repo_root):
    return Path(repo_root) / "specs" / "components" / "foo" / "component.md"


def manifest_text(repo_root, generated_at="2026-01-01T00:00:00Z"):
    repo_root = Path(repo_root)
    pa = sha_file(repo_root / "gen" / "kind-python" / "kind_python.py")
    d = sha_file(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha_file(repo_root / "gen" / "kind-fake" / "kind_fake.py")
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
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "gate_versions": dict(GATES),
        "generated_at": generated_at,
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry, fake_entry],
        "drivers": [],
        "code_files": {},
    }
    return json.dumps(manifest, indent=2, sort_keys=True) + "\n"


def write_manifests(repo_root, generated_at="2026-01-01T00:00:00Z"):
    text = manifest_text(repo_root, generated_at)
    write(Path(repo_root) / "gen" / "foo" / ".provenance.json", text)
    write(Path(repo_root) / "verification" / "foo" / ".provenance.json", text)


def build_fixture(repo_root, with_component=True):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PY_SRC)
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_SRC)
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fixed definition text.\n",
    )
    if with_component:
        write(component_path(repo_root), component_md("comp-bar"))
    write_manifests(repo_root)


def init_repo(repo_root):
    Path(repo_root).mkdir(parents=True, exist_ok=True)
    git(repo_root, "init", "-q")


def call(repo_root):
    return provenance_checker.check_provenance("comp-foo", H2, dict(GATES), Path(repo_root))


def assert_result(result, reason, notes):
    assert field(result, "hit") is False
    assert field(result, "reason") == reason
    assert list(field(result, "notes")) == notes


def make_shallow_clone(tmp_path):
    repo_root = tmp_path / "repo"
    init_repo(repo_root)
    build_fixture(repo_root)
    commit(repo_root)
    write(component_path(repo_root), component_md("comp-baz"))
    commit(repo_root)
    clone = tmp_path / "clone"
    subprocess.run(
        GIT_CFG + ["clone", "-q", "--depth", "1", "file://" + str(repo_root), str(clone)],
        cwd=str(tmp_path),
        check=True,
        capture_output=True,
        text=True,
    )
    return clone


def test_depends_on_changed_in_working_tree(tmp_path):
    repo_root = tmp_path / "repo"
    init_repo(repo_root)
    build_fixture(repo_root)
    commit(repo_root)
    write(component_path(repo_root), component_md("comp-baz"))

    result = call(repo_root)

    assert_result(result, "depends_on changed", [])


def test_manifest_not_committed(tmp_path):
    repo_root = tmp_path / "repo"
    init_repo(repo_root)
    build_fixture(repo_root)
    commit(repo_root)
    write_manifests(repo_root, generated_at="2026-02-02T00:00:00Z")
    write(
        component_path(repo_root),
        component_md("comp-bar", body="Foo does one thing, now reworded."),
    )

    result = call(repo_root)

    assert_result(
        result,
        "spec_bundle_hash differs",
        ["couldn't compare depends_on: manifest not committed"],
    )


def test_spec_not_available_at_manifest_commit(tmp_path):
    repo_root = tmp_path / "repo"
    init_repo(repo_root)
    build_fixture(repo_root, with_component=False)
    commit(repo_root)
    c = head(repo_root)
    write(component_path(repo_root), component_md("comp-bar"))
    commit(repo_root)

    result = call(repo_root)

    assert_result(
        result,
        "spec_bundle_hash differs",
        ["couldn't compare depends_on: spec not available at " + c[:8]],
    )


def test_shallow_clone_boundary_same_set_cannot_compare(tmp_path):
    clone = make_shallow_clone(tmp_path)
    c = head(clone)

    result = call(clone)

    assert_result(
        result,
        "spec_bundle_hash differs",
        [
            "couldn't compare depends_on: history before "
            + c[:8]
            + " not available (shallow clone)"
        ],
    )


def test_shallow_clone_boundary_differing_set_counts(tmp_path):
    clone = make_shallow_clone(tmp_path)
    write(component_path(clone), component_md("comp-qux"))

    result = call(clone)

    assert_result(result, "depends_on changed", [])


def test_not_a_git_repository(tmp_path, monkeypatch):
    repo_root = tmp_path / "plain"
    build_fixture(repo_root)
    monkeypatch.setenv(
        "GIT_CEILING_DIRECTORIES",
        str(repo_root.parent) + os.pathsep + str(repo_root.parent.resolve()),
    )

    result = call(repo_root)

    assert_result(
        result,
        "spec_bundle_hash differs",
        ["couldn't compare depends_on: not a git repository"],
    )