# hotdocs-criterion: sha256:2f3bfaaac08ec59d2930b5a91f45d6a42e797dddedd09ba429e398c2d40177b2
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


def _load_writer():
    gen = next(
        p for p in Path(provenance_checker.__file__).resolve().parents
        if p.name == "gen"
    )
    base = gen / "provenance-writer"
    path = base / "provenance_writer.py"
    if not path.is_file():
        path = base / "provenance_writer" / "__init__.py"
    return load_module(path, "provenance_writer")


def _sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    guidance_result = {"generator": "", "test_author": ""}
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance_result) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def _build_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(adapter, _python_adapter_source())
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(repo_root / CODE_REL, "x = 1\n")
    _write(repo_root / TEST_REL, "def test(): assert f()\n")
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(adapter.read_bytes()),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    return p_entry


def _manifest(p_entry, code_files, include_code_files=True):
    m = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": None,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
    }
    if include_code_files:
        m["code_files"] = code_files
    return m


def _write_both(repo_root, manifest):
    data = json.dumps(manifest, indent=2, sort_keys=True)
    _write(repo_root / "gen" / "foo" / ".provenance.json", data)
    _write(repo_root / "verification" / "foo" / ".provenance.json", data)


def _setup(repo_root, include_code_files=True):
    p_entry = _build_repo(repo_root)
    writer = _load_writer()
    code_files = writer.code_files("comp-foo", repo_root)
    _write_both(repo_root, _manifest(p_entry, dict(code_files), include_code_files))
    return p_entry


def _check(repo_root, h="H"):
    return provenance_checker.check_provenance("comp-foo", h, {}, repo_root)


def test_hit_when_nothing_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _setup(repo_root)
    result = _check(repo_root)
    assert field(result, "hit") is True
    assert list(field(result, "code_changes")) == []


def test_tests_differ_then_code_differs(tmp_path):
    repo_root = tmp_path / "repo"
    _setup(repo_root)

    _write(repo_root / TEST_REL, "def test(): assert True\n")
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "tests differ"
    assert list(field(result, "code_changes")) == [TEST_REL]

    with open(repo_root / CODE_REL, "a", encoding="utf-8") as fh:
        fh.write("y = 2\n")
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "code differs"
    assert list(field(result, "code_changes")) == [CODE_REL, TEST_REL]


def test_records_differ(tmp_path):
    repo_root = tmp_path / "repo"
    _setup(repo_root)
    other = {
        "spec_bundle_hash": "HB",
        "spec_bundle_parts": None,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [],
        "drivers": [],
        "code_files": {"gen/bar/bar.py": "sha256:" + "0" * 64},
    }
    _write(
        repo_root / "verification" / "foo" / ".provenance.json",
        json.dumps(other, indent=2, sort_keys=True),
    )
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "records differ"
    assert list(field(result, "code_changes")) == []


def test_hash_formula_differs_without_code_files(tmp_path):
    repo_root = tmp_path / "repo"
    _setup(repo_root, include_code_files=False)
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"
    assert list(field(result, "code_changes")) == []


def test_spec_bundle_hash_differs_still_lists_code_changes(tmp_path):
    repo_root = tmp_path / "repo"
    _setup(repo_root)
    _write(repo_root / TEST_REL, "def test(): assert True\n")
    result = _check(repo_root, h="OTHER")
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert list(field(result, "code_changes")) == [TEST_REL]