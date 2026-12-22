# hotdocs-criterion: sha256:1ecee46e7759271140f6e454ad6a2992550b0d294c589a9975650510f8e1b32b
from pathlib import Path

import upstream_linker


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _frontmatter_doc(comp_id, depends_on_line):
    return (
        "---\n"
        + "id: " + comp_id + "\n"
        + "title: " + comp_id + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/" + comp_id + "/\n"
        + depends_on_line + "\n"
        + "---\n\n# " + comp_id + "\n"
    )


def test_no_specs_directory_gives_empty_dict(tmp_path):
    repo_root = tmp_path / "proj"
    repo_root.mkdir()
    result = upstream_linker.qualified_dependencies(repo_root)
    assert result == {}


def test_qualified_dependencies_mapping_and_order(tmp_path):
    repo_root = tmp_path / "proj"
    comps = repo_root / "specs" / "components"

    _write(
        comps / "b" / "component.md",
        _frontmatter_doc(
            "comp-b",
            'depends_on: [comp-a, "up:comp-foo", "zz:comp-q"]',
        ),
    )
    _write(
        comps / "a" / "component.md",
        _frontmatter_doc(
            "comp-a",
            'depends_on: ["up:comp-foo", "Bad:thing"]',
        ),
    )
    _write(comps / "c" / "component.md", "# No frontmatter\n")
    _write(
        comps / "d" / "component.md",
        _frontmatter_doc("comp-d", "depends_on: up:comp-foo"),
    )

    result = upstream_linker.qualified_dependencies(repo_root)

    expected = {
        "Bad:thing": ["specs/components/a/component.md"],
        "up:comp-foo": [
            "specs/components/a/component.md",
            "specs/components/b/component.md",
        ],
        "zz:comp-q": ["specs/components/b/component.md"],
    }
    assert dict(result) == expected
    assert list(result.keys()) == ["Bad:thing", "up:comp-foo", "zz:comp-q"]
    for key, value in expected.items():
        assert list(result[key]) == value