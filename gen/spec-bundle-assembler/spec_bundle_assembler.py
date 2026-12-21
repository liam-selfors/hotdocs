"""Spec Bundle Assembler: assembles a component's generation input.

`assemble` builds a `SpecBundle` for the generator; `assemble_criterion`
builds the narrower `CriterionBundle` for the test author.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import re
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

_USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICKS = re.compile(r"`([^`]+)`")


class PreconditionFailure(Exception):
    """Assembly refused: the corpus does not meet a precondition."""


class _ReadOnlyMapping:
    def keys(self):
        return [f.name for f in fields(self)]

    def __getitem__(self, key):
        if key in self.keys():
            return getattr(self, key)
        raise KeyError(key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self.keys() else default

    def __contains__(self, key):
        return key in self.keys()

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())


@dataclass
class SpecBundle(_ReadOnlyMapping):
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
class CriterionBundle(_ReadOnlyMapping):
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


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _body(doc):
    return _get(doc, "body") or ""


def _fm_list(comp, key):
    frontmatter = _get(_get(comp, "root"), "frontmatter") or {}
    return list(_get(frontmatter, key) or [])


def _join(texts):
    return "\n\n".join(t.strip() for t in texts if t.strip())


def _read_text(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _target_drop(title):
    return title in ("Rationale", "Open questions", "Change log")


def _dep_drop(title):
    return title != "Purpose"


def _cut(data, drop):
    out = []
    dropping = False
    for line in data.splitlines(keepends=True):
        if line.startswith(b"## "):
            dropping = drop(line[3:].strip().decode("utf-8", errors="replace"))
        if not dropping:
            out.append(line)
    return b"".join(out)


def _put(files, repo_root, path, transform=bytes):
    if path.is_file():
        files[path.relative_to(repo_root).as_posix()] = transform(path.read_bytes())


def _md_under(directory):
    return sorted(p for p in directory.rglob("*.md") if p.is_file())


def _code_files(directory):
    return sorted(
        p
        for p in directory.rglob("*")
        if p.is_file()
        and not p.name.startswith(".")
        and "__pycache__" not in p.relative_to(directory).parts
    )


def _digest(mode, files):
    h = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for path in sorted(files):
        h.update(path.encode("utf-8") + b"\0" + files[path] + b"\0")
    return "sha256:" + h.hexdigest()


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _module_entry(base, name):
    for candidate in (base / name / "__init__.py", base / f"{name}.py"):
        if candidate.is_file():
            return candidate
    return None


def _load_module(name, path):
    for key in [k for k in sys.modules if k.startswith(name + ".")]:
        del sys.modules[key]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dep(repo_root, slug):
    base = repo_root / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    name = slug.replace("-", "_")
    return _load_module(name, _module_entry(base, name))


def _adapter(repo_root, prefix, name, error, files):
    module = f"{prefix}_{name.replace('-', '_')}"
    rel = f"gen/{prefix}-{name}/{module}.py"
    path = repo_root / rel
    if not path.is_file():
        path = _tool_root() / rel
        if not path.is_file():
            raise PreconditionFailure(f"{error}: {name}")
    files[rel] = path.read_bytes()
    return _load_module(module, path)


def _kinds(comp):
    return sorted({str(item).split(":", 1)[0] for item in _fm_list(comp, "assets")})


def _drivers(comp):
    return sorted(_fm_list(comp, "drivers"))


def _views(gqe, repo_root):
    import duckdb

    con = duckdb.connect()
    gqe.load_views(con, repo_root)
    return con


def _closure(components, slug):
    seen = set()
    stack = [slug]
    while stack:
        current = stack.pop()
        if current not in seen and current in components:
            seen.add(current)
            stack.extend(_slug(d) for d in _fm_list(components[current], "depends_on"))
    return seen


def _blocks(file, slugs):
    if not file:
        return True
    file = str(file)
    return (
        file in ("specs/glossary.md", "SPEC_GUIDELINES.md")
        or file.startswith("specs/architecture/")
        or any(file.startswith(f"specs/components/{s}/") for s in slugs)
    )


def _prepare(component_id, repo_root):
    linter = _load_dep(repo_root, "spec-linter")
    gqe = _load_dep(repo_root, "graph-query-engine")
    corpus = linter.load_corpus(repo_root)
    components = _get(corpus, "components")
    slug = _slug(component_id)
    comp = components[slug]
    slugs = _closure(components, slug)
    report = linter.lint(None, repo_root)
    blocking = [
        f
        for f in _get(report, "findings")
        if _get(f, "severity") == "fail" and _blocks(_get(f, "file"), slugs)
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
    return gqe, corpus, components, slug, comp


def _interface_text(repo_root, slug, comp):
    data = _get(comp, "interface_data") or {}
    guarantees = _get(comp, "interface_guarantees") or {}
    texts = [_body(_get(comp, "interface_cli")), _body(_get(comp, "interface_library"))]
    texts += [_body(data[k]) for k in sorted(data)]
    texts += [_body(guarantees[k]) for k in sorted(guarantees)]
    assets_dir = repo_root / "specs" / "components" / slug / "interface" / "assets"
    texts += [p.read_text(encoding="utf-8") for p in sorted(assets_dir.glob("*.md"))]
    return _join(texts)


def _require_text(repo_root, rel, files):
    path = repo_root / rel
    if not path.is_file():
        raise PreconditionFailure(f"{rel} does not exist")
    data = path.read_bytes()
    files[rel] = data
    return data.decode("utf-8")


def _implements(repo_root, comp, files):
    out = ""
    for line in _body(_get(comp, "interface_library")).splitlines():
        if line.startswith("Implements:"):
            for rel in _BACKTICKS.findall(line):
                out += f"\n\n## Implements: {rel}\n\n" + _require_text(repo_root, rel, files)
    return out


def _type_owners(components):
    owners = {}
    for name in sorted(components):
        for stem in _get(components[name], "interface_data") or {}:
            owners.setdefault(stem, []).append(name)
    return owners


def _dep_entry(repo_root, components, owners, dep_id, files):
    dslug = _slug(dep_id)
    dcomp = components[dslug]
    entry = _interface_text(repo_root, dslug, dcomp)
    own = _get(dcomp, "interface_data") or {}
    parts = [entry]
    for ident in dict.fromkeys(_IDENT.findall(entry)):
        found = owners.get(ident, [])
        if ident not in own and len(found) == 1:
            owner = found[0]
            _put(files, repo_root,
                 repo_root / "specs" / "components" / owner / "interface" / "data" / f"{ident}.md")
            text = _body((_get(components[owner], "interface_data") or {})[ident]).strip()
            parts.append(f"## Type: {ident} (owned by comp-{owner})\n\n{text}")
    return _join(parts)


def _code_dir(comp, slug):
    frontmatter = _get(_get(comp, "root"), "frontmatter") or {}
    source_path = _get(frontmatter, "source_path")
    return str(source_path).rstrip("/") + "/" if source_path else f"gen/{slug}/"


def _usage_card(repo_root, rel, slug):
    name = slug.replace("-", "_")
    entry = _module_entry(repo_root / rel, name)
    if entry is None:
        return ""
    module = _load_module(name, entry)
    lines = [f"Importable as: `{name}` (module path `{rel}`)."]
    for attr in sorted(vars(module)):
        obj = getattr(module, attr)
        if attr.startswith("_") or not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue
        owner = getattr(obj, "__module__", "") or ""
        if not (owner == name or owner.startswith(name + ".")):
            continue
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            continue
        doc = (obj.__doc__ or "").strip()
        line = f"- `{attr}{signature}`"
        if doc:
            line += " -- " + doc.splitlines()[0]
        lines.append(line)
    return "\n".join(lines)


# ---------------------------------------------------------------- library


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    repo_root = Path(repo_root)
    gqe, corpus, components, slug, comp = _prepare(component_id, repo_root)
    spec_files = {}
    dep_files = {}

    cdir = repo_root / "specs" / "components" / slug
    _put(spec_files, repo_root, cdir / "component.md", lambda b: _cut(b, _target_drop))
    _put(spec_files, repo_root, cdir / "constraints.md")
    for sub in ("requirements", "interface", "acceptance"):
        for path in _md_under(cdir / sub):
            _put(spec_files, repo_root, path)

    requirements = _get(comp, "requirements") or {}
    root_body = _cut(_body(_get(comp, "root")).encode("utf-8"), _target_drop).decode("utf-8")
    spec = _join([root_body] + [_body(requirements[k]) for k in sorted(requirements)])

    interface = _interface_text(repo_root, slug, comp) + _implements(repo_root, comp, spec_files)
    for kind in _kinds(comp):
        adapter = _adapter(repo_root, "kind", kind, "unknown asset kind", spec_files)
        guide = _get(adapter.guidance(), "generator").strip()
        interface += "\n\n## Asset kind: " + kind + "\n\n" + guide
    for name in _drivers(comp):
        _adapter(repo_root, "driver", name, "unknown test driver", spec_files)

    constraints = _body(_get(comp, "constraints")).strip()

    dep_ids = _fm_list(comp, "depends_on")
    owners = _type_owners(components)
    dependency_interfaces = {}
    dependency_context = {}
    dependency_usage = {}
    con = _views(gqe, repo_root) if dep_ids else None
    for dep_id in dep_ids:
        dslug = _slug(dep_id)
        dcomp = components[dslug]
        ddir = repo_root / "specs" / "components" / dslug
        _put(spec_files, repo_root, ddir / "component.md", lambda b: _cut(b, _dep_drop))
        for path in _md_under(ddir / "interface"):
            _put(spec_files, repo_root, path)
        code_rel = _code_dir(dcomp, dslug)
        for path in _code_files(repo_root / code_rel):
            _put(dep_files, repo_root, path)
        dependency_interfaces[dep_id] = _dep_entry(repo_root, components, owners, dep_id, spec_files)
        row = con.execute(
            "SELECT purpose FROM component_context WHERE component_id = ?", [dep_id]
        ).fetchone()
        dependency_context[dep_id] = (row[0] or "").strip()
        dependency_usage[dep_id] = _usage_card(repo_root, code_rel, dslug)

    id_index = _get(corpus, "id_index") or {}
    var_texts = {}
    for var_id in _fm_list(comp, "uses_var"):
        path = repo_root / _get(id_index[var_id], "rel_path")
        _put(spec_files, repo_root, path)
        var_texts[var_id] = path.read_text(encoding="utf-8").strip()

    glossary_path = repo_root / "specs" / "glossary.md"
    _put(spec_files, repo_root, glossary_path)
    glossary = _read_text(glossary_path).strip()

    hint_code = None
    if mode == "hint":
        hint_code = {}
        gen_dir = repo_root / "gen" / slug
        for path in _code_files(gen_dir):
            _put(spec_files, repo_root, path)
            hint_code[path.relative_to(gen_dir).as_posix()] = path.read_bytes().decode(
                "utf-8", errors="replace"
            )

    spec_only = {k: v for k, v in spec_files.items() if k not in dep_files}
    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_digest(mode, {**spec_files, **dep_files}),
        spec=spec,
        interface=interface,
        constraints=constraints,
        dependency_interfaces=dependency_interfaces,
        dependency_context=dependency_context,
        dependency_usage=dependency_usage,
        vars=var_texts,
        glossary=glossary,
        hint_code=hint_code,
        spec_bundle_parts={
            "spec": _digest(mode, spec_only),
            "dependency_code": _digest(mode, dep_files),
        },
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    repo_root = Path(repo_root)
    gqe, corpus, components, slug, comp = _prepare(component_id, repo_root)
    scratch = {}

    criterion = (_get(comp, "acceptance") or {})[criterion_id]
    con = _views(gqe, repo_root)
    covers = con.execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' "
        "ORDER BY target_id",
        [criterion_id],
    ).fetchone()[0]
    requirements = _get(comp, "requirements") or {}

    interface = _interface_text(repo_root, slug, comp) + _implements(repo_root, comp, scratch)

    owners = _type_owners(components)
    dep_ids = _fm_list(comp, "depends_on") + _fm_list(comp, "context_interfaces")
    dependency_interfaces = {
        dep_id: _dep_entry(repo_root, components, owners, dep_id, scratch) for dep_id in dep_ids
    }

    text = _read_text(repo_root / "specs" / "components" / slug / "testing.md")
    first = text.partition("\n")[0]
    uses = _BACKTICKS.findall(first) if first.startswith("Uses:") else []
    testing = text + "".join(
        f"\n## Uses: {rel}\n\n{_require_text(repo_root, rel, scratch)}" for rel in uses
    )
    for kind in _kinds(comp):
        adapter = _adapter(repo_root, "kind", kind, "unknown asset kind", scratch)
        testing += "\n## Asset kind: " + kind + "\n\n" + _get(adapter.guidance(), "test_author").strip()
    for name in _drivers(comp):
        adapter = _adapter(repo_root, "driver", name, "unknown test driver", scratch)
        testing += "\n## Test driver: " + name + "\n\n" + _get(adapter.guidance(), "test_author").strip()

    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=_body(criterion).strip(),
        requirement_text=_body(requirements[covers]).strip(),
        interface=interface,
        glossary=_read_text(repo_root / "specs" / "glossary.md").strip(),
        dependency_interfaces=dependency_interfaces,
        testing=testing,
    )


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    opts = {"--mode": "cold", "--repo-root": ".", "--format": "text"}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in opts:
            if not eq:
                if i + 1 == len(args):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = args[i]
            opts[name] = value
        elif token.startswith("-"):
            return _usage_error(f"unknown argument: {token}")
        else:
            positional.append(token)
        i += 1
    if not positional:
        return _usage_error("missing <component-id>")
    if len(positional) > 1:
        return _usage_error(f"unexpected argument: {positional[1]}")
    if opts["--mode"] not in ("cold", "hint"):
        return _usage_error(f"--mode must be cold or hint, not {opts['--mode']}")
    if opts["--format"] not in ("json", "text"):
        return _usage_error(f"--format must be json or text, not {opts['--format']}")

    component_id = positional[0]
    try:
        bundle = assemble(component_id, Path(opts["--repo-root"]), opts["--mode"])
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except KeyError:
        return _usage_error(f"unknown component id: {component_id}")

    if opts["--format"] == "json":
        print(json.dumps(asdict(bundle), indent=2, ensure_ascii=False))
    else:
        print(f"component_id: {bundle.component_id}")
        print(f"mode: {opts['--mode']}")
        print(f"spec_bundle_hash: {bundle.spec_bundle_hash}")
        print("dependencies: " + (", ".join(bundle.dependency_interfaces) or "(none)"))
    return 0
