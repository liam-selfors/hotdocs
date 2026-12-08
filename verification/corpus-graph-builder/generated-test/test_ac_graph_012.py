# hotdocs-criterion: sha256:1dddf22c4fbef3cd5f96d6cbe45f4da3eac3f7f6722f5a0c0b6c82ab23c905ed
import json
from pathlib import Path

import corpus_graph_builder


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _build_fixture(repo_root):
    component_md = (
        "---\n"
        + "id: comp-a\n"
        + "title: Component A\n"
        + "status: draft\n"
        + "owners: [\u00e9quipe]\n"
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
        + "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / "a" / "component.md", component_md)


def test_ac_graph_012_to_json_bytes_ascii_escaped(tmp_path):
    repo_root = Path(tmp_path)
    _build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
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