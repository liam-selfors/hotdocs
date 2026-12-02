"""Corpus Loader: reads a spec corpus into one in-memory model."""

from __future__ import annotations

import fnmatch
import importlib.util
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

__all__ = ["Doc", "Component", "Corpus", "load_corpus"]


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
    root: Any
    requirements: dict
    interface_cli: Any
    interface_library: Any
    interface_data: dict
    interface_guarantees: dict
    acceptance: dict
    constraints: Any


@dataclass
class Corpus:
    repo_root: Path
    docs: list
    components: dict
    id_index: dict
    glossary_defs: dict
    glossary_files: list
    graph: Any


_TOP_LEVEL = {
    "product": "product",
    "architecture": "architecture",
    "vars": "var",
    "decisions": "decision",
}

_COMPONENT_PATTERNS = [
    (("component.md",), "component-root"),
    (("requirements", "R-*.md"), "component-requirement"),
    (("interface", "cli.md"), "component-interface-cli"),
    (("interface", "library.md"), "component-interface-library"),
    (("interface", "data", "*.md"), "component-interface-data"),
    (("interface", "guarantees", "G-*.md"), "component-interface-guarantee"),
    (("acceptance", "AC-*.md"), "component-acceptance"),
    (("constraints.md",), "component-constraints"),
]

_STEM_ID_TYPES = {
    "component-requirement",
    "component-acceptance",
    "component-interface-guarantee",
}

_INDEXED_TYPES = {"component-root", "product", "architecture", "var", "decision"}

_GLOSSARY_ENTRY = re.compile(r"^- \*\*(.+?)\*\*(.*)$")


def _classify(parts):
    """Return (doc_type, component_name) for a path's parts under specs/."""
    if len(parts) == 2:
        return _TOP_LEVEL.get(parts[0]), None
    if len(parts) < 3 or parts[0] != "components":
        return None, None
    rest = parts[2:]
    for pattern, doc_type in _COMPONENT_PATTERNS:
        if len(pattern) == len(rest) and all(
            fnmatch.fnmatchcase(p, pat) for p, pat in zip(rest, pattern)
        ):
            return doc_type, parts[1]
    return None, None


def _parse_value(raw):
    value = raw.strip()
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1]
        if not inner.strip():
            return []
        return [item.strip() for item in inner.split(",")]
    if value == "true":
        return True
    if value == "false":
        return False
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _parse_text(text):
    """Return (frontmatter, body, has_frontmatter)."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                frontmatter = {}
                for line in lines[1:j]:
                    key, sep, val = line.partition(":")
                    if not sep:
                        continue
                    frontmatter[key.strip()] = _parse_value(val)
                return frontmatter, "\n".join(lines[j + 1:]), True
    return {}, text, False


def _parse_glossary(text, defs):
    current_term = None
    current_lines = []

    def flush():
        if current_term is not None:
            defs[current_term] = "\n".join(current_lines).strip()

    for line in text.splitlines():
        match = _GLOSSARY_ENTRY.match(line)
        if match:
            flush()
            current_term = match.group(1).strip().lower()
            current_lines = [match.group(2).lstrip("—- \t")]
        elif current_term is not None and (not line.strip() or line[:1].isspace()):
            current_lines.append(line)
        else:
            flush()
            current_term = None
            current_lines = []
    flush()


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load_graph_query_engine(repo_root):
    rel = Path("gen") / "graph-query-engine"
    base = repo_root / rel
    if not base.is_dir():
        base = _tool_root() / rel
    package_init = base / "graph_query_engine" / "__init__.py"
    name = "graph_query_engine"
    if package_init.is_file():
        spec = importlib.util.spec_from_file_location(
            name, package_init, submodule_search_locations=[str(package_init.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, base / "graph_query_engine.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _get(obj, name):
    if isinstance(obj, dict):
        return obj[name]
    return getattr(obj, name)


def load_corpus(repo_root: Path) -> Corpus:
    repo_root = Path(repo_root).absolute()
    specs = repo_root / "specs"

    docs = []
    components = {}
    id_index = {}

    for path in sorted(specs.glob("**/*.md")):
        if path.name == "README.md":
            continue
        parts = path.relative_to(specs).parts
        doc_type, comp_name = _classify(parts)
        if doc_type is None:
            continue
        text = path.read_text(encoding="utf-8")
        frontmatter, body, has_fm = _parse_text(text)
        if doc_type in _STEM_ID_TYPES:
            doc_id = path.stem
        else:
            doc_id = frontmatter.get("id")
        doc = Doc(
            path=path,
            rel_path=path.relative_to(repo_root).as_posix(),
            doc_id=doc_id,
            frontmatter=frontmatter,
            body=body,
            doc_type=doc_type,
            component=comp_name,
            has_frontmatter=has_fm,
        )
        docs.append(doc)

        if doc_type in _INDEXED_TYPES:
            id_index[doc_id] = doc

        if comp_name is None:
            continue
        comp = components.get(comp_name)
        if comp is None:
            comp = Component(
                name=comp_name,
                root=None,
                requirements={},
                interface_cli=None,
                interface_library=None,
                interface_data={},
                interface_guarantees={},
                acceptance={},
                constraints=None,
            )
            components[comp_name] = comp
        if doc_type == "component-root":
            comp.root = doc
        elif doc_type == "component-requirement":
            comp.requirements[doc_id] = doc
        elif doc_type == "component-interface-cli":
            comp.interface_cli = doc
        elif doc_type == "component-interface-library":
            comp.interface_library = doc
        elif doc_type == "component-interface-data":
            comp.interface_data[path.stem] = doc
        elif doc_type == "component-interface-guarantee":
            comp.interface_guarantees[doc_id] = doc
        elif doc_type == "component-acceptance":
            comp.acceptance[doc_id] = doc
        else:
            comp.constraints = doc

    glossary_files = sorted(specs.glob("glossary*.md"))
    glossary_defs = {}
    for gpath in glossary_files:
        _parse_glossary(gpath.read_text(encoding="utf-8"), glossary_defs)

    gqe = _load_graph_query_engine(repo_root)
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    _get(gqe, "load_views")(con, repo_root)

    return Corpus(
        repo_root=repo_root,
        docs=docs,
        components=components,
        id_index=id_index,
        glossary_defs=glossary_defs,
        glossary_files=glossary_files,
        graph=con,
    )
