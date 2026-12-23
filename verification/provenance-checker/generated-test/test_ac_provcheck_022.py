# hotdocs-criterion: sha256:c74010b0f79a5c91219cc0cb21e52420e0562b1b6fd051840d34eddef3a46d4b
import hashlib
import json
import subprocess
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "H"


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
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def commit(repo_root):
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "c")


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return " + repr({"names": []}) + "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def fake_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return " + repr({"names": []}) + "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)
    git(repo_root, "init", "-q")

    kind_python = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(kind_python, python_adapter_source())

    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    write(definition, "# Asset kind fake\n\nA fixed definition for the fake kind.\n")

    kind_fake = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    write(kind_fake, fake_adapter_source())

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [comp-bar]\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )

    write(repo_root / "gen" / "bar" / "bar.py", "x = 1\n")
    write(repo_root / "gen" / "bar" / ".provenance.json", "{}")

    pa = sha(kind_python)
    d = sha(definition)
    a = sha(kind_fake)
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
    assets = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "gate_versions": {"verifier": "v@1"},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
        "code_files": {},
    }
    text = json.dumps(manifest, indent=2, sort_keys=True)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)

    commit(repo_root)
    return repo_root


def call(repo_root):
    return provenance_checker.check_provenance(
        "comp-foo", "H2", {"verifier": "v@2"}, repo_root
    )


def test_committed_repo_is_hash_formula_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_dependency_manifest_change_is_still_hash_formula_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    (repo_root / "gen" / "bar" / ".provenance.json").write_text("{\"a\": 1}")
    commit(repo_root)
    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"


def test_dependency_code_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    (repo_root / "gen" / "bar" / "bar.py").write_text("x = 2\n")
    commit(repo_root)
    result = call(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"