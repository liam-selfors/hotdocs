# hotdocs-criterion: sha256:e20c41ac237bd686ebaf92c8b9c50b9f6f412ec1edebb90801cd06dea75031f6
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


def test_ac_graph_009_license_scan_read_verbatim_from_manifest(tmp_path):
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
    license_scan = provenance["license_scan"] if isinstance(provenance, dict) else getattr(provenance, "license_scan")
    assert license_scan == {"blocked": True, "findings": ["GPL-3.0 in x.c"]}
    assert type(license_scan["blocked"]) is bool
    assert list(license_scan.keys()) == ["blocked", "findings"] or set(license_scan.keys()) == {"blocked", "findings"}

    # The serialized form carries the same exact value.
    as_dict = graph.to_dict()
    assert as_dict["nodes"]["comp-a"]["provenance"]["license_scan"] == {
        "blocked": True,
        "findings": ["GPL-3.0 in x.c"],
    }