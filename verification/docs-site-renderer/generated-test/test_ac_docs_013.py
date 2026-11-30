# hotdocs-criterion: sha256:6fe2174da4fbaaa8b45b87e56211b7bb1d47bc53c15c4068fafd895605e484be
import dataclasses
import importlib.util
import json
import sys
from pathlib import Path

import docs_site_renderer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


@dataclasses.dataclass
class _FallbackCorpusGraph:
    nodes: dict
    edges: list
    aggregates: dict

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")


def _corpus_graph_class():
    try:
        gen = next(
            p for p in Path(docs_site_renderer.__file__).resolve().parents if p.name == "gen"
        )
        base = gen / "corpus-graph-builder"
        flat = base / "corpus_graph_builder.py"
        path = flat if flat.is_file() else base / "corpus_graph_builder" / "__init__.py"
        if not path.is_file():
            return _FallbackCorpusGraph
        module = load_module(path, "corpus_graph_builder")
        cls = getattr(module, "CorpusGraph", None)
        return cls if cls is not None else _FallbackCorpusGraph
    except Exception:
        return _FallbackCorpusGraph


def _component_node(slug, size_status):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": size_status,
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {"component.md": "# " + slug + "\n\nA component.\n"},
    }


def _build_graph():
    nodes = {
        "P-ALPHA": {"type": "capability"},
        "comp-alpha": _component_node("comp-alpha", "ok"),
        "comp-beta": _component_node("comp-beta", "over"),
    }
    edges = [
        {"from": "comp-alpha", "to": "P-ALPHA", "kind": "realizes"},
        {"from": "comp-alpha", "to": "comp-beta", "kind": "depends_on"},
    ]
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    cls = _corpus_graph_class()
    try:
        return cls(nodes=nodes, edges=edges, aggregates=aggregates)
    except Exception:
        return _FallbackCorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


def test_ac_docs_013_every_page_has_one_head_style_and_no_other_css(tmp_path):
    graph = _build_graph()
    out_dir = tmp_path / "site"

    docs_site_renderer.render_docs_site(graph, out_dir)

    # The pages R-DOCS-001 names must all exist, so the check below is not vacuous.
    expected = [
        out_dir / "index.html",
        out_dir / "dashboard.html",
        out_dir / "nodes" / "comp-alpha.html",
        out_dir / "nodes" / "comp-beta.html",
        out_dir / "nodes" / "P-ALPHA.html",
    ]
    for path in expected:
        assert path.is_file(), "missing page: " + str(path)

    html_files = sorted(out_dir.rglob("*.html"))
    assert len(html_files) >= len(expected)

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        name = str(path.relative_to(out_dir))

        assert text.count("<style") == 1, name + ": expected exactly one <style"

        head_at = text.find("<head")
        style_at = text.find("<style")
        head_end_at = text.find("</head>")
        assert head_at != -1, name + ": no <head"
        assert head_end_at != -1, name + ": no </head>"
        assert head_at < style_at < head_end_at, name + ": <style not inside <head>"

        open_end = text.find(">", style_at)
        assert open_end != -1, name + ": unterminated <style tag"
        close_at = text.find("</style>", open_end)
        assert close_at != -1, name + ": no </style>"
        assert close_at < head_end_at, name + ": </style> not inside <head>"
        style_text = text[open_end + 1:close_at]
        assert ".tone-ok" in style_text, name + ": style lacks .tone-ok"
        assert "--color-bg" in style_text, name + ": style lacks --color-bg"

        assert " style=" not in text, name + ": holds a style= attribute"
        assert "<link" not in text, name + ": holds a <link element"