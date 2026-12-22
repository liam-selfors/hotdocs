# hotdocs-criterion: sha256:9066908de0d708217cc31c19775312a62c91795d875caa8283e8dbc5d9896e4a
import hashlib
import json
from pathlib import Path

import provenance_writer


def h(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


def write_bytes(root, rel, data):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def build_repo(repo_root):
    write_bytes(repo_root, "gen/foo/foo.py", b"x = 1\n")
    write_bytes(repo_root, "gen/foo/static/a.js", b"a\n")
    write_bytes(repo_root, "gen/foo/__pycache__/foo.cpython-314.pyc", b"\x00")
    write_bytes(repo_root, "gen/foo/.overrides.json", b"[]")
    write_bytes(repo_root, "gen/foo/.provenance.json", b"{}")
    write_bytes(
        repo_root,
        "verification/foo/generated-test/test_ac_foo_001.py",
        b"def test(): pass\n",
    )
    write_bytes(repo_root, "verification/foo/conftest.py", b"")
    write_bytes(repo_root, "verification/foo/.provenance.json", b"{}")


EXPECTED = {
    "gen/foo/foo.py": h(b"x = 1\n"),
    "gen/foo/static/a.js": h(b"a\n"),
    "verification/foo/generated-test/test_ac_foo_001.py": h(b"def test(): pass\n"),
}

EXPECTED_ORDER = [
    "gen/foo/foo.py",
    "gen/foo/static/a.js",
    "verification/foo/generated-test/test_ac_foo_001.py",
]


def test_code_files_for_foo(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)

    result = provenance_writer.code_files("comp-foo", repo_root)

    assert dict(result) == EXPECTED
    assert list(result.keys()) == EXPECTED_ORDER


def test_code_files_for_missing_component(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)

    result = provenance_writer.code_files("comp-bar", repo_root)

    assert dict(result) == {}


def test_write_provenance_records_code_files(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)

    read_paths = [repo_root / rel for rel in EXPECTED_ORDER]
    before = {str(p): p.read_bytes() for p in read_paths}

    inputs = {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    for manifest_path in (
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ):
        assert manifest_path.is_file()
        manifest = json.loads(manifest_path.read_bytes().decode("utf-8"))
        assert isinstance(manifest, dict)
        assert "code_files" in manifest
        assert manifest["code_files"] == EXPECTED

    after = {str(p): p.read_bytes() for p in read_paths}
    assert after == before