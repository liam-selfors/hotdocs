# hotdocs-criterion: sha256:39e48194d96596a1470399e1ad2b474160aa59790facbb1247a56ac4edb3bbcb
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


COMPONENT_ID = "comp-foo"

H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
S = "sha256:" + "3" * 64
S2 = "sha256:" + "4" * 64
D = "sha256:" + "5" * 64
D2 = "sha256:" + "6" * 64

PK = "sha256:" + "a" * 64

_MISSING = object()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _sha(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _python_adapter_source():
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
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def _fake_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def make_repo(root, manifest_parts=_MISSING, use_default_parts=True):
    """Build the testing.md fixture under root.

    manifest_parts: the manifest's spec_bundle_parts. With use_default_parts
    True it is {"spec": S, "dependency_code": D}; otherwise the given value,
    _MISSING meaning the key is omitted.
    """
    root.mkdir(parents=True, exist_ok=True)

    python_adapter = root / "gen" / "kind-python" / "kind_python.py"
    _write(python_adapter, _python_adapter_source())

    fake_def = root / "specs" / "architecture" / "asset-kind-fake.md"
    _write(fake_def, "# Asset kind fake\n\nA fixed definition for tests.\n")

    fake_adapter = root / "gen" / "kind-fake" / "kind_fake.py"
    _write(fake_adapter, _fake_adapter_source())

    _write(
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
        "adapter_sha256": _sha(python_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": _sha(fake_def),
        "adapter_sha256": _sha(fake_adapter),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, fake_entry]

    manifest = {"spec_bundle_hash": H}
    if use_default_parts:
        manifest["spec_bundle_parts"] = {"spec": S, "dependency_code": D}
    elif manifest_parts is not _MISSING:
        manifest["spec_bundle_parts"] = manifest_parts
    manifest.update(
        {
            "gate_versions": {},
            "verification_report": {"criteria": []},
            "license_scan": {},
            "secret_scan": {},
            "assets": E,
            "drivers": [],
        }
    )
    text = json.dumps(manifest, indent=2)
    _write(root / "gen" / "foo" / ".provenance.json", text)
    _write(root / "verification" / "foo" / ".provenance.json", text)
    return root


def _check(repo_root, spec_bundle_hash, gate_versions, parts):
    return provenance_checker.check_provenance(
        COMPONENT_ID, spec_bundle_hash, gate_versions, repo_root, parts
    )


def test_dependency_code_only_difference_reports_dependency_code_differs(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    result = _check(repo_root, H2, {}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_spec_part_differs_reports_spec_bundle_hash_differs(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    result = _check(repo_root, H2, {}, {"spec": S2, "dependency_code": D2})
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_no_given_parts_reports_spec_bundle_hash_differs(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    result = _check(repo_root, H2, {}, None)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


@pytest.mark.parametrize("manifest_parts", [_MISSING, None], ids=["absent", "null"])
def test_manifest_without_parts_reports_spec_bundle_hash_differs(tmp_path, manifest_parts):
    repo_root = make_repo(
        tmp_path / "repo", manifest_parts=manifest_parts, use_default_parts=False
    )
    result = _check(repo_root, H2, {}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_verifier_gate_change_still_dependency_code_differs(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    result = _check(
        repo_root, H2, {"verifier": "v@1"}, {"spec": S, "dependency_code": D2}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_generator_gate_change_reports_spec_bundle_hash_differs(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    result = _check(
        repo_root, H2, {"generator": "g@2"}, {"spec": S, "dependency_code": D2}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_matching_hash_hits_whatever_the_parts(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    result = _check(repo_root, H, {}, {"spec": S, "dependency_code": D2})
    assert field(result, "hit") is True
    assert field(result, "reason") is None