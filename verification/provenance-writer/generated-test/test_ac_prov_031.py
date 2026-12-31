# hotdocs-criterion: sha256:99f84ae452a21fd89c3e2a475eed09c58198031d7dca997e05a86e3674d698f4
import json
from pathlib import Path

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def minimal_inputs():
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


def write_component_md(repo_root, frontmatter_lines):
    comp_dir = Path(repo_root) / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "".join(line + "\n" for line in frontmatter_lines)
        + "---\n"
        + "\n"
        + "# Foo\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )
    (comp_dir / "component.md").write_text(text, encoding="utf-8")


def read_manifests(repo_root):
    root = Path(repo_root)
    gen_path = root / "gen" / "foo" / ".provenance.json"
    ver_path = root / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_depends_on_deduplicated_and_sorted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component_md(
        repo_root,
        [
            "id: comp-foo",
            "title: Foo",
            "status: draft",
            "owners: [pipeline-team]",
            "sealed: true",
            "source_path: legacy/foo/",
            "depends_on: [comp-zed, comp-bar, comp-zed]",
        ],
    )

    result = provenance_writer.write_provenance("comp-foo", minimal_inputs(), repo_root)
    assert result is None

    manifests = read_manifests(repo_root)
    for manifest in manifests:
        assert "depends_on" in manifest
        assert manifest["depends_on"] == ["comp-bar", "comp-zed"]


def test_depends_on_empty_when_key_absent(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component_md(
        repo_root,
        [
            "id: comp-foo",
            "title: Foo",
            "status: draft",
            "owners: [pipeline-team]",
            "sealed: true",
            "source_path: legacy/foo/",
        ],
    )

    result = provenance_writer.write_provenance("comp-foo", minimal_inputs(), repo_root)
    assert result is None

    manifests = read_manifests(repo_root)
    for manifest in manifests:
        assert "depends_on" in manifest
        assert manifest["depends_on"] == []