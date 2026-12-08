# hotdocs-criterion: sha256:779259baab49548bf31260f2d087ca2791140935f21950eca37c671bfa161d27
import json
from pathlib import Path

import corpus_graph_builder


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    specs = repo_root / "specs"

    _write(
        specs / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "A capability.\n",
    )

    _write(
        specs / "vars" / "y.md",
        "---\n"
        "id: VAR-Y\n"
        "title: Var Y\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Var Y\n"
        "\n"
        "A var.\n",
    )

    _write(
        specs / "components" / "a" / "component.md",
        "---\n"
        "id: comp-a\n"
        "title: Component A\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [comp-b]\n"
        "realizes: [P-X]\n"
        "uses_var: [VAR-Y]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Component A\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Component A does a thing.\n",
    )

    _write(
        specs / "components" / "b" / "component.md",
        "---\n"
        "id: comp-b\n"
        "title: Component B\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/b/\n"
        "---\n"
        "\n"
        "# Component B\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Component B does another thing.\n",
    )

    _write(repo_root / "gen" / "a" / ".overrides.json", json.dumps(["x.py"]))

    _write(
        repo_root / "verification" / "a" / ".provenance.json",
        json.dumps(
            {"model_pin": "m", "verification_report": {"overall": "pass"}}
        ),
    )


def test_ac_graph_013_written_graph_validates_against_schema(tmp_path, asset_runner):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    written = corpus_graph_builder.write_corpus_graph(graph, repo_root)

    written_path = Path(written)
    assert written_path.is_file()

    instance = json.loads(written_path.read_text(encoding="utf-8"))

    run = asset_runner("schemas/graph.schema.json")
    assert run("validate", [instance]) == []