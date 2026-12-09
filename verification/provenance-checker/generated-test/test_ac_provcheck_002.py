# hotdocs-criterion: sha256:4637813c8040fb341714bd9648df01c404c078accfacf0e44baf40a3f9f01412
"""AC-PROVCHECK-002: a manifest whose spec_bundle_hash differs from the
supplied one is a definitive miss, with verification_report, license_scan
and secret_scan all null (R-PROVCHECK-003)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
OTHER = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _build_repo(repo_root):
    repo_root = Path(repo_root)

    # Fake python adapter (D344), deterministic provision.
    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    kind_file = kind_dir / "kind_python.py"
    kind_file.write_text(source)
    pa = _sha(kind_file)

    # Component frontmatter: no assets line, not sealed.
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    manifest = {
        "spec_bundle_hash": H,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
    }
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest))
    return repo_root


def test_differing_spec_bundle_hash_is_definitive_miss(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")

    result = provenance_checker.check_provenance(
        "comp-foo", OTHER, {}, repo_root
    )

    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_differing_spec_bundle_hash_is_definitive_miss_via_cli(tmp_path, capsys):
    repo_root = _build_repo(tmp_path / "repo")

    code = provenance_checker.main([
        "check",
        "comp-foo",
        "--spec-bundle-hash=" + OTHER,
        "--gate-versions={}",
        "--repo-root=" + str(repo_root),
        "--format=json",
    ])

    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert doc["hit"] is False
    assert doc["verification_report"] is None
    assert doc["license_scan"] is None
    assert doc["secret_scan"] is None