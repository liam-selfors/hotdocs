# hotdocs-criterion: sha256:e1eaea9f4e7a7abe866996c2152df772dc9abdcb7f3d04de3e62cf7491e80efb
import json
from pathlib import Path

import provenance_writer


def _minimal_inputs():
    return {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _write_component_md(repo_root, frontmatter_lines):
    comp_dir = Path(repo_root) / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = "---\n" + "".join(line + "\n" for line in frontmatter_lines) + "---\n\n# Foo\n\n## Purpose\n\nA fixture component.\n"
    path = comp_dir / "component.md"
    path.write_text(text, encoding="utf-8")
    return path


def _base_frontmatter():
    return [
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]


def _read_manifests(repo_root):
    repo_root = Path(repo_root)
    gen_path = repo_root / "gen" / "foo" / ".provenance.json"
    ver_path = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_depends_on_deduplicated_and_sorted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    component_md = _write_component_md(
        repo_root,
        _base_frontmatter() + ["depends_on: [comp-zed, comp-bar, comp-zed]"],
    )
    before = component_md.read_bytes()

    result = provenance_writer.write_provenance("comp-foo", _minimal_inputs(), repo_root)
    assert result is None

    for manifest in _read_manifests(repo_root):
        assert "depends_on" in manifest
        assert manifest["depends_on"] == ["comp-bar", "comp-zed"]

    # component.md is never changed
    assert component_md.read_bytes() == before


def test_depends_on_empty_when_key_absent(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component_md(repo_root, _base_frontmatter())

    provenance_writer.write_provenance("comp-foo", _minimal_inputs(), repo_root)

    for manifest in _read_manifests(repo_root):
        assert "depends_on" in manifest
        assert manifest["depends_on"] == []