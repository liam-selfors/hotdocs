# hotdocs-criterion: sha256:3b265617ca4fe42ad6f519adac49a33203e231b0b52870c5a4c7af45fd51b7f7
import hashlib
import json
import os
import subprocess
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(cwd, *args):
    proc = subprocess.run(
        [
            "git",
            "-c", "user.name=t",
            "-c", "user.email=t@example.com",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
        env=_env(),
    )
    return proc.stdout


def commit(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")
    return git(repo_root, "rev-parse", "HEAD").strip()


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root, second):
    repo_root.mkdir(parents=True)
    git(repo_root, "init", "-q")

    kind_python_src = (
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
    write(repo_root / "gen" / "kind-python" / "kind_python.py", kind_python_src)

    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nFixed definition text.\n",
    )

    kind_fake_src = (
        "KIND = 'fake'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
    )
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_fake_src)

    component_md = (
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
    write(repo_root / "specs" / "components" / "foo" / "component.md", component_md)

    write(repo_root / "gen" / "bar" / "bar.py", "x = 1\n")
    write(repo_root / "gen" / "bar" / ".provenance.json", "{}")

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
    e_value = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "gate_versions": {"verifier": "v@1"},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": e_value,
        "drivers": [],
        "code_files": {},
    }
    manifest_text = json.dumps(manifest, indent=2) + "\n"
    write(repo_root / "gen" / "foo" / ".provenance.json", manifest_text)
    write(repo_root / "verification" / "foo" / ".provenance.json", manifest_text)

    r = commit(repo_root)

    if second == "reword":
        comp = repo_root / "specs" / "components" / "foo" / "component.md"
        text = comp.read_text()
        if not text.endswith("\n"):
            text += "\n"
        comp.write_text(text + "Reworded.\n")
    elif second == "readme":
        write(repo_root / "README.md", "# Readme\n")
    else:
        raise AssertionError(second)
    second_sha = commit(repo_root)
    return r, second_sha


def make_clone(repo_root, clone, depth):
    git(
        repo_root,
        "clone", "-q", "--depth", str(depth),
        "file://" + str(repo_root.resolve()),
        str(clone),
    )


def shallow_file(clone):
    rel = git(clone, "rev-parse", "--git-path", "shallow").strip()
    p = Path(rel)
    if not p.is_absolute():
        p = clone / p
    return p


def manifest_last_commit(clone):
    return git(
        clone, "log", "-1", "--format=%H", "--", "gen/foo/.provenance.json"
    ).strip()


def call(clone):
    return provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, clone
    )


def test_depth_1_clone_boundary_commit_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root = tmp_path / "repo"
    r, second_sha = build_repo(repo_root, "reword")
    clone = tmp_path / "clone1"
    make_clone(repo_root, clone, 1)

    sf = shallow_file(clone)
    assert sf.is_file()
    assert second_sha in sf.read_text().split()
    assert manifest_last_commit(clone) == second_sha

    result = call(clone)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_depth_3_clone_with_spec_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root = tmp_path / "repo"
    r, second_sha = build_repo(repo_root, "reword")
    clone = tmp_path / "clone3"
    make_clone(repo_root, clone, 3)

    assert not shallow_file(clone).exists()
    assert manifest_last_commit(clone) == r

    result = call(clone)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_depth_3_clone_with_only_readme_is_hash_formula_differs(tmp_path):
    repo_root = tmp_path / "repo"
    r, second_sha = build_repo(repo_root, "readme")
    clone = tmp_path / "clone3"
    make_clone(repo_root, clone, 3)

    assert not shallow_file(clone).exists()
    assert manifest_last_commit(clone) == r

    result = call(clone)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"