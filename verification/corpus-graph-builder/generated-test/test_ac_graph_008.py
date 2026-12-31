# hotdocs-criterion: sha256:b601ad107215ef1f97d018e0d6e8dac2ac5dbeef83b3ebf305cbc5b2dc4dc58d
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATED_AT = "2026-11-08T00:19:53Z"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
    _write(repo_root / "specs" / "components" / "a" / "component.md", _component_md("a"))
    _write(repo_root / "specs" / "components" / "b" / "component.md", _component_md("b"))
    manifest = {
        "generated_at": GENERATED_AT,
        "verification_report": {"overall": "pass"},
    }
    _write(
        repo_root / "verification" / "a" / ".provenance.json",
        json.dumps(manifest, indent=2) + "\n",
    )


def test_ac_graph_008(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    graph_one = corpus_graph_builder.build_corpus_graph(repo_root)
    graph_two = corpus_graph_builder.build_corpus_graph(repo_root)

    bytes_one = graph_one.to_json_bytes()
    bytes_two = graph_two.to_json_bytes()
    assert isinstance(bytes_one, bytes)
    assert isinstance(bytes_two, bytes)
    assert bytes_one == bytes_two

    expected_path = (repo_root / "verification" / "corpus-graph.json").resolve()

    written_one = corpus_graph_builder.write_corpus_graph(graph_one, repo_root)
    assert Path(written_one).resolve() == expected_path
    file_bytes_one = Path(written_one).read_bytes()

    written_two = corpus_graph_builder.write_corpus_graph(graph_two, repo_root)
    assert Path(written_two).resolve() == expected_path
    file_bytes_two = Path(written_two).read_bytes()

    assert file_bytes_one == bytes_one
    assert file_bytes_two == bytes_one
    assert file_bytes_one == file_bytes_two

    for raw in (bytes_one, bytes_two, file_bytes_one, file_bytes_two):
        doc = json.loads(raw.decode("utf-8"))
        node = doc["nodes"]["comp-a"]
        provenance = node["provenance"]
        assert isinstance(provenance, dict)
        assert isinstance(provenance["generated_at"], str)
        assert provenance["generated_at"] == GENERATED_AT
        assert node["verification"] == {"overall": "pass"}