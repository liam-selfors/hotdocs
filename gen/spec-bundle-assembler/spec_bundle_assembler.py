"""Spec Bundle Assembler.

Assembles one component's generation input (``SpecBundle``) and one
acceptance criterion's test-authoring input (``CriterionBundle``) from the
spec corpus at ``repo_root``.
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

import duckdb

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICKED = re.compile(r"`([^`]+)`")
_TARGET_CUT = {"Rationale", "Open questions", "Change log"}
_CORPUS_WIDE = ("specs/glossary.md", "SPEC_GUIDELINES.md")
_USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)
_CHOICES = {"--mode": ("cold", "hint"), "--format": ("json", "text"), "--repo-root": None}


class PreconditionFailure(Exception):
    """Assembly refused; its str is the message the requirement gives."""


class _UnknownComponent(LookupError):
    pass


class _ReadOnlyMapping(Mapping):
    def __getitem__(self, key):
        if key in self.__dataclass_fields__:
            return getattr(self, key)
        raise KeyError(key)

    def __iter__(self):
        return iter(self.__dataclass_fields__)

    def __len__(self):
        return len(self.__dataclass_fields__)


@dataclasses.dataclass
class SpecBundle(_ReadOnlyMapping):
    component_id: str
    spec_bundle_hash: str
    spec: str
    interface: str
    constraints: str
    dependency_interfaces: dict = dataclasses.field(default_factory=dict)
    dependency_context: dict = dataclasses.field(default_factory=dict)
    dependency_usage: dict = dataclasses.field(default_factory=dict)
    vars: dict = dataclasses.field(default_factory=dict)
    glossary: str = ""
    hint_code: dict | None = None
    spec_bundle_parts: dict = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class CriterionBundle(_ReadOnlyMapping):
    component_id: str
    criterion_id: str
    covers: str
    criterion_text: str
    requirement_text: str
    interface: str
    glossary: str
    dependency_interfaces: dict = dataclasses.field(default_factory=dict)
    testing: str = ""
    fixtures: dict = dataclasses.field(default_factory=dict)


# ---------------------------------------------------------------- helpers


def _g(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _body(doc):
    return _g(doc, "body") or ""


def _fm(component):
    return _g(_g(component, "root"), "frontmatter") or {}


def _items(frontmatter, key):
    values = _g(frontmatter, key) or []
    cleaned = (str(v).strip().strip("'\"").strip() for v in values)
    return [v for v in cleaned if v]


def _join(texts):
    return "\n\n".join(t for t in (x.strip() for x in texts) if t)


def _cut(data, drop):
    out = []
    skipping = False
    for line in data.splitlines(keepends=True):
        if line.startswith(b"## "):
            skipping = drop(line[3:].decode("utf-8", "replace").strip())
        if not skipping:
            out.append(line)
    return b"".join(out)


def _drop_target(name):
    return name in _TARGET_CUT


def _drop_dependency(name):
    return name != "Purpose"


def _rel(path, base):
    return path.relative_to(base).as_posix()


def _md_files(directory):
    return sorted(p for p in directory.rglob("*.md") if p.is_file())


def _code_files(directory):
    return sorted(
        p
        for p in directory.rglob("*")
        if p.is_file()
        and not p.name.startswith(".")
        and "__pycache__" not in p.relative_to(directory).parts
    )


def _add(parts, key, path, drop=None):
    if path.is_file():
        data = path.read_bytes()
        parts[key] = _cut(data, drop) if drop else data


def _digest(mode, parts):
    h = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for key in sorted(parts):
        h.update(key.encode("utf-8") + b"\0" + parts[key] + b"\0")
    return "sha256:" + h.hexdigest()


def _code_dir(component, slug):
    source = _g(_fm(component), "source_path")
    return source.rstrip("/") if source else f"gen/{slug}"


# ---------------------------------------------------------------- loading


def _tool_root():
    here = Path(os.path.abspath(__file__))
    return next(p for p in here.parents if p.name == "gen").parent


def _exec_module(name, path, package_dir=None):
    kwargs = {"submodule_search_locations": [str(package_dir)]} if package_dir else {}
    spec = importlib.util.spec_from_file_location(name, path, **kwargs)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _module_file(directory, module):
    package = directory / module / "__init__.py"
    if package.is_file():
        return package
    flat = directory / f"{module}.py"
    return flat if flat.is_file() else None


def _load_path(module, path):
    return _exec_module(module, path, path.parent if path.name == "__init__.py" else None)


def _load_from(directory, module):
    return _load_path(module, _module_file(directory, module))


def _load_dep(root, slug, module):
    directory = root / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    return _load_from(directory, module)


def _adapter(root, prefix, name, unknown):
    module = f"{prefix}_{name.replace('-', '_')}"
    rel = f"gen/{prefix}-{name}/{module}.py"
    path = root / rel
    if not path.is_file():
        path = _tool_root() / rel
        if not path.is_file():
            raise PreconditionFailure(f"{unknown}: {name}")
    return name, rel, path.read_bytes(), _exec_module(module, path)


# ---------------------------------------------------------------- usage cards


def _card_header(module, shown):
    return f"Importable as: `{module}` (module path `{shown}`)."


def _card(mod, module, shown):
    lines = [_card_header(module, shown)]
    own = mod.__name__
    for name in sorted(mod.__dict__):
        obj = mod.__dict__[name]
        origin = getattr(obj, "__module__", None) or ""
        if (
            name.startswith("_")
            or not (inspect.isfunction(obj) or inspect.isclass(obj))
            or not (origin == own or origin.startswith(own + "."))
        ):
            continue
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            continue
        doc = (obj.__doc__ or "").strip().splitlines()
        lines.append(f"- `{name}{signature}`" + (f" -- {doc[0].strip()}" if doc else ""))
    return "\n".join(lines)


def _upstream_card(base, name, slug):
    module = f"{name.replace('-', '_')}__{slug.replace('-', '_')}"
    shown = f"gen/{name}--{slug}/"
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        return _card(_load_from(base / "gen" / slug, slug.replace("-", "_")), module, shown)
    except Exception:
        return _card_header(module, shown)
    finally:
        sys.dont_write_bytecode = saved


# ---------------------------------------------------------------- preconditions


def _closure(components, slug):
    seen, todo = [], [slug]
    while todo:
        current = todo.pop()
        if current not in seen:
            seen.append(current)
            todo += [
                d.removeprefix("comp-")
                for d in _items(_fm(components.get(current)), "depends_on")
                if ":" not in d
            ]
    return seen


def _check_lint(linter, root, components, slug):
    prefixes = tuple(f"specs/components/{s}/" for s in _closure(components, slug))
    prefixes += ("specs/architecture/",)
    report = linter.lint(None, root)
    blocking = []
    for finding in _g(report, "findings"):
        file = _g(finding, "file")
        if _g(finding, "severity") == "fail" and (
            not file or file in _CORPUS_WIDE or str(file).startswith(prefixes)
        ):
            blocking.append(finding)
    if blocking:
        first = blocking[0]
        message = (
            f"corpus is not lint-clean: {_g(first, 'file')}:{_g(first, 'line')}: "
            f"{_g(first, 'rule_id')}: {_g(first, 'message')}"
        )
        if len(blocking) > 1:
            message += f" (and {len(blocking) - 1} more)"
        raise PreconditionFailure(message)


def _resolve_upstreams(root, linter, depends_on):
    qualified = [d for d in depends_on if ":" in d]
    if not qualified:
        return {}
    uplink = _load_dep(root, "upstream-linker", "upstream_linker")
    try:
        resolved = uplink.resolve(root)
    except Exception as exc:
        raise PreconditionFailure(str(exc)) from exc
    corpora, found = {}, {}
    for qid in qualified:
        name, comp_id = qid.split(":", 1)
        slug = comp_id.removeprefix("comp-")
        entry = _g(resolved, name)
        if entry is None:
            raise PreconditionFailure(f"{qid}: hotdocs.toml declares no upstream {name}")
        base = Path(_g(entry, "root"))
        if not (base / "specs" / "components" / slug / "component.md").is_file():
            raise PreconditionFailure(f"{qid}: upstream {name} has no component comp-{slug}")
        if name not in corpora:
            corpora[name] = linter.load_corpus(base)
        found[qid] = (name, slug, base, corpora[name])
    return found


# ---------------------------------------------------------------- assembly state


def _interface_docs(component, home):
    docs = [_body(_g(component, "interface_cli")), _body(_g(component, "interface_library"))]
    data = _g(component, "interface_data")
    docs += [_body(data[k]) for k in sorted(data)]
    guarantees = _g(component, "interface_guarantees")
    docs += [_body(guarantees[k]) for k in sorted(guarantees)]
    docs += [p.read_text(encoding="utf-8").strip() for p in sorted((home / "interface" / "assets").glob("*.md"))]
    return docs


def _owners(corpus):
    owners = {}
    for slug, component in _g(corpus, "components").items():
        for stem, doc in _g(component, "interface_data").items():
            owners.setdefault(stem, []).append((f"comp-{slug}", doc))
    return owners


class _Assembly:
    def __init__(self, component_id, repo_root):
        self.root = Path(repo_root)
        linter = _load_dep(self.root, "spec-linter", "spec_linter")
        gqe = _load_dep(self.root, "graph-query-engine", "graph_query_engine")
        self.corpus = linter.load_corpus(self.root)
        components = _g(self.corpus, "components")
        self.slug = component_id.removeprefix("comp-")
        if self.slug not in components:
            raise _UnknownComponent(component_id)
        _check_lint(linter, self.root, components, self.slug)
        self.component = components[self.slug]
        self.fm = _fm(self.component)
        self.home = self.root / "specs" / "components" / self.slug
        self.depends_on = _items(self.fm, "depends_on")
        self.upstreams = _resolve_upstreams(self.root, linter, self.depends_on)
        self.graph = duckdb.connect()
        gqe.load_views(self.graph, self.root)
        kinds = sorted({i.split(":", 1)[0].strip() for i in _items(self.fm, "assets")})
        self.kinds = [_adapter(self.root, "kind", k, "unknown asset kind") for k in kinds]
        drivers = sorted(set(_items(self.fm, "drivers")))
        self.drivers = [_adapter(self.root, "driver", d, "unknown test driver") for d in drivers]

    def _required(self, path, label):
        target = self.root / path
        if not target.is_file():
            raise PreconditionFailure(f"{label}: {path} does not exist")
        return target

    def implements(self):
        found = []
        for line in _body(_g(self.component, "interface_library")).splitlines():
            if line.startswith("Implements:"):
                found += [(p, self._required(p, "Implements")) for p in _BACKTICKED.findall(line)]
        return found

    def interface(self, implements):
        return _join(_interface_docs(self.component, self.home)) + "".join(
            f"\n\n## Implements: {path}\n\n{p.read_text(encoding='utf-8')}" for path, p in implements
        )

    def glossary(self):
        path = self.root / "specs" / "glossary.md"
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    def fixtures(self):
        directory = self.home / "acceptance" / "fixtures"
        return sorted(p for p in directory.glob("*.py") if p.is_file())

    def dependency(self, dep_id):
        """Return (interface text, hash entries) for one dependency."""
        if ":" in dep_id:
            name, slug, base, corpus = self.upstreams[dep_id]
            prefix = f"upstream/{name}/"
        else:
            slug, base, corpus, prefix = dep_id.removeprefix("comp-"), self.root, self.corpus, ""
        component = _g(corpus, "components")[slug]
        code = f"gen/{slug}" if prefix else _code_dir(component, slug)
        home = base / "specs" / "components" / slug
        docs = _interface_docs(component, home)
        names = sorted(set(_IDENT.findall(_join(docs))) - set(_g(component, "interface_data")))
        owners = _owners(corpus)
        entries = [(prefix + f"specs/components/{slug}/component.md", home / "component.md", _drop_dependency, False)]
        entries += [(prefix + _rel(p, base), p, None, False) for p in _md_files(home / "interface")]
        for type_name in names:
            found = owners.get(type_name, [])
            if len(found) == 1:
                owner, doc = found[0]
                docs.append(f"## Type: {type_name} (owned by {owner})\n\n{_body(doc)}")
                rel = _g(doc, "rel_path")
                entries.append((prefix + rel, base / rel, None, False))
        code_dir = base / code
        entries += [(prefix + _rel(p, base), p, None, True) for p in _code_files(code_dir)]
        return _join(docs), entries

    def purpose(self, dep_id):
        if ":" in dep_id:
            _, slug, _, corpus = self.upstreams[dep_id]
            con, cid = _g(corpus, "graph"), f"comp-{slug}"
        else:
            con, cid = self.graph, dep_id
        rows = con.execute(
            "SELECT purpose FROM component_context WHERE component_id = ?", [cid]
        ).fetchall()
        return (rows[0][0] or "").strip() if rows else ""

    def usage(self, dep_id):
        if ":" in dep_id:
            name, slug, base, _ = self.upstreams[dep_id]
            return _upstream_card(base, name, slug)
        slug = dep_id.removeprefix("comp-")
        code = _code_dir(_g(self.corpus, "components")[slug], slug)
        directory = self.root / code
        if not directory.is_dir() and code == f"gen/{slug}":
            directory = _tool_root() / code
        module = slug.replace("-", "_")
        path = _module_file(directory, module)
        if path is None:
            return ""
        return _card(_load_path(module, path), module, code + "/")


# ---------------------------------------------------------------- entry points


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    a = _Assembly(component_id, repo_root)
    root, home = a.root, a.home
    spec_parts, code_parts = {}, {}

    _add(spec_parts, _rel(home / "component.md", root), home / "component.md", _drop_target)
    _add(spec_parts, _rel(home / "constraints.md", root), home / "constraints.md")
    for sub in ("requirements", "interface", "acceptance"):
        for p in _md_files(home / sub):
            _add(spec_parts, _rel(p, root), p)
    for p in a.fixtures():
        _add(spec_parts, _rel(p, root), p)

    implements = a.implements()
    for path, p in implements:
        _add(spec_parts, path, p)
    for _, rel, data, _ in a.kinds + a.drivers:
        spec_parts[rel] = data

    body = _cut(_body(a.component["root"] if isinstance(a.component, dict) else _g(a.component, "root")).encode("utf-8"), _drop_target).decode("utf-8")
    requirements = _g(a.component, "requirements")
    spec = _join([body] + [_body(d) for d in sorted(requirements.values(), key=lambda d: _g(d, "rel_path"))])

    interface = a.interface(implements) + "".join(
        f"\n\n## Asset kind: {kind}\n\n{_g(module.guidance(), 'generator').strip()}"
        for kind, _, _, module in a.kinds
    )

    dependency_interfaces, dependency_context, dependency_usage = {}, {}, {}
    for dep in a.depends_on:
        text, entries = a.dependency(dep)
        dependency_interfaces[dep] = text
        dependency_context[dep] = a.purpose(dep)
        dependency_usage[dep] = a.usage(dep)
        for key, path, drop, is_code in entries:
            _add(code_parts if is_code else spec_parts, key, path, drop)

    var_bodies = {}
    index = _g(a.corpus, "id_index")
    for var in _items(a.fm, "uses_var"):
        doc = index[var]
        var_bodies[var] = _body(doc).strip()
        rel = _g(doc, "rel_path")
        _add(spec_parts, rel, root / rel)

    _add(spec_parts, "specs/glossary.md", root / "specs" / "glossary.md")

    hint_code = None
    if mode == "hint":
        gen_dir = root / "gen" / a.slug
        hint_code = {}
        for p in _code_files(gen_dir):
            hint_code[_rel(p, gen_dir)] = p.read_text(encoding="utf-8", errors="replace")
            _add(spec_parts, _rel(p, root), p)

    spec_only = {k: v for k, v in spec_parts.items() if k not in code_parts}
    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_digest(mode, {**spec_only, **code_parts}),
        spec=spec,
        interface=interface,
        constraints=_body(_g(a.component, "constraints")).strip(),
        dependency_interfaces=dependency_interfaces,
        dependency_context=dependency_context,
        dependency_usage=dependency_usage,
        vars=var_bodies,
        glossary=a.glossary(),
        hint_code=hint_code,
        spec_bundle_parts={"spec": _digest(mode, spec_only), "dependency_code": _digest(mode, code_parts)},
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    a = _Assembly(component_id, repo_root)
    criterion = _g(a.component, "acceptance")[criterion_id]
    rows = a.graph.execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' ORDER BY target_id",
        [criterion_id],
    ).fetchall()
    covers = rows[0][0] if rows else ""
    requirement = _g(a.component, "requirements").get(covers)

    dependency_interfaces = {}
    for dep in a.depends_on + _items(a.fm, "context_interfaces"):
        dependency_interfaces[dep] = a.dependency(dep)[0]

    testing_path = a.home / "testing.md"
    text = testing_path.read_text(encoding="utf-8") if testing_path.is_file() else ""
    first = text.split("\n", 1)[0]
    uses = _BACKTICKED.findall(first) if first.startswith("Uses:") else []
    testing = text + "".join(
        f"\n## Uses: {p}\n\n{a._required(p, 'Uses').read_text(encoding='utf-8')}" for p in uses
    )
    testing += "".join(
        f"\n## Asset kind: {kind}\n\n{_g(module.guidance(), 'test_author').strip()}"
        for kind, _, _, module in a.kinds
    )
    testing += "".join(
        f"\n## Test driver: {name}\n\n{_g(module.guidance(), 'test_author').strip()}"
        for name, _, _, module in a.drivers
    )
    fixtures = {p.stem: p.read_text(encoding="utf-8") for p in a.fixtures()}
    testing += "".join(
        f"\n## Fixture: hotdocs_fixtures.{name}\n\nImport it; never copy it.\n\n{source}"
        for name, source in fixtures.items()
    )

    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=_body(criterion).strip(),
        requirement_text=_body(requirement).strip(),
        interface=a.interface(a.implements()),
        glossary=a.glossary(),
        dependency_interfaces=dependency_interfaces,
        testing=testing,
        fixtures=fixtures,
    )


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    options = {"--mode": "cold", "--format": "text", "--repo-root": "."}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        flag, eq, value = token.partition("=")
        if flag in options:
            if not eq:
                i += 1
                if i == len(args):
                    return _usage_error(f"{flag} needs a value")
                value = args[i]
            choices = _CHOICES[flag]
            if choices and value not in choices:
                return _usage_error(f"{flag} must be one of {', '.join(choices)}")
            options[flag] = value
        elif token.startswith("-") or positional:
            return _usage_error(f"unknown argument {token}")
        else:
            positional.append(token)
        i += 1
    if not positional:
        return _usage_error("missing <component-id>")
    try:
        bundle = assemble(positional[0], Path(options["--repo-root"]), options["--mode"])
    except _UnknownComponent:
        return _usage_error(f"unknown component id {positional[0]}")
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if options["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle), indent=2, ensure_ascii=False))
    else:
        print(f"component: {bundle.component_id}")
        print(f"mode: {options['--mode']}")
        print(f"spec_bundle_hash: {bundle.spec_bundle_hash}")
        print(f"dependencies: {len(bundle.dependency_interfaces)}")
    return 0
