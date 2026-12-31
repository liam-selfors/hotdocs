# hotdocs-criterion: sha256:6dac8a757e9b3b4969b1a8eca6eae2f1b9c40d14bad63d4d2282ad067ab7c8ef
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _component_md(slug, sealed, body):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Component " + slug,
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "realizes: []",
        "uses_var: []",
        "sealed: " + ("true" if sealed else "false"),
    ]
    if sealed:
        lines.append("source_path: legacy/" + slug + "/")
    lines.append("---")
    return "\n".join(lines) + "\n" + body


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    _write(
        repo_root / "specs" / "components" / "a" / "component.md",
        _component_md("a", True, "\n# Component a\n\nA small component.\n"),
    )
    _write(
        repo_root / "specs" / "components" / "b" / "component.md",
        _component_md("b", False, "\n# Component b\n\nAnother small component.\n"),
    )
    big_body = " ".join(["word"] * 4001) + "\n"
    _write(
        repo_root / "specs" / "components" / "big" / "component.md",
        _component_md("big", True, big_body),
    )
    _write(repo_root / "gen" / "a" / ".overrides.json", json.dumps(["x.py"]))
    manifest = {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
        "verification_report": {"component_id": "comp-a", "overall": "pass"},
    }
    _write(
        repo_root / "verification" / "a" / ".provenance.json",
        json.dumps(manifest),
    )


def test_ac_graph_003(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    nodes = field(graph, "nodes")

    a = nodes["comp-a"]
    assert field(a, "verification") == {"component_id": "comp-a", "overall": "pass"}
    assert field(a, "provenance") == {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
    }
    assert field(a, "size_status") == "ok"
    assert field(a, "sealed") is True
    assert field(a, "pinned_overrides") == ["x.py"]

    b = nodes["comp-b"]
    assert field(b, "verification") is None
    assert field(b, "provenance") is None
    assert field(b, "sealed") is False
    assert field(b, "pinned_overrides") == []

    big = nodes["comp-big"]
    assert field(big, "size_status") == "over"

    data = graph.to_json_bytes()
    assert isinstance(data, bytes)
    parsed = json.loads(data.decode("utf-8"))
    assert parsed["nodes"]["comp-a"]["verification"] == {
        "component_id": "comp-a",
        "overall": "pass",
    }
    assert parsed["nodes"]["comp-b"]["provenance"] is None