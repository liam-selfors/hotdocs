"""Corpus Loader: reads a spec corpus into one in-memory model."""

from __future__ import annotations

import importlib.util
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb


@dataclass
class Doc:
    path: Path
    rel_path: str
    doc_id: Any
    frontmatter: dict
    body: str
    doc_type: str
    component: Any = None
    has_frontmatter: bool = False


@dataclass
class Component:
    name: str
    root: Any = None
    requirements: dict = field(default_factory=dict)
    interface_cli: Any = None
    interface_library: Any = None
    interface_data: dict = field(default_factory=dict)
    interface_guarantees: dict = field(default_factory=dict)
    acceptance: dict = field(default_factory=dict)
    constraints: Any = None


@dataclass
class Corpus:
    repo_root: Path
    docs: list
    components: dict
    id_index: dict
    glossary_defs: dict
    glossary_files: list
    graph: Any


_TOP_LEVEL_TYPES = {
    "product": "product",
    "architecture": "architecture",
    "vars": "var",
    "decisions": "decision",
}

_STEM_ID_TYPES = {
    "component-requirement",
    "component-acceptance",
    "component-interface-guarantee",
}

_GLOSSARY_ENTRY = re.compile(r"^-\s+\*\*(.+?)\*\*(.*)$")


def _classify(parts: tuple) -> Any:
    """Return the doc_type for a path's parts relative to specs/, or None."""
    if len(parts) == 2 and parts[0] in _TOP_LEVEL_TYPES:
        return _TOP_LEVEL_TYPES[parts[0]]
    if len(parts) < 3 or parts[0] != "components":
        return None
    rest = parts[2:]
    name = rest[-1]
    if rest == ("component.md",):
        return "component-root"
    if rest == ("constraints.md",):
        return "component-constraints"
    if len(rest) == 2 and rest[0] == "requirements" and name.startswith("R-"):
        return "component-requirement"
    if len(rest) == 2 and rest[0] == "acceptance" and name.startswith("AC-"):
        return "component-acceptance"
    if rest == ("interface", "cli.md"):
        return "component-interface-cli"
    if rest == ("interface", "library.md"):
        return "component-interface-library"
    if len(rest) == 3 and rest[:2] == ("interface", "data"):
        return "component-interface-data"
    if len(rest) == 3 and rest[:2] == ("interface", "guarantees") and name.startswith("G-"):
        return "component-interface-guarantee"
    return None


def _parse_value(value: str) -> Any:
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [item.strip() for item in inner.split(",")]
    if value == "true":
        return True
    if value == "false":
        return False
    return value.strip("\"'")


def _split_frontmatter(text: str) -> tuple:
    """Return (frontmatter, body, has_frontmatter)."""
    lines = text.splitlines()
    if lines and lines[0] == "---":
        for j in range(1, len(lines)):
            if lines[j] == "---":
                frontmatter = {}
                for line in lines[1:j]:
                    if ":" not in line:
                        continue
                    key, _, value = line.partition(":")
                    frontmatter[key.strip()] = _parse_value(value.strip())
                return frontmatter, "\n".join(lines[j + 1:]), True
    return {}, text, False


def _parse_glossary(text: str, defs: dict) -> None:
    term = None
    chunk: list = []

    def flush() -> None:
        if term is not None:
            defs[term] = "\n".join(chunk).strip()

    for line in text.splitlines():
        match = _GLOSSARY_ENTRY.match(line)
        if match:
            flush()
            term = match.group(1).strip().lower()
            chunk = [match.group(2).lstrip("—- \t")]
        elif term is not None and (not line.strip() or line[0].isspace()):
            chunk.append(line)
        else:
            flush()
            term = None
            chunk = []
    flush()


def _tool_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _load_graph_query_engine(repo_root: Path):
    module_dir = Path(repo_root) / "gen" / "graph-query-engine"
    if not module_dir.is_dir():
        module_dir = _tool_root() / "gen" / "graph-query-engine"
    module_file = module_dir / "graph_query_engine.py"
    spec = importlib.util.spec_from_file_location("graph_query_engine", module_file)
    module = importlib.util.module_from_spec(spec)
    sys.modules["graph_query_engine"] = module
    spec.loader.exec_module(module)
    return module


def load_corpus(repo_root: Path) -> Corpus:
    root = Path(repo_root)
    specs = root / "specs"

    docs: list = []
    components: dict = {}
    id_index: dict = {}

    for path in sorted(specs.rglob("*.md")):
        parts = path.relative_to(specs).parts
        if path.name == "README.md":
            continue
        doc_type = _classify(parts)
        if doc_type is None:
            continue
        text = path.read_text(encoding="utf-8")
        frontmatter, body, has_frontmatter = _split_frontmatter(text)
        if doc_type in _STEM_ID_TYPES:
            doc_id = path.stem
        else:
            doc_id = frontmatter.get("id")
        component_name = parts[1] if parts[0] == "components" else None
        doc = Doc(
            path=path.absolute(),
            rel_path=path.relative_to(root).as_posix(),
            doc_id=doc_id,
            frontmatter=frontmatter,
            body=body,
            doc_type=doc_type,
            component=component_name,
            has_frontmatter=has_frontmatter,
        )
        docs.append(doc)

        if component_name is None:
            id_index[doc_id] = doc
            continue

        comp = components.get(component_name)
        if comp is None:
            comp = Component(name=component_name)
            components[component_name] = comp

        if doc_type == "component-root":
            comp.root = doc
            id_index[doc_id] = doc
        elif doc_type == "component-requirement":
            comp.requirements[doc_id] = doc
        elif doc_type == "component-acceptance":
            comp.acceptance[doc_id] = doc
        elif doc_type == "component-interface-guarantee":
            comp.interface_guarantees[doc_id] = doc
        elif doc_type == "component-interface-data":
            comp.interface_data[path.stem] = doc
        elif doc_type == "component-interface-cli":
            comp.interface_cli = doc
        elif doc_type == "component-interface-library":
            comp.interface_library = doc
        else:
            comp.constraints = doc

    glossary_files = [p.absolute() for p in sorted(specs.glob("glossary*.md"))]
    glossary_defs: dict = {}
    for gpath in glossary_files:
        _parse_glossary(gpath.read_text(encoding="utf-8"), glossary_defs)

    engine = _load_graph_query_engine(root)
    graph = duckdb.connect()
    engine.load_views(graph, root)

    return Corpus(
        repo_root=root,
        docs=docs,
        components=components,
        id_index=id_index,
        glossary_defs=glossary_defs,
        glossary_files=glossary_files,
        graph=graph,
    )
