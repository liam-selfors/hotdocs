# hotdocs-criterion: sha256:dd1911e9b99e723026d571ffbca395861152ce2340e9a994245625100698ee81
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64

H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
S = "sha256:" + "3" * 64
S2 = "sha256:" + "4" * 64
D = "sha256:" + "5" * 64
D2 = "sha256:" + "6" * 64

MANIFEST_PARTS = {"spec": S, "dependency_code": D}


def sha256_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(root, manifest_parts=MANIFEST_PARTS):
    """Plant the testing.md fixture: fake python and fake kinds, comp-foo
    declaring one fake asset, and a manifest whose assets are E."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)

    python_src = (
        "KIND = 'python'\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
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
    python_path = root / "gen" / "kind-python" / "kind_python.py"
    write(python_path, python_src)

    fake_src = (
        "KIND = 'fake'\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }) + "\n"
    )
    fake_path = root / "gen" / "kind-fake" / "kind_fake.py"
    write(fake_path, fake_src)

    definition_path = root / "specs" / "architecture" / "asset-kind-fake.md"
    write(definition_path, "# Asset kind fake\n\nA fixed fake asset kind definition.\n")

    write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_file(python_path),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha256_file(definition_path),
        "adapter_sha256": sha256_file(fake_path),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": manifest_parts,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": E,
        "drivers": [],
        "code_files": {},
    }
    text = json.dumps(manifest, indent=2, sort_keys=False)
    write(root / "gen" / "foo" / ".provenance.json", text)
    write(root / "verification" / "foo" / ".provenance.json", text)
    return root


def check(root, spec_bundle_hash, gate_versions, parts):
    return provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, gate_versions, Path(root), parts
    )


def test_dependency_code_differs_when_only_dependency_code_changed(tmp_path):
    root = build_repo(tmp_path / "repo")
    result = check(root, H2, {}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


@pytest.mark.parametrize(
    "manifest_parts, given_parts",
    [
        (MANIFEST_PARTS, {"spec": S2, "dependency_code": D2}),
        (MANIFEST_PARTS, None),
        (None, {"spec": S, "dependency_code": D2}),
    ],
    ids=["spec-differs", "no-parts-given", "manifest-has-no-parts"],
)
def test_other_cases_keep_spec_bundle_hash_differs(tmp_path, manifest_parts, given_parts):
    root = build_repo(tmp_path / "repo", manifest_parts=manifest_parts)
    result = check(root, H2, {}, given_parts)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_verifier_change_still_dependency_code_differs(tmp_path):
    root = build_repo(tmp_path / "repo")
    result = check(root, H2, {"verifier": "v@1"}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_generator_change_is_spec_bundle_hash_differs(tmp_path):
    root = build_repo(tmp_path / "repo")
    result = check(root, H2, {"generator": "g@2"}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_matching_hash_hits_regardless_of_parts(tmp_path):
    root = build_repo(tmp_path / "repo")
    result = check(root, H, {}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is True