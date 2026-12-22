# hotdocs-criterion: sha256:a8ecc35c122a0fc859587ab67ea2a85f8ee7b26756096bdbd96a2bdf164d3254
import hashlib
import json
from pathlib import Path

import provenance_writer


def h(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


def _write(root, rel, data):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def _build_repo(repo_root):
    _write(repo_root, "gen/foo/foo.py", b"x = 1\n")
    _write(repo_root, "gen/foo/static/a.js", b"a\n")
    _write(repo_root, "gen/foo/__pycache__/foo.cpython-314.pyc", b"\x00")
    _write(repo_root, "gen/foo/.overrides.json", b"[]")
    _write(repo_root, "gen/foo/.provenance.json", b"{}")
    _write(
        repo_root,
        "verification/foo/generated-test/test_ac_foo_001.py",
        b"def test(): pass\n",
    )
    _write(repo_root, "verification/foo/conftest.py", b"")
    _write(repo_root, "verification/foo/.provenance.json", b"{}")


def _expected():
    return {
        "gen/foo/foo.py": h(b"x = 1\n"),
        "gen/foo/static/a.js": h(b"a\n"),
        "verification/foo/generated-test/test_ac_foo_001.py": h(
            b"def test(): pass\n"
        ),
    }


def test_code_files_lists_hashes_in_sorted_order(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    result = provenance_writer.code_files("comp-foo", repo_root)
    expected = _expected()

    assert dict(result) == expected
    assert list(result.keys()) == [
        "gen/foo/foo.py",
        "gen/foo/static/a.js",
        "verification/foo/generated-test/test_ac_foo_001.py",
    ]


def test_code_files_of_missing_component_is_empty(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    result = provenance_writer.code_files("comp-bar", repo_root)

    assert dict(result) == {}


def test_write_provenance_records_code_files_and_changes_none(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    read_paths = [
        "gen/foo/foo.py",
        "gen/foo/static/a.js",
        "verification/foo/generated-test/test_ac_foo_001.py",
    ]
    before = {rel: (repo_root / rel).read_bytes() for rel in read_paths}

    inputs = {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    expected = _expected()
    for rel in ("gen/foo/.provenance.json", "verification/foo/.provenance.json"):
        manifest = json.loads((repo_root / rel).read_text(encoding="utf-8"))
        assert manifest["code_files"] == expected, rel

    after = {rel: (repo_root / rel).read_bytes() for rel in read_paths}
    assert after == before