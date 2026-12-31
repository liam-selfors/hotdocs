# hotdocs-criterion: sha256:7f45cb4fdd290c1649611e8e9f1fbf9aa6a93f7d5148ce6ab9c0b50b7a84b9c1
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root: Path) -> None:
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
        json.dumps(manifest),
    )


def test_ac_graph_009_license_scan_read_from_manifest_file(tmp_path):
    repo_root = tmp_path
    _build_fixture(repo_root)
    assert not (repo_root / "gen" / "license-scanner").exists()

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes
    node = nodes["comp-a"]
    provenance = field(node, "provenance")
    assert provenance is not None
    assert provenance["license_scan"] == {
        "blocked": True,
        "findings": ["GPL-3.0 in x.c"],
    }
    assert type(provenance["license_scan"]) is dict
    assert provenance["license_scan"]["blocked"] is True
    assert type(provenance["license_scan"]["findings"]) is list