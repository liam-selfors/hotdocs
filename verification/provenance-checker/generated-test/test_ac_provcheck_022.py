# hotdocs-criterion: sha256:4aac053e7e7263d0b164efa1e6fda6729b4decc4371220314d4a958e0cbc9179
"""AC-PROVCHECK-022 (R-PROVCHECK-012): a spec_bundle_hash miss is
`hash formula differs` when git shows no spec input changed since the
manifest was recorded; a dependency's `.provenance.json` is not a spec
input, but its code is."""

import hashlib
import json
import subprocess
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(repo_root, *args):
    cmd = [
        "git",
        "-c", "user.name=t",
        "-c", "user.email=t@example.com",
        "-c", "commit.gpgsign=false",
    ] + list(args)
    subprocess.run(cmd, cwd=str(repo_root), check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def commit_all(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")


KIND_PYTHON_SRC = (
    "KIND = " + repr("python") + "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("") + ", "
    + repr("test_author") + ": " + repr("") + "}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {"
    + repr("ok") + ": True, "
    + repr("reason") + ": " + repr("") + ", "
    + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4") + ", "
    + repr("packages") + ": " + repr(PK) + "}, "
    + repr("lockfile_sha256") + ": None, "
    + repr("interpreter") + ": " + repr("/fake/python")
    + "}\n"
)

KIND_FAKE_SRC = (
    "KIND = " + repr("fake") + "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("G.") + ", "
    + repr("test_author") + ": " + repr("T.") + "}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {"
    + repr("ok") + ": True, "
    + repr("reason") + ": " + repr("") + ", "
    + repr("versions") + ": {" + repr("fakec") + ": " + repr("2.0.0") + "}, "
    + repr("lockfile_sha256") + ": None"
    + "}\n"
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


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)
    git(repo_root, "init", "-q")

    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", KIND_FAKE_SRC)
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
          "# Asset kind fake\n\nA fixed definition.\n")
    write(repo_root / "specs" / "components" / "foo" / "component.md", COMPONENT_MD)
    write(repo_root / "gen" / "bar" / "bar.py", "x = 1\n")
    write(repo_root / "gen" / "bar" / ".provenance.json", "{}")

    pa = sha(repo_root / "gen" / "kind-python" / "kind_python.py")
    d = sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha(repo_root / "gen" / "kind-fake" / "kind_fake.py")
    p_entry = {
        "kind": "python", "path": ".", "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake", "path": "static/a.fake", "definition_sha256": d,
        "adapter_sha256": a, "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    expected_assets = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "gate_versions": {"verifier": "v@1"},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": expected_assets,
        "drivers": [],
        "code_files": {},
        "depends_on": ["comp-bar"],
    }
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)

    commit_all(repo_root)
    return repo_root


def call(repo_root):
    return provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, Path(repo_root)
    )


def test_unchanged_spec_inputs_is_hash_formula_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = call(repo_root)
    assert field(result, "reason") == "hash formula differs"


def test_dependency_provenance_change_is_still_hash_formula_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    write(repo_root / "gen" / "bar" / ".provenance.json", "{\"a\": 1}")
    commit_all(repo_root)
    result = call(repo_root)
    assert field(result, "reason") == "hash formula differs"


def test_dependency_code_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    write(repo_root / "gen" / "bar" / "bar.py", "x = 2\n")
    commit_all(repo_root)
    result = call(repo_root)
    assert field(result, "reason") == "spec_bundle_hash differs"