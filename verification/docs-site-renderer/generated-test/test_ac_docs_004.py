# hotdocs-criterion: sha256:b3d4630b9ef7bb16a2799acf0f75802093ebc5b5136bc205a179892ee5e2744e
"""AC-DOCS-004: given only corpus-graph.json as input, render_docs_site
completes successfully, reading no file except its own asset static/app.js
(and the tool's own code and the tool's own ui-style look, which the
interface states are not data sources)."""

import dataclasses
import importlib.util
import json
import os
import sys
from pathlib import Path

import docs_site_renderer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# --- read recording via a single, gated audit hook --------------------------

_RECORDER = {"active": False, "busy": False, "opened": []}


def _audit(event, args):
    if event != "open" or not _RECORDER["active"] or _RECORDER["busy"]:
        return
    _RECORDER["busy"] = True
    try:
        path = args[0] if args else None
        if isinstance(path, bytes):
            path = os.fsdecode(path)
        if isinstance(path, (str, os.PathLike)):
            _RECORDER["opened"].append(os.path.realpath(os.fspath(path)))
    except Exception:
        pass
    finally:
        _RECORDER["busy"] = False


sys.addaudithook(_audit)


# --- helpers ----------------------------------------------------------------

def _tool_gen_dir():
    return next(
        p for p in Path(docs_site_renderer.__file__).resolve().parents if p.name == "gen"
    )


def _app_js_path():
    return (Path(docs_site_renderer.__file__).resolve().parent.parent / "static" / "app.js").resolve()


def _make_corpus_graph(data):
    """Build a CorpusGraph from the parsed corpus-graph.json, using
    corpus-graph-builder's own dataclass when it loads, else a dataclass of
    the same documented shape."""
    gen = _tool_gen_dir()
    base = gen / "corpus-graph-builder"
    candidates = [base / "corpus_graph_builder.py", base / "corpus_graph_builder" / "__init__.py"]
    for path in candidates:
        if path.is_file():
            try:
                mod = load_module(path, "corpus_graph_builder")
                cls = getattr(mod, "CorpusGraph")
                return cls(nodes=data["nodes"], edges=data["edges"], aggregates=data["aggregates"])
            except Exception:
                break

    @dataclasses.dataclass
    class CorpusGraph:
        nodes: dict
        edges: list
        aggregates: dict

        def to_dict(self):
            return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

        def to_json_bytes(self):
            return (
                json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
            ).encode("utf-8")

    return CorpusGraph(nodes=data["nodes"], edges=data["edges"], aggregates=data["aggregates"])


def _graph_dict():
    return {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "comp-foo": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {
                    "component.md": "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n---\n\n# Foo\n",
                    "requirements/R-FOO-001.md": "# R-FOO-001\n\n**R-FOO-001** - Foo MUST work.\n",
                },
            },
            "comp-bar": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "unknown",
                "sealed": True,
                "pinned_overrides": [],
                "owners": [],
                "documents": {},
            },
            "VAR-FOO-URL": {"type": "var"},
        },
        "edges": [
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
            {"from": "comp-foo", "to": "VAR-FOO-URL", "kind": "uses_var"},
            {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }


def _is_under(path, root):
    root = os.path.realpath(str(root))
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


# --- the test ---------------------------------------------------------------

def test_render_reads_no_file_but_its_own_asset(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "verification").mkdir(parents=True)
    graph_file = repo / "verification" / "corpus-graph.json"
    graph_file.write_text(
        json.dumps(_graph_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )

    # The test, not the renderer, reads the only input.
    data = json.loads(graph_file.read_text(encoding="utf-8"))
    graph = _make_corpus_graph(data)

    out_dir = tmp_path / "out"
    empty_cwd = tmp_path / "empty"
    empty_cwd.mkdir()
    monkeypatch.chdir(empty_cwd)

    gen = _tool_gen_dir()
    app_js = os.path.realpath(str(_app_js_path()))
    ui_style_dir = gen / "ui-style"
    prefixes = {sys.prefix, sys.base_prefix, sys.exec_prefix, getattr(sys, "base_exec_prefix", sys.prefix)}
    code_suffixes = (".py", ".pyc", ".so", ".pyd", ".dylib", ".pth")

    _RECORDER["opened"] = []
    _RECORDER["active"] = True
    try:
        result = docs_site_renderer.render_docs_site(graph, out_dir)
    finally:
        _RECORDER["active"] = False
    opened = list(_RECORDER["opened"])

    # It completes successfully.
    assert result is None
    assert (out_dir / "index.html").is_file()

    # It never read the input file, nor anything else in the corpus.
    assert not any(_is_under(p, repo) for p in opened), [p for p in opened if _is_under(p, repo)]
    assert not any(_is_under(p, empty_cwd) for p in opened)

    # Every other file it opened is its own asset, the tool's own look,
    # its own output, or code being imported.
    def allowed(p):
        if p == app_js:
            return True
        if _is_under(p, ui_style_dir):
            return True
        if _is_under(p, out_dir):
            return True
        if p.endswith(code_suffixes) or (os.sep + "__pycache__" + os.sep) in p:
            return True
        if any(_is_under(p, pre) for pre in prefixes if pre):
            return True
        return False

    disallowed = [p for p in opened if not allowed(p)]
    assert disallowed == [], disallowed