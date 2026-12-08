"""Corpus Graph Builder: builds verification/corpus-graph.json."""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

_KINDS_NODE = ("component", "capability", "var")
_KINDS_EDGE = ("depends_on", "realizes", "uses_var")
_SIZE_CAP = 4000
_DEP_SLUG = "graph-query-engine"
_DEP_MODULE = "graph_query_engine"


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
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _load_graph_query_engine(repo_root: Path):
    dep_dir = Path(repo_root) / "gen" / _DEP_SLUG
    if not dep_dir.is_dir():
        dep_dir = _tool_root() / "gen" / _DEP_SLUG
    path = dep_dir / f"{_DEP_MODULE}.py"
    spec = importlib.util.spec_from_file_location(_DEP_MODULE, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[_DEP_MODULE] = module
    spec.loader.exec_module(module)
    return module


def _open_views(repo_root: Path):
    gqe = _load_graph_query_engine(repo_root)
    con = duckdb.connect(":memory:")
    try:
        con.execute("INSTALL yaml FROM community")
    except Exception:
        pass
    con.execute("LOAD yaml")
    gqe.load_views(con, Path(repo_root))
    return con


def _frontmatter(text: str) -> dict:
    lines = text.splitlines()
    result: dict = {}
    if not lines or lines[0].strip() != "---":
        return result
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        result[key.strip()] = value.strip()
    return result


def _flow_list(value: str) -> list:
    inner = value.strip()[1:-1].strip()
    if not inner:
        return []
    return [item.strip().strip("\"'") for item in inner.split(",")]


def _documents(comp_dir: Path) -> dict:
    docs = {}
    for path in comp_dir.rglob("*.md"):
        if path.is_file():
            docs[path.relative_to(comp_dir).as_posix()] = path.read_text(encoding="utf-8")
    return {key: docs[key] for key in sorted(docs)}


def _manifest(repo_root: Path, slug: str):
    path = repo_root / "verification" / slug / ".provenance.json"
    if not path.is_file():
        return None, None
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    verification = data.get("verification_report")
    provenance = {k: v for k, v in data.items() if k != "verification_report"}
    return verification, provenance


def _overrides(repo_root: Path, slug: str) -> list:
    path = repo_root / "gen" / slug / ".overrides.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    return []


def _size_status(word_count) -> str:
    if word_count is None:
        return "unknown"
    if word_count <= _SIZE_CAP:
        return "ok"
    return "over"


def _rate(count: int, total: int) -> float:
    if total == 0:
        return 0.0
    return count / total


def build_corpus_graph(repo_root: Path) -> CorpusGraph:
    repo_root = Path(repo_root)
    con = _open_views(repo_root)
    try:
        node_rows = con.execute(
            "SELECT id, kind FROM nodes WHERE kind IN ('component', 'capability', 'var')"
        ).fetchall()
        edge_rows = con.execute(
            "SELECT source_id, target_id, edge_type FROM edges "
            "WHERE edge_type IN ('depends_on', 'realizes', 'uses_var')"
        ).fetchall()
        size_rows = con.execute(
            "SELECT component_id, word_count FROM component_size"
        ).fetchall()
    finally:
        con.close()

    sizes = {str(cid): (None if wc is None else int(wc)) for cid, wc in size_rows}

    edges = sorted(
        {(str(s), str(t), str(k)) for s, t, k in edge_rows},
        key=lambda e: (e[0], e[1], e[2]),
    )
    edge_dicts = [{"from": s, "to": t, "kind": k} for s, t, k in edges]

    kinds = {str(node_id): str(kind) for node_id, kind in node_rows}
    nodes: dict = {}
    for node_id in sorted(kinds):
        kind = kinds[node_id]
        if kind != "component":
            nodes[node_id] = {"type": kind}
            continue
        slug = node_id[len("comp-"):] if node_id.startswith("comp-") else node_id
        comp_dir = repo_root / "specs" / "components" / slug
        documents = _documents(comp_dir)
        front = _frontmatter(documents.get("component.md", ""))
        owners = _flow_list(front["owners"]) if "owners" in front else []
        sealed = front.get("sealed", "false") == "true"
        verification, provenance = _manifest(repo_root, slug)
        nodes[node_id] = {
            "type": "component",
            "verification": verification,
            "provenance": provenance,
            "size_status": _size_status(sizes.get(slug)),
            "sealed": sealed,
            "pinned_overrides": _overrides(repo_root, slug),
            "owners": owners,
            "documents": documents,
        }

    capabilities = [n for n, k in kinds.items() if k == "capability"]
    variables = [n for n, k in kinds.items() if k == "var"]
    components = [n for n, k in kinds.items() if k == "component"]

    realized = {t for s, t, k in edges if k == "realizes"}
    used = {t for s, t, k in edges if k == "uses_var"}
    depended = {t for s, t, k in edges if k == "depends_on"}
    realizing = {s for s, t, k in edges if k == "realizes"}

    orphan_caps = sum(1 for c in capabilities if c not in realized)
    orphan_vars = sum(1 for v in variables if v not in used)
    orphan_comps = sum(
        1 for c in components if c not in depended and c not in realizing
    )

    aggregates = {
        "orphan_capability_rate": _rate(orphan_caps, len(capabilities)),
        "orphan_component_rate": _rate(orphan_comps, len(components)),
        "orphan_var_rate": _rate(orphan_vars, len(variables)),
    }
    return CorpusGraph(nodes=nodes, edges=edge_dicts, aggregates=aggregates)


def write_corpus_graph(graph: CorpusGraph, repo_root: Path) -> Path:
    out_dir = Path(repo_root) / "verification"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "corpus-graph.json"
    out_path.write_bytes(graph.to_json_bytes())
    return out_path


from .cli import main  # noqa: E402

__all__ = ["CorpusGraph", "build_corpus_graph", "write_corpus_graph", "main"]
