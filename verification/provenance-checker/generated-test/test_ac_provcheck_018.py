# hotdocs-criterion: sha256:4e9bb1b75e9e4115df4b74775734eff6de231567d3bd8d189322883bafc48474
import hashlib
import json
import shutil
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


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)
    git(repo_root, "init", "-q")

    python_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_src)

    fake_src = (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }) + "\n"
    )
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_src)
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fixed definition for tests.\n",
    )

    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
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
    write(comp / "requirements" / "R-FOO-001.md", "x")
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\n",
    )

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(repo_root / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
        "adapter_sha256": sha(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    assets = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "gate_versions": {"verifier": "v@1"},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
    }
    write(
        repo_root / "gen" / "foo" / ".provenance.json",
        json.dumps(manifest, indent=2) + "\n",
    )

    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "fixture")
    return repo_root


def test_hash_formula_differs_only_when_git_shows_no_spec_change(tmp_path):
    # Scenario 1: committed repo, only an allowed gate difference.
    repo1 = build_repo(tmp_path / "repo1")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo1
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"

    # Scenario 2: a spec input changed in the working tree, uncommitted.
    repo2 = build_repo(tmp_path / "repo2")
    (repo2 / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md").write_text("y")
    result = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, repo2
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"

    # Scenario 3: generator gate differs; manifest modified; no .git.
    repo3 = build_repo(tmp_path / "repo3")
    copy_modified = tmp_path / "repo3_modified"
    copy_nogit = tmp_path / "repo3_nogit"
    shutil.copytree(str(repo3), str(copy_modified))
    shutil.copytree(str(repo3), str(copy_nogit))

    manifest_path = copy_modified / "gen" / "foo" / ".provenance.json"
    data = json.loads(manifest_path.read_text())
    manifest_path.write_text(json.dumps(data, indent=4, sort_keys=True) + "\n")
    assert manifest_path.read_bytes() != (repo3 / "gen" / "foo" / ".provenance.json").read_bytes()

    shutil.rmtree(str(copy_nogit / ".git"))
    assert not (copy_nogit / ".git").exists()

    r_generator = provenance_checker.check_provenance(
        "comp-foo", H2, {"generator": "g@2"}, repo3
    )
    r_modified = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, copy_modified
    )
    r_nogit = provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@2"}, copy_nogit
    )

    for r in (r_generator, r_modified, r_nogit):
        assert field(r, "hit") is False
        assert field(r, "reason") == "spec_bundle_hash differs"