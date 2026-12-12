# hotdocs-criterion: sha256:d782332e3bb759ab4289c89ea10e966640a0064372aee021ab2d5f90fe28068a
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    component_md = (
        "---\n"
        "id: comp-a\n"
        "title: Component A\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / "a" / "component.md", component_md)

    manifest = {
        "license_scan": {"blocked": True, "findings": ["GPL-3.0 in x.c"]},
        "verification_report": {"overall": "pass"},
    }
    _write(
        repo_root / "verification" / "a" / ".provenance.json",
        json.dumps(manifest, indent=2) + "\n",
    )


def test_ac_graph_009_license_scan_read_from_manifest_verbatim(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    assert not (repo_root / "gen" / "license-scanner").exists()

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes
    node = nodes["comp-a"]

    provenance = field(node, "provenance")
    assert provenance is not None

    license_scan = provenance["license_scan"]
    assert license_scan == {"blocked": True, "findings": ["GPL-3.0 in x.c"]}
    assert license_scan["blocked"] is True
    assert isinstance(license_scan["findings"], list)
    assert set(license_scan.keys()) == {"blocked", "findings"}

    # The same value survives into the serialized document unchanged.
    doc = json.loads(graph.to_json_bytes().decode("utf-8"))
    assert doc["nodes"]["comp-a"]["provenance"]["license_scan"] == {
        "blocked": True,
        "findings": ["GPL-3.0 in x.c"],
    }

    # build_corpus_graph writes nothing.
    assert not (repo_root / "verification" / "corpus-graph.json").exists()