# hotdocs-criterion: sha256:e6bc59e00529281521e5b13210c1f8b9800f35f918424ccb70fa9b162455bc5e
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import provenance_checker


TEST_REL = "verification/foo/generated-test/test_ac_foo_001.py"
CODE_REL = "gen/foo/foo.py"
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _writer():
    gen = next(
        p for p in Path(provenance_checker.__file__).resolve().parents
        if p.name == "gen"
    )
    path = gen / "provenance-writer" / "provenance_writer.py"
    return load_module(path, "provenance_writer")


def _sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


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
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def _component_md():
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo\n"
    )


def _write_both(repo_root, manifest):
    data = json.dumps(manifest, indent=2, sort_keys=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(data)
    (repo_root / "verification" / "foo" / ".provenance.json").write_text(data)


def _build(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(_python_adapter_source())

    comp = repo_root / "specs" / "components" / "foo" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(_component_md())

    code = repo_root / CODE_REL
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("x = 1\n")

    test = repo_root / TEST_REL
    test.parent.mkdir(parents=True, exist_ok=True)
    test.write_text("def test(): assert f()\n")

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(adapter.read_bytes()),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    writer = _writer()
    code_files = dict(writer.code_files("comp-foo", repo_root))

    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": None,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
        "code_files": code_files,
    }
    _write_both(repo_root, manifest)
    return manifest


def _check(repo_root, spec_hash="H"):
    return provenance_checker.check_provenance("comp-foo", spec_hash, {}, repo_root)


def test_ac_provcheck_021_unchanged_hits(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    result = _check(repo_root)
    assert field(result, "hit") is True
    assert list(field(result, "code_changes")) == []


def test_ac_provcheck_021_tests_differ(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    (repo_root / TEST_REL).write_text("def test(): assert True\n")
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "tests differ"
    assert list(field(result, "code_changes")) == [TEST_REL]


def test_ac_provcheck_021_code_differs(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    (repo_root / TEST_REL).write_text("def test(): assert True\n")
    (repo_root / CODE_REL).write_text("x = 1\ny = 2\n")
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "code differs"
    assert list(field(result, "code_changes")) == [CODE_REL, TEST_REL]


def test_ac_provcheck_021_records_differ(tmp_path):
    repo_root = tmp_path / "repo"
    manifest = _build(repo_root)
    other = dict(manifest)
    other["spec_bundle_hash"] = "sha256:" + "b" * 64
    other["code_files"] = {
        "gen/bar/bar.py": "sha256:" + "0" * 64,
        "verification/bar/generated-test/test_ac_bar_001.py": "sha256:" + "1" * 64,
    }
    (repo_root / "verification" / "foo" / ".provenance.json").write_text(
        json.dumps(other, indent=2, sort_keys=True)
    )
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "records differ"
    assert list(field(result, "code_changes")) == []


def test_ac_provcheck_021_hash_formula_differs(tmp_path):
    repo_root = tmp_path / "repo"
    manifest = _build(repo_root)
    old = dict(manifest)
    del old["code_files"]
    _write_both(repo_root, old)
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"
    assert list(field(result, "code_changes")) == []


def test_ac_provcheck_021_spec_hash_differs_lists_code_changes(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    (repo_root / TEST_REL).write_text("def test(): assert True\n")
    result = _check(repo_root, spec_hash="OTHER")
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert list(field(result, "code_changes")) == [TEST_REL]