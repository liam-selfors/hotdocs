"""Corpus Graph Builder: builds verification/corpus-graph.json."""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

__all__ = ["CorpusGraph", "build_corpus_graph", "write_corpus_graph", "main"]

_SIZE_CAP = 4000
_EDGE_KINDS = ("depends_on", "realizes", "uses_var")
_NODE_KINDS = ("capability", "component", "var")
_GQE_MODULE = "graph_query_engine"
_GQE_DIR = Path("gen") / "graph-query-engine"


@dataclass
class CorpusGraph:
    nodes: dict = field(default_factory=dict)
    edges: list = field(default_factory=list)
    aggregates: dict = field(default_factory=dict)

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
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent


def _load_graph_query_engine(repo_root: Path):
    base = Path(repo_root) / _GQE_DIR
    if not base.is_dir():
        base = _tool_root() / _GQE_DIR
    spec = importlib.util.spec_from_file_location(
        _GQE_MODULE, base / "graph_query_engine.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[_GQE_MODULE] = module
    spec.loader.exec_module(module)
    return module


def _rate(count: int, total: int) -> float:
    return count / total if total else 0.0


def _size_status(word_count) -> str:
    if word_count is None:
        return "unknown"
    return "ok" if word_count <= _SIZE_CAP else "over"


def _read_manifest(repo_root: Path, slug: str):
    path = repo_root / "verification" / slug / ".provenance.json"
    if not path.is_file():
        return None, None
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    verification = data.get("verification_report")
    provenance = {k: v for k, v in data.items() if k != "verification_report"}
    return verification, provenance


def _read_overrides(repo_root: Path, slug: str) -> list:
    path = repo_root / "gen" / slug / ".overrides.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_bytes().decode("utf-8"))
    return data if isinstance(data, list) else []


def _read_documents(repo_root: Path, slug: str) -> dict:
    base = repo_root / "specs" / "components" / slug
    docs = {}
    for path in base.rglob("*.md"):
        if path.is_file():
            docs[path.relative_to(base).as_posix()] = path.read_bytes().decode("utf-8")
    return {k: docs[k] for k in sorted(docs)}


def build_corpus_graph(repo_root: Path) -> CorpusGraph:
    repo_root = Path(repo_root)
    gqe = _load_graph_query_engine(repo_root)
    con = duckdb.connect()
    try:
        gqe.load_views(con, repo_root)

        node_rows = con.execute(
            "SELECT DISTINCT id, kind FROM nodes "
            "WHERE kind IN ('capability', 'component', 'var') ORDER BY id"
        ).fetchall()

        edge_rows = con.execute(
            "SELECT DISTINCT source_id, target_id, edge_type FROM edges "
            "WHERE edge_type IN ('depends_on', 'realizes', 'uses_var')"
        ).fetchall()

        size_rows = con.execute(
            "SELECT component_id, word_count FROM component_size"
        ).fetchall()

        cur = con.execute("SELECT * FROM component_docs")
        columns = [d[0] for d in cur.description]
        doc_rows = cur.fetchall()
    finally:
        con.close()

    sizes = {str(cid): wc for cid, wc in size_rows}
    frontmatter = {}
    for row in doc_rows:
        record = dict(zip(columns, row))
        frontmatter[record.get("id")] = record

    edges = sorted(
        (
            {"from": str(s), "to": str(t), "kind": str(k)}
            for s, t, k in edge_rows
        ),
        key=lambda e: (e["from"], e["to"], e["kind"]),
    )

    nodes: dict = {}
    capabilities: list = []
    components: list = []
    vars_: list = []
    for node_id, kind in node_rows:
        node_id = str(node_id)
        if kind == "component":
            components.append(node_id)
            slug = node_id.removeprefix("comp-")
            fm = frontmatter.get(node_id, {})
            verification, provenance = _read_manifest(repo_root, slug)
            nodes[node_id] = {
                "type": "component",
                "verification": verification,
                "provenance": provenance,
                "size_status": _size_status(sizes.get(slug)),
                "sealed": bool(fm.get("sealed")),
                "pinned_overrides": _read_overrides(repo_root, slug),
                "owners": [str(o) for o in (fm.get("owners") or [])],
                "documents": _read_documents(repo_root, slug),
            }
        elif kind == "capability":
            capabilities.append(node_id)
            nodes[node_id] = {"type": "capability"}
        else:
            vars_.append(node_id)
            nodes[node_id] = {"type": "var"}

    realized = {e["to"] for e in edges if e["kind"] == "realizes"}
    used_vars = {e["to"] for e in edges if e["kind"] == "uses_var"}
    depended_on = {e["to"] for e in edges if e["kind"] == "depends_on"}
    realizers = {e["from"] for e in edges if e["kind"] == "realizes"}

    orphan_caps = sum(1 for c in capabilities if c not in realized)
    orphan_vars = sum(1 for v in vars_ if v not in used_vars)
    orphan_comps = sum(
        1 for c in components if c not in depended_on and c not in realizers
    )

    aggregates = {
        "orphan_capability_rate": _rate(orphan_caps, len(capabilities)),
        "orphan_component_rate": _rate(orphan_comps, len(components)),
        "orphan_var_rate": _rate(orphan_vars, len(vars_)),
    }

    return CorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


def write_corpus_graph(graph: CorpusGraph, repo_root: Path) -> Path:
    out_dir = Path(repo_root) / "verification"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "corpus-graph.json"
    path.write_bytes(graph.to_json_bytes())
    return path


from .cli import main  # noqa: E402
