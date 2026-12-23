# hotdocs-criterion: sha256:f517f119fb3ed78b847345f4bfec7c0051ca73b2265836520e5af14ffc0bbe01
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root), check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


PK = "sha256:" + "a" * 64


def build_manifest(assets, text_form="compact"):
    manifest = {
        "spec_bundle_hash": "H",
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
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }
    if text_form == "compact":
        return json.dumps(manifest)
    return json.dumps(manifest, indent=2, sort_keys=True) + "\n"


def write_manifest(repo_root, text):
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    py_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("") + ", "
        + repr("test_author") + ": " + repr("") + "}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4") + ", "
        + repr("packages") + ": " + repr(PK) + "}, "
        + repr("lockfile_sha256") + ": None, "
        + repr("interpreter") + ": " + repr("/fake/python") + "}\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", py_src)

    fake_src = (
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
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_src)
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
          "# Asset kind fake\n\nFixed definition text.\n")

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
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nx\n",
    )

    P = {"kind": "python", "path": ".", "definition_sha256": None,
         "adapter_sha256": sha(repo_root / "gen" / "kind-python" / "kind_python.py"),
         "versions": {"python": "3.12.4", "packages": PK}, "lockfile_sha256": None}
    F = {"kind": "fake", "path": "static/a.fake",
         "definition_sha256": sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
         "adapter_sha256": sha(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
         "versions": {"fakec": "2.0.0"}, "lockfile_sha256": None}
    E = [P, F]
    write_manifest(repo_root, build_manifest(E))

    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "fixture")
    return repo_root, E


def reason_of(result):
    return field(result, "reason")


def test_committed_repo_unchanged_spec_is_hash_formula_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {"verifier": "v@2"}, repo_root)
    assert field(result, "hit") is False
    assert reason_of(result) == "hash formula differs"


def test_uncommitted_spec_change_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root, _ = build_repo(tmp_path / "repo")
    write(repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md", "y")
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {"verifier": "v@2"}, repo_root)
    assert field(result, "hit") is False
    assert reason_of(result) == "spec_bundle_hash differs"


def test_generator_gate_modified_manifest_and_no_git_keep_spec_bundle_hash_differs(tmp_path):
    repo_root, E = build_repo(tmp_path / "repo")

    modified = tmp_path / "modified"
    shutil.copytree(str(repo_root), str(modified))
    write_manifest(modified, build_manifest(E, text_form="pretty"))

    nogit = tmp_path / "nogit"
    shutil.copytree(str(repo_root), str(nogit))
    shutil.rmtree(str(nogit / ".git"))

    first = provenance_checker.check_provenance(
        "comp-foo", "H2", {"generator": "g@2"}, repo_root)
    second = provenance_checker.check_provenance(
        "comp-foo", "H2", {"verifier": "v@2"}, modified)
    third = provenance_checker.check_provenance(
        "comp-foo", "H2", {"verifier": "v@2"}, nogit)

    assert reason_of(first) == "spec_bundle_hash differs"
    assert reason_of(second) == "spec_bundle_hash differs"
    assert reason_of(third) == "spec_bundle_hash differs"