"""Corpus Graph Builder: builds verification/corpus-graph.json."""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import duckdb

_NODE_KINDS = ("component", "capability", "var")
_EDGE_KINDS = ("depends_on", "realizes", "uses_var")
_SIZE_CAP = 4000


@dataclass
class CorpusGraph:
    nodes: dict
    edges: list
    aggregates: dict

    def to_dict(self) -> dict:
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "aggregates": self.aggregates,
        }

    def to_json_bytes(self) -> bytes:
        text = json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True)
        return (text + "\n").encode("utf-8")


def _tool_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load_graph_query_engine(repo_root: Path):
    rel = Path("gen") / "graph-query-engine"
    directory = repo_root / rel
    if not directory.is_dir():
        directory = _tool_root() / rel
    path = directory / "graph_query_engine.py"
    spec = importlib.util.spec_from_file_location("graph_query_engine", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["graph_query_engine"] = module
    spec.loader.exec_module(module)
    return module


def _rows(con, sql: str) -> list:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def _rate(count: int, total: int) -> float:
    if total == 0:
        return 0.0
    return count / total


def _documents(component_dir: Path) -> dict:
    docs = {}
    for path in sorted(component_dir.rglob("*.md")):
        rel = path.relative_to(component_dir).as_posix()
        docs[rel] = path.read_bytes().decode("utf-8")
    return dict(sorted(docs.items()))


def _manifest(repo_root: Path, slug: str):
    path = repo_root / "verification" / slug / ".provenance.json"
    if not path.is_file():
        return None, None
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    verification = data.get("verification_report")
    provenance = {k: v for k, v in data.items() if k != "verification_report"}
    return verification, provenance


def _overrides(repo_root: Path, slug: str) -> list:
    path = repo_root / "gen" / slug / ".overrides.json"
    if not path.is_file():
        return []
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        return data
    return []


def _size_status(word_count) -> str:
    if word_count is None:
        return "unknown"
    if word_count <= _SIZE_CAP:
        return "ok"
    return "over"


def build_corpus_graph(repo_root: Path) -> CorpusGraph:
    repo_root = Path(repo_root)
    gqe = _load_graph_query_engine(repo_root)
    con = duckdb.connect()
    try:
        gqe.load_views(con, repo_root)
        node_rows = _rows(
            con,
            "SELECT id, kind FROM nodes "
            "WHERE kind IN ('component', 'capability', 'var')",
        )
        edge_rows = _rows(
            con,
            "SELECT source_id, target_id, edge_type FROM edges "
            "WHERE edge_type IN ('depends_on', 'realizes', 'uses_var')",
        )
        size_rows = _rows(con, "SELECT component_id, word_count FROM component_size")
        doc_rows = _rows(con, "SELECT * FROM component_docs")
    finally:
        con.close()

    sizes = {str(r["component_id"]): r["word_count"] for r in size_rows}
    docs_by_id = {str(r["id"]): r for r in doc_rows}

    edges = sorted(
        {
            (str(r["source_id"]), str(r["target_id"]), str(r["edge_type"]))
            for r in edge_rows
        }
    )
    edge_list = [{"from": s, "to": t, "kind": k} for s, t, k in edges]

    nodes = {}
    components, capabilities, variables = [], [], []
    for row in sorted(node_rows, key=lambda r: str(r["id"])):
        node_id = str(row["id"])
        kind = str(row["kind"])
        if kind == "component":
            components.append(node_id)
            slug = node_id[len("comp-"):]
            doc = docs_by_id[node_id]
            verification, provenance = _manifest(repo_root, slug)
            nodes[node_id] = {
                "type": "component",
                "verification": verification,
                "provenance": provenance,
                "size_status": _size_status(sizes.get(slug)),
                "sealed": bool(doc.get("sealed")),
                "pinned_overrides": _overrides(repo_root, slug),
                "owners": [str(o) for o in (doc.get("owners") or [])],
                "documents": _documents(repo_root / "specs" / "components" / slug),
            }
        else:
            if kind == "capability":
                capabilities.append(node_id)
            else:
                variables.append(node_id)
            nodes[node_id] = {"type": kind}

    realized = {t for s, t, k in edges if k == "realizes"}
    used_vars = {t for s, t, k in edges if k == "uses_var"}
    depended_on = {t for s, t, k in edges if k == "depends_on"}
    realizers = {s for s, t, k in edges if k == "realizes"}

    orphan_caps = sum(1 for c in capabilities if c not in realized)
    orphan_vars = sum(1 for v in variables if v not in used_vars)
    orphan_comps = sum(
        1 for c in components if c not in depended_on and c not in realizers
    )

    aggregates = {
        "orphan_capability_rate": _rate(orphan_caps, len(capabilities)),
        "orphan_component_rate": _rate(orphan_comps, len(components)),
        "orphan_var_rate": _rate(orphan_vars, len(variables)),
    }
    return CorpusGraph(nodes=nodes, edges=edge_list, aggregates=aggregates)


def write_corpus_graph(graph: CorpusGraph, repo_root: Path) -> Path:
    out_dir = Path(repo_root) / "verification"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "corpus-graph.json"
    path.write_bytes(graph.to_json_bytes())
    return path


from .cli import main  # noqa: E402

__all__ = ["CorpusGraph", "build_corpus_graph", "write_corpus_graph", "main"]
