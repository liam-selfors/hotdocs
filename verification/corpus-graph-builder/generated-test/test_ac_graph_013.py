# hotdocs-criterion: sha256:309abbeea9d88588e02a9a14df083291efefa274271d142d5ba0814285f2f9b8
import json
from pathlib import Path

import corpus_graph_builder


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    _write(
        repo_root / "specs" / "product" / "x.md",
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
        repo_root / "specs" / "vars" / "y.md",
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
        repo_root / "specs" / "components" / "a" / "component.md",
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
        "Does a.\n",
    )
    _write(
        repo_root / "specs" / "components" / "b" / "component.md",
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
        "Does b.\n",
    )
    _write(
        repo_root / "gen" / "a" / ".overrides.json",
        json.dumps(["x.py"]),
    )
    _write(
        repo_root / "verification" / "a" / ".provenance.json",
        json.dumps(
            {
                "model_pin": "m",
                "verification_report": {"overall": "pass"},
            }
        ),
    )


def test_ac_graph_013_written_graph_validates_against_schema(tmp_path, asset_runner):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    written = corpus_graph_builder.write_corpus_graph(graph, repo_root)

    written_path = Path(written)
    assert written_path.resolve() == (
        repo_root / "verification" / "corpus-graph.json"
    ).resolve()

    instance = json.loads(written_path.read_text(encoding="utf-8"))

    # The instance is not trivially empty: the component under test is in it.
    assert "comp-a" in instance["nodes"]

    run = asset_runner("schemas/graph.schema.json")
    assert run("validate", [instance]) == []