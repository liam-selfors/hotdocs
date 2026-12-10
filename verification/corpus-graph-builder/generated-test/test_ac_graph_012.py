# hotdocs-criterion: sha256:85ec176f06979bdd5c13ee1565941dbbfebc1f7e22440ca5955f252f1595628c
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    component_md = (
        "---\n"
        + "id: comp-a\n"
        + "title: Component A\n"
        + "status: draft\n"
        + "owners: [" + "\u00e9quipe" + "]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: []\n"
        + "sealed: true\n"
        + "source_path: legacy/a/\n"
        + "---\n"
        + "\n"
        + "# Component A\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component owned by a team with a non-ASCII name.\n"
    )
    _write(repo_root / "specs" / "components" / "a" / "component.md", component_md)


def test_ac_graph_012_to_json_bytes_is_ascii_escaped_canonical_json(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    data = graph.to_json_bytes()
    assert isinstance(data, bytes)

    as_dict = graph.to_dict()
    nodes = field(as_dict, "nodes")
    assert "comp-a" in nodes
    assert field(nodes["comp-a"], "owners") == ["\u00e9quipe"]

    expected = (
        json.dumps(as_dict, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    ).encode("utf-8")
    assert data == expected

    assert b"\\u00e9quipe" in data
    assert "\u00e9".encode("utf-8") not in data
    text = data.decode("utf-8")
    assert "\u00e9" not in text
    assert "\\u00e9quipe" in text

    # Deterministic: a second call, and a second build, give the same bytes.
    assert graph.to_json_bytes() == data
    again = corpus_graph_builder.build_corpus_graph(repo_root)
    assert again.to_json_bytes() == data