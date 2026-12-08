# hotdocs-criterion: sha256:e80089cc17b81f360a0a8cb87b1356fa4b6802f5cc35cb891b85a35f75d4fb82
import json
from pathlib import Path

import corpus_graph_builder


GENERATED_AT = "2026-11-08T00:19:53Z"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(slug, depends_on):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Component " + slug.upper() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + ", ".join(depends_on) + "]\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# Component " + slug.upper() + "\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A small fixture component named " + slug + ".\n"
    )


def _build_fixture(repo_root):
    _write(
        repo_root / "specs" / "components" / "a" / "component.md",
        _component_md("a", ["comp-b"]),
    )
    _write(
        repo_root / "specs" / "components" / "b" / "component.md",
        _component_md("b", []),
    )
    manifest = {
        "generated_at": GENERATED_AT,
        "verification_report": {"overall": "pass"},
    }
    _write(
        repo_root / "verification" / "a" / ".provenance.json",
        json.dumps(manifest),
    )


def test_ac_graph_008_deterministic_plain_json(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    graph1 = corpus_graph_builder.build_corpus_graph(repo_root)
    graph2 = corpus_graph_builder.build_corpus_graph(repo_root)

    bytes1 = graph1.to_json_bytes()
    bytes2 = graph2.to_json_bytes()
    assert isinstance(bytes1, bytes)
    assert isinstance(bytes2, bytes)
    assert bytes1 == bytes2

    out1 = corpus_graph_builder.write_corpus_graph(graph1, repo_root)
    written1 = Path(out1).read_bytes()
    out2 = corpus_graph_builder.write_corpus_graph(graph2, repo_root)
    written2 = Path(out2).read_bytes()

    expected_path = repo_root / "verification" / "corpus-graph.json"
    assert Path(out1).resolve() == expected_path.resolve()
    assert Path(out2).resolve() == expected_path.resolve()

    assert written1 == bytes1
    assert written2 == bytes1

    for raw in (bytes1, bytes2, written1, written2):
        doc = json.loads(raw.decode("utf-8"))
        node_a = doc["nodes"]["comp-a"]
        provenance = node_a["provenance"]
        assert isinstance(provenance, dict)
        assert provenance["generated_at"] == GENERATED_AT
        assert isinstance(provenance["generated_at"], str)
        assert node_a["verification"] == {"overall": "pass"}