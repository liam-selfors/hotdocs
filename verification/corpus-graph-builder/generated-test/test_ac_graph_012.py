# hotdocs-criterion: sha256:6d790f2b754031e0f7c4ec2e6c441bc0f931357bb0cf83bc4fb8a3d65902808b
"""AC-GRAPH-012 (covers R-GRAPH-008): to_json_bytes() is json.dumps(to_dict(),
sort_keys=True, indent=2, ensure_ascii=True) + "\\n", UTF-8, so a non-ASCII
owner is written escaped as \\u00e9 and never as a raw "é"."""

import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _build_fixture(repo_root: Path) -> None:
    component_md = (
        "---\n"
        "id: comp-a\n"
        "title: Component A\n"
        "status: draft\n"
        "owners: [\u00e9quipe]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/a/\n"
        "---\n"
        "\n"
        "# Component A\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component whose owner name is not ASCII.\n"
    )
    _write(repo_root / "specs" / "components" / "a" / "component.md", component_md)


def test_ac_graph_012_json_bytes_are_ascii_escaped(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    as_dict = graph.to_dict()
    nodes = field(as_dict, "nodes")
    assert "comp-a" in nodes
    assert field(nodes["comp-a"], "owners") == ["\u00e9quipe"]

    data = graph.to_json_bytes()
    assert isinstance(data, bytes)

    expected = (
        json.dumps(graph.to_dict(), sort_keys=True, indent=2, ensure_ascii=True)
        + "\n"
    ).encode("utf-8")
    assert data == expected

    assert b"\\u00e9quipe" in data
    assert "\u00e9".encode("utf-8") not in data
    assert "\u00e9" not in data.decode("utf-8")