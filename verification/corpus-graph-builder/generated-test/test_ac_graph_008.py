# hotdocs-criterion: sha256:276b4739a599afb5af926f3038ab9db5802da5e342d623e423018df5c10dc6e0
import json
from pathlib import Path

import corpus_graph_builder


GENERATED_AT = "2026-11-08T00:19:53Z"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _component_md(slug):
    return (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug.upper() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: []\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n"
        + "\n"
        + "# Component " + slug.upper() + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A small fixture component named " + slug + ".\n"
    )


def _build_fixture(repo_root):
    for slug in ("a", "b"):
        comp_dir = repo_root / "specs" / "components" / slug
        comp_dir.mkdir(parents=True, exist_ok=True)
        (comp_dir / "component.md").write_text(_component_md(slug), encoding="utf-8")

    manifest = {
        "generated_at": GENERATED_AT,
        "verification_report": {"overall": "pass"},
    }
    ver_dir = repo_root / "verification" / "a"
    ver_dir.mkdir(parents=True, exist_ok=True)
    (ver_dir / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_ac_graph_008_deterministic_bytes_and_plain_json(tmp_path):
    repo_root = Path(tmp_path)
    _build_fixture(repo_root)

    graph1 = corpus_graph_builder.build_corpus_graph(repo_root)
    graph2 = corpus_graph_builder.build_corpus_graph(repo_root)

    bytes1 = graph1.to_json_bytes()
    bytes2 = graph2.to_json_bytes()

    assert isinstance(bytes1, bytes)
    assert isinstance(bytes2, bytes)
    assert bytes1 == bytes2

    path1 = corpus_graph_builder.write_corpus_graph(graph1, repo_root)
    written1 = Path(path1).read_bytes()
    path2 = corpus_graph_builder.write_corpus_graph(graph2, repo_root)
    written2 = Path(path2).read_bytes()

    expected_path = repo_root / "verification" / "corpus-graph.json"
    assert Path(path1).resolve() == expected_path.resolve()
    assert Path(path2).resolve() == expected_path.resolve()

    assert written1 == bytes1
    assert written2 == bytes1

    for raw in (bytes1, written1, written2):
        doc = json.loads(raw.decode("utf-8"))
        nodes = doc["nodes"]
        assert "comp-a" in nodes
        node_a = nodes["comp-a"]
        provenance = node_a["provenance"]
        assert isinstance(provenance, dict)
        assert provenance["generated_at"] == GENERATED_AT
        assert isinstance(provenance["generated_at"], str)
        assert node_a["verification"] == {"overall": "pass"}

    # The in-memory graph also carries the plain string, not a parsed timestamp.
    nodes_attr = field(graph1, "nodes")
    node_a_attr = nodes_attr["comp-a"]
    prov_attr = field(node_a_attr, "provenance")
    assert field(prov_attr, "generated_at") == GENERATED_AT