# hotdocs-criterion: sha256:bf162e987a3b7ad694c6c802f30911694cfbf423a215d2ebdb2b8ed201686b6c
import json
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, sealed, body):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Component " + slug.upper(),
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
    text = "\n".join(lines) + "\n" + body + "\n"
    comp_dir = repo_root / "specs" / "components" / slug
    _write(comp_dir / "component.md", text)
    upper = slug.upper()
    rid = "R-" + upper + "-001"
    acid = "AC-" + upper + "-001"
    _write(
        comp_dir / "requirements" / (rid + ".md"),
        "# " + rid + "\n\n**" + rid + "** — The component MUST exist.\n",
    )
    _write(
        comp_dir / "acceptance" / (acid + ".md"),
        "# " + acid + "\n\nCovers: " + rid + "\nKind: llm-judge\n\n"
        "The component exists.\n",
    )


def _build_fixture(repo_root):
    _write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\nid: P-X\ntitle: Capability X\nstatus: draft\nowners: [pipeline-team]\n---\n\n# Capability X\n",
    )
    _write(
        repo_root / "specs" / "vars" / "y.md",
        "---\nid: VAR-Y\ntitle: Var Y\nstatus: draft\nowners: [pipeline-team]\n---\n\n# Var Y\n",
    )
    _write(
        repo_root / "specs" / "decisions" / "D1.md",
        "---\nid: D1\ntitle: Decision One\nstatus: draft\nowners: [pipeline-team]\n---\n\n# D1\n",
    )

    _component(repo_root, "a", True, "\n# Component A\n\n## Purpose\n\nA small component.")
    _component(repo_root, "b", False, "\n# Component B\n\n## Purpose\n\nAnother small component.")
    _component(repo_root, "big", True, " ".join(["word"] * 4001))

    _write(repo_root / "gen" / "a" / ".overrides.json", json.dumps(["x.py"]))
    manifest = {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
        "verification_report": {"component_id": "comp-a", "overall": "pass"},
    }
    _write(repo_root / "verification" / "a" / ".provenance.json", json.dumps(manifest))


def _check_nodes(nodes):
    a = nodes["comp-a"]
    assert field(a, "verification") == {"component_id": "comp-a", "overall": "pass"}
    assert field(a, "provenance") == {
        "spec_bundle_hash": "sha256:abc",
        "generated_at": "2026-11-08T00:19:53Z",
    }
    assert field(a, "size_status") == "ok"
    assert field(a, "sealed") is True
    assert list(field(a, "pinned_overrides")) == ["x.py"]

    b = nodes["comp-b"]
    assert field(b, "verification") is None
    assert field(b, "provenance") is None
    assert field(b, "sealed") is False
    assert list(field(b, "pinned_overrides")) == []

    big = nodes["comp-big"]
    assert field(big, "size_status") == "over"


def test_ac_graph_003(tmp_path):
    repo_root = Path(tmp_path)
    _build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    _check_nodes(field(graph, "nodes"))

    data = graph.to_json_bytes()
    assert isinstance(data, bytes)
    parsed = json.loads(data.decode("utf-8"))
    _check_nodes(parsed["nodes"])

    as_dict = graph.to_dict()
    _check_nodes(as_dict["nodes"])

    assert not (repo_root / "verification" / "corpus-graph.json").exists()