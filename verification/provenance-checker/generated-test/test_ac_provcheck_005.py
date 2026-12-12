# hotdocs-criterion: sha256:5b4663f2b365bf25b3513b92ec5a7733a39718f3b8145d294a13f61ed62914e8
import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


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
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {" + repr("names") + ": []}\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def _build_repo(repo_root, spec_bundle_hash):
    # Fake python adapter (test spec: "The fake python adapter").
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    adapter_path = adapter_dir / "kind_python.py"
    adapter_path.write_bytes(_python_adapter_source().encode("utf-8"))

    # comp-foo, not sealed, declaring no assets and no drivers.
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
        encoding="utf-8",
    )

    pa = "sha256:" + hashlib.sha256(adapter_path.read_bytes()).hexdigest()
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "gate_versions": {},
        "verification_report": {
            "criteria": [
                {
                    "id": "AC-FOO-001",
                    "covers": "R-FOO-001",
                    "kind": "llm-judge",
                    "result": "pass",
                    "rationale": "looks right",
                }
            ]
        },
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
    }
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_ac_provcheck_005_llm_judge_hit_when_trusted(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    h = "sha256:" + "ab" * 32
    _build_repo(repo_root, h)

    # monkeypatch removes the variable again after the test.
    monkeypatch.setenv("VAR_TRUST_JUDGE_PROVENANCE", "true")

    result = provenance_checker.check_provenance("comp-foo", h, {}, repo_root)

    assert field(result, "hit") is True