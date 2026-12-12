# hotdocs-criterion: sha256:00b06c8c0eb76a8f6b959733c3cb095215e26cc19e2157ab9eaecf589e3c5dc8
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(slug, sealed, body):
    lines = [
        "---",
        "id: " + "comp-" + slug,
        "title: " + "Component " + slug,
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "realizes: []",
        "uses_var: []",
        "sealed: " + ("true" if sealed else "false"),
    ]
    if sealed:
        lines.append("source_path: " + "legacy/" + slug + "/")
    lines.append("---")
    lines.append("")
    lines.append(body)
    return "\n".join(lines) + "\n"


def _build_fixture(repo_root):
    _write(
        repo_root / "specs" / "components" / "a" / "component.md",
        _component_md("a", True, "# Component a\n\n## Purpose\n\nA small component."),
    )
    _write(repo_root / "gen" / "a" / ".overrides.json", json.dumps(["x.py"]))
    manifest = {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
        "verification_report": {"component_id": "comp-a", "overall": "pass"},
    }
    _write(repo_root / "verification" / "a" / ".provenance.json", json.dumps(manifest))

    _write(
        repo_root / "specs" / "components" / "b" / "component.md",
        _component_md("b", False, "# Component b\n\n## Purpose\n\nAnother small component."),
    )

    big_body = " ".join(["word"] * 4001)
    _write(
        repo_root / "specs" / "components" / "big" / "component.md",
        _component_md("big", True, big_body),
    )


def test_ac_graph_003_component_node_fields(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    as_dict = graph.to_dict()
    nodes = field(as_dict, "nodes")

    a = nodes["comp-a"]
    assert field(a, "type") == "component"
    assert field(a, "verification") == {"component_id": "comp-a", "overall": "pass"}
    assert field(a, "provenance") == {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
    }
    assert field(a, "size_status") == "ok"
    assert field(a, "sealed") is True
    assert field(a, "pinned_overrides") == ["x.py"]

    b = nodes["comp-b"]
    assert field(b, "type") == "component"
    assert field(b, "verification") is None
    assert field(b, "provenance") is None
    assert field(b, "sealed") is False
    assert field(b, "pinned_overrides") == []

    big = nodes["comp-big"]
    assert field(big, "type") == "component"
    assert field(big, "size_status") == "over"

    data = graph.to_json_bytes()
    assert isinstance(data, bytes)
    parsed = json.loads(data.decode("utf-8"))
    pnodes = parsed["nodes"]
    assert pnodes["comp-a"]["verification"] == {"component_id": "comp-a", "overall": "pass"}
    assert pnodes["comp-a"]["provenance"] == {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
    }
    assert pnodes["comp-a"]["size_status"] == "ok"
    assert pnodes["comp-a"]["sealed"] is True
    assert pnodes["comp-a"]["pinned_overrides"] == ["x.py"]
    assert pnodes["comp-b"]["verification"] is None
    assert pnodes["comp-b"]["provenance"] is None
    assert pnodes["comp-b"]["sealed"] is False
    assert pnodes["comp-b"]["pinned_overrides"] == []
    assert pnodes["comp-big"]["size_status"] == "over"