"""Spec Bundle Assembler: assembles one component's generation input."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICKED = re.compile(r"`([^`]+)`")
_TARGET_DROPPED = ("Rationale", "Open questions", "Change log")


class PreconditionFailure(Exception):
    """Assembly refused: the corpus does not meet a precondition."""


class _UnknownComponent(ValueError):
    pass


class _MappingView(Mapping):
    def _names(self):
        return [f.name for f in dataclasses.fields(self)]

    def __getitem__(self, key):
        if key in self._names():
            return getattr(self, key)
        raise KeyError(key)

    def __iter__(self):
        return iter(self._names())

    def __len__(self):
        return len(self._names())


@dataclass
class SpecBundle(_MappingView):
    component_id: str
    spec_bundle_hash: str
    spec: str
    interface: str
    constraints: str
    dependency_interfaces: dict = field(default_factory=dict)
    dependency_context: dict = field(default_factory=dict)
    dependency_usage: dict = field(default_factory=dict)
    vars: dict = field(default_factory=dict)
    glossary: str = ""
    hint_code: dict | None = None
    spec_bundle_parts: dict = field(default_factory=dict)


@dataclass
class CriterionBundle(_MappingView):
    component_id: str
    criterion_id: str
    covers: str
    criterion_text: str
    requirement_text: str
    interface: str
    glossary: str
    dependency_interfaces: dict = field(default_factory=dict)
    testing: str = ""


# ---------------------------------------------------------------- helpers


def _get(obj, name, default=None):
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _resolve(repo_root, rel):
    local = repo_root / rel
    return local if local.exists() else _tool_root() / rel


def _load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _module_file(directory, name):
    for candidate in (directory / name / "__init__.py", directory / f"{name}.py"):
        if candidate.is_file():
            return candidate
    return None


def _load_dependency(slug, repo_root):
    name = slug.replace("-", "_")
    return _load_file(name, _module_file(_resolve(repo_root, f"gen/{slug}"), name))


def _views(repo_root):
    engine = _load_dependency("graph-query-engine", repo_root)
    con = duckdb.connect()
    engine.load_views(con, repo_root)
    return con


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _components(corpus):
    return _get(corpus, "components") or {}


def _frontmatter(component):
    return _get(_get(component, "root"), "frontmatter") or {}


def _items(component, key):
    values = _get(_frontmatter(component), key) or []
    return [str(v).strip() for v in values if str(v).strip()]


def _body(doc):
    return "" if doc is None else (_get(doc, "body") or "")


def _join(texts):
    return "\n\n".join(t.strip() for t in texts if t.strip())


def _read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _rel(repo_root, path):
    return path.relative_to(repo_root).as_posix()


def _cut(text, dropped):
    out, skipping = [], False
    for line in text.splitlines(keepends=True):
        if line.startswith("## "):
            skipping = dropped(line[3:].strip())
        if not skipping:
            out.append(line)
    return "".join(out)


def _cutter(dropped):
    return lambda data: _cut(data.decode("utf-8"), dropped).encode("utf-8")


def _add(files, rel, path, transform=lambda data: data):
    if path.is_file():
        files[rel] = transform(path.read_bytes())


def _add_md_tree(files, repo_root, directory):
    for path in sorted(directory.rglob("*.md")):
        _add(files, _rel(repo_root, path), path)


def _code_files(directory):
    return [
        p
        for p in sorted(directory.rglob("*"))
        if p.is_file()
        and not p.name.startswith(".")
        and "__pycache__" not in p.relative_to(directory).parts
    ]


def _digest(mode, files):
    h = hashlib.sha256()
    h.update(mode.encode("utf-8") + b"\0")
    for rel in sorted(files):
        h.update(rel.encode("utf-8") + b"\0" + files[rel] + b"\0")
    return "sha256:" + h.hexdigest()


# ---------------------------------------------------------------- corpus


def _target(corpus, component_id):
    component = _get(_components(corpus), _slug(component_id))
    if component is None:
        raise _UnknownComponent(f"unknown component id: {component_id}")
    return component


def _in_scope(file, prefixes):
    return (
        not file
        or file in ("specs/glossary.md", "SPEC_GUIDELINES.md")
        or str(file).startswith(prefixes)
    )


def _require_lint_clean(linter, corpus, component_id, repo_root):
    components = _components(corpus)
    slugs, queue = set(), [component_id]
    while queue:
        slug = _slug(queue.pop())
        if slug in slugs:
            continue
        slugs.add(slug)
        queue.extend(_items(_get(components, slug), "depends_on"))
    prefixes = tuple(f"specs/components/{s}/" for s in sorted(slugs)) + ("specs/architecture/",)
    report = linter.lint(None, repo_root)
    blocking = [
        f
        for f in (_get(report, "findings") or [])
        if _get(f, "severity") == "fail" and _in_scope(_get(f, "file"), prefixes)
    ]
    if blocking:
        first = blocking[0]
        message = (
            f"corpus is not lint-clean: {_get(first, 'file')}:{_get(first, 'line')}: "
            f"{_get(first, 'rule_id')}: {_get(first, 'message')}"
        )
        if len(blocking) > 1:
            message += f" (and {len(blocking) - 1} more)"
        raise PreconditionFailure(message)


def _interface_text(repo_root, slug, component):
    docs = [_get(component, "interface_cli"), _get(component, "interface_library")]
    for key in ("interface_data", "interface_guarantees"):
        group = _get(component, key) or {}
        docs.extend(group[k] for k in sorted(group))
    assets = sorted((repo_root / "specs" / "components" / slug / "interface" / "assets").glob("*.md"))
    return _join([_body(d) for d in docs] + [p.read_text(encoding="utf-8") for p in assets])


def _implements(repo_root, component):
    paths = []
    for line in _body(_get(component, "interface_library")).splitlines():
        if line.startswith("Implements:"):
            paths.extend(_BACKTICKED.findall(line))
    docs = []
    for path in paths:
        file = repo_root / path
        if not file.is_file():
            raise PreconditionFailure(f"Implements: {path} does not exist")
        docs.append((path, file.read_text(encoding="utf-8")))
    return docs


def _dependency_entry(repo_root, corpus, dep_id):
    components = _components(corpus)
    slug = _slug(dep_id)
    component = _get(components, slug)
    text = _interface_text(repo_root, slug, component)
    owned = _get(component, "interface_data") or {}
    owners = {}
    for name, comp in components.items():
        for stem in _get(comp, "interface_data") or {}:
            owners.setdefault(stem, []).append(name)
    names = sorted(
        {n for n in _IDENT.findall(text) if n not in owned and len(owners.get(n, ())) == 1}
    )
    paths = []
    for name in names:
        owner = owners[name][0]
        doc = _get(_get(_get(components, owner), "interface_data"), name)
        text += f"\n\n## Type: {name} (owned by comp-{owner})\n\n{_body(doc).strip()}"
        paths.append(_get(doc, "rel_path"))
    return text, paths


def _code_rel(component, slug):
    source = _get(_frontmatter(component), "source_path")
    return f"{str(source).strip().rstrip('/')}/" if source else f"gen/{slug}/"


def _usage(repo_root, component, slug):
    rel = _code_rel(component, slug)
    name = slug.replace("-", "_")
    path = _module_file(_resolve(repo_root, rel), name)
    if path is None:
        return ""
    module = _load_file(name, path)
    lines = [f"Importable as: `{name}` (module path `{rel}`)."]
    for attr, obj in sorted(module.__dict__.items()):
        if attr.startswith("_") or not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue
        owner = getattr(obj, "__module__", "")
        if not (owner == module.__name__ or owner.startswith(module.__name__ + ".")):
            continue
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            continue
        line = f"- `{attr}{signature}`"
        doc = (inspect.getdoc(obj) or "").strip().splitlines()
        if doc:
            line += f" -- {doc[0]}"
        lines.append(line)
    return "\n".join(lines)


def _adapter(repo_root, prefix, name, unknown):
    rel = f"gen/{prefix}-{name}/{prefix}_{name.replace('-', '_')}.py"
    path = _resolve(repo_root, rel)
    if not path.is_file():
        raise PreconditionFailure(f"{unknown}: {name}")
    return rel, path


def _guidance(prefix, name, path, key):
    module = _load_file(f"{prefix}_{name.replace('-', '_')}", path)
    return str(_get(module.guidance(), key) or "").strip()


def _kinds(component):
    return sorted({item.split(":", 1)[0].strip() for item in _items(component, "assets")})


def _drivers(component):
    return sorted(set(_items(component, "drivers")))


def _open(repo_root, component_id):
    linter = _load_dependency("spec-linter", repo_root)
    corpus = linter.load_corpus(repo_root)
    component = _target(corpus, component_id)
    _require_lint_clean(linter, corpus, component_id, repo_root)
    return corpus, component


# ---------------------------------------------------------------- library


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    """Assemble the SpecBundle for one component."""
    repo_root = Path(repo_root)
    corpus, component = _open(repo_root, component_id)
    slug = _slug(component_id)
    comp_dir = repo_root / "specs" / "components" / slug
    spec_files, code_files = {}, {}

    _add(
        spec_files,
        _rel(repo_root, comp_dir / "component.md"),
        comp_dir / "component.md",
        _cutter(lambda title: title in _TARGET_DROPPED),
    )
    _add(spec_files, _rel(repo_root, comp_dir / "constraints.md"), comp_dir / "constraints.md")
    for sub in ("requirements", "interface", "acceptance"):
        _add_md_tree(spec_files, repo_root, comp_dir / sub)

    spec_text = _join(
        [_cut(_body(_get(component, "root")), lambda title: title in _TARGET_DROPPED)]
        + [_body(doc) for _, doc in sorted((_get(component, "requirements") or {}).items())]
    )

    interface = _interface_text(repo_root, slug, component)
    for path, text in _implements(repo_root, component):
        _add(spec_files, path, repo_root / path)
        interface += f"\n\n## Implements: {path}\n\n{text}"
    for kind in _kinds(component):
        rel, path = _adapter(repo_root, "kind", kind, "unknown asset kind")
        _add(spec_files, rel, path)
        interface += "\n\n## Asset kind: " + kind + "\n\n" + _guidance("kind", kind, path, "generator")
    for name in _drivers(component):
        rel, path = _adapter(repo_root, "driver", name, "unknown test driver")
        _add(spec_files, rel, path)

    dependency_interfaces, dependency_context, dependency_usage = {}, {}, {}
    con = _views(repo_root)
    components = _components(corpus)
    for dep_id in _items(component, "depends_on"):
        dep_slug = _slug(dep_id)
        dep = _get(components, dep_slug)
        dep_dir = repo_root / "specs" / "components" / dep_slug
        _add(
            spec_files,
            _rel(repo_root, dep_dir / "component.md"),
            dep_dir / "component.md",
            _cutter(lambda title: title != "Purpose"),
        )
        _add_md_tree(spec_files, repo_root, dep_dir / "interface")
        code_rel = _code_rel(dep, dep_slug)
        code_dir = _resolve(repo_root, code_rel)
        for path in _code_files(code_dir):
            _add(code_files, code_rel + path.relative_to(code_dir).as_posix(), path)
        text, type_paths = _dependency_entry(repo_root, corpus, dep_id)
        for rel in type_paths:
            _add(spec_files, rel, repo_root / rel)
        dependency_interfaces[dep_id] = text
        row = con.execute(
            "SELECT purpose FROM component_context WHERE component_id = ?", [dep_id]
        ).fetchone()
        dependency_context[dep_id] = ((row[0] or "") if row else "").strip()
        dependency_usage[dep_id] = _usage(repo_root, dep, dep_slug)
    con.close()

    var_texts = {}
    for var_id in _items(component, "uses_var"):
        doc = _get(_get(corpus, "id_index"), var_id)
        rel = _get(doc, "rel_path")
        _add(spec_files, rel, repo_root / rel)
        var_texts[var_id] = _body(doc).strip()

    glossary_path = repo_root / "specs" / "glossary.md"
    _add(spec_files, "specs/glossary.md", glossary_path)

    hint_code = None
    if mode == "hint":
        hint_code = {}
        gen_dir = repo_root / "gen" / slug
        for path in _code_files(gen_dir):
            inner = path.relative_to(gen_dir).as_posix()
            _add(spec_files, f"gen/{slug}/{inner}", path)
            hint_code[inner] = path.read_text(encoding="utf-8", errors="replace")

    for rel in code_files:
        spec_files.pop(rel, None)

    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_digest(mode, {**spec_files, **code_files}),
        spec=spec_text,
        interface=interface,
        constraints=_join([_body(_get(component, "constraints"))]),
        dependency_interfaces=dependency_interfaces,
        dependency_context=dependency_context,
        dependency_usage=dependency_usage,
        vars=var_texts,
        glossary=_read(glossary_path).strip(),
        hint_code=hint_code,
        spec_bundle_parts={
            "spec": _digest(mode, spec_files),
            "dependency_code": _digest(mode, code_files),
        },
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    """Assemble the CriterionBundle for one acceptance criterion."""
    repo_root = Path(repo_root)
    corpus, component = _open(repo_root, component_id)
    slug = _slug(component_id)
    comp_dir = repo_root / "specs" / "components" / slug

    criterion = _get(_get(component, "acceptance"), criterion_id)
    con = _views(repo_root)
    covers = con.execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' "
        "ORDER BY target_id",
        [criterion_id],
    ).fetchone()[0]
    con.close()
    requirement = _get(_get(component, "requirements"), covers)

    interface = _interface_text(repo_root, slug, component)
    for path, text in _implements(repo_root, component):
        interface += f"\n\n## Implements: {path}\n\n{text}"

    dependency_interfaces = {}
    for dep_id in _items(component, "depends_on") + _items(component, "context_interfaces"):
        dependency_interfaces[dep_id] = _dependency_entry(repo_root, corpus, dep_id)[0]

    testing = _read(comp_dir / "testing.md")
    lines = testing.splitlines()
    uses_line = lines[0] if lines and lines[0].startswith("Uses:") else ""
    uses = []
    for path in _BACKTICKED.findall(uses_line):
        file = repo_root / path
        if not file.is_file():
            raise PreconditionFailure(f"Uses: {path} does not exist")
        uses.append((path, file.read_text(encoding="utf-8")))
    kinds = []
    for kind in _kinds(component):
        _, path = _adapter(repo_root, "kind", kind, "unknown asset kind")
        kinds.append((kind, _guidance("kind", kind, path, "test_author")))
    drivers = []
    for name in _drivers(component):
        _, path = _adapter(repo_root, "driver", name, "unknown test driver")
        drivers.append((name, _guidance("driver", name, path, "test_author")))
    testing = (
        testing
        + "".join(f"\n## Uses: {path}\n\n{doc}" for path, doc in uses)
        + "".join(f"\n## Asset kind: {kind}\n\n{guide}" for kind, guide in kinds)
        + "".join(f"\n## Test driver: {name}\n\n{guide}" for name, guide in drivers)
    )

    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=_body(criterion).strip(),
        requirement_text=_body(requirement).strip(),
        interface=interface,
        glossary=_read(repo_root / "specs" / "glossary.md").strip(),
        dependency_interfaces=dependency_interfaces,
        testing=testing,
    )


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    options = {"--mode": "cold", "--repo-root": None, "--format": "text"}
    allowed = {"--mode": ("cold", "hint"), "--format": ("json", "text")}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        i += 1
        flag, eq, value = token.partition("=")
        if flag not in options:
            if token.startswith("-") or positional:
                return _usage_error(f"unknown argument: {token}")
            positional.append(token)
            continue
        if not eq:
            if i >= len(args):
                return _usage_error(f"{flag} needs a value")
            value = args[i]
            i += 1
        if flag in allowed and value not in allowed[flag]:
            return _usage_error(f"{flag} must be one of {', '.join(allowed[flag])}")
        options[flag] = value
    if not positional:
        return _usage_error("missing <component-id>")

    repo_root = Path(options["--repo-root"]) if options["--repo-root"] else Path.cwd()
    try:
        bundle = assemble(positional[0], repo_root, options["--mode"])
    except _UnknownComponent as exc:
        return _usage_error(str(exc))
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if options["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle), indent=2, ensure_ascii=False))
    else:
        print(f"component_id: {bundle.component_id}")
        print(f"mode: {options['--mode']}")
        print(f"spec_bundle_hash: {bundle.spec_bundle_hash}")
    return 0
