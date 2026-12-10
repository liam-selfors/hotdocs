"""Spec Bundle Assembler: one component's generation input as one payload.

`assemble` builds the `SpecBundle` generator reads; `assemble_criterion`
builds the narrower `CriterionBundle` test-author reads. Both are pure
functions over the filesystem state at `repo_root`.
"""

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

USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICK = re.compile(r"`([^`]+)`")
_LINE = re.compile(rb"(?<=\n)")
_TARGET_CUT = frozenset({"Rationale", "Open questions", "Change log"})


class PreconditionFailure(Exception):
    """Assembly refused: the bundle's inputs are not in a usable state."""


class _BundleMapping(Mapping):
    """Read-only mapping view over a dataclass's fields."""

    def __getitem__(self, key):
        if key in self.__dataclass_fields__:
            return getattr(self, key)
        raise KeyError(key)

    def __iter__(self):
        return iter(self.__dataclass_fields__)

    def __len__(self):
        return len(self.__dataclass_fields__)


@dataclass
class SpecBundle(_BundleMapping):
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
class CriterionBundle(_BundleMapping):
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
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _slug(component_id: str) -> str:
    return component_id.removeprefix("comp-")


def _rel(doc) -> str:
    return _get(doc, "rel_path")


def _fm(comp) -> dict:
    return _get(_get(comp, "root"), "frontmatter") or {}


def _fm_list(comp, key: str) -> list:
    return list(_fm(comp).get(key) or [])


def _join(parts) -> str:
    return "\n\n".join(s for s in (p.strip() for p in parts) if s)


def _cut(data: bytes, drop) -> bytes:
    kept = []
    skipping = False
    for line in _LINE.split(data):
        if line.startswith(b"## "):
            skipping = drop(line[3:].decode("utf-8", "replace").strip())
        if not skipping:
            kept.append(line)
    return b"".join(kept)


def _cut_text(text: str, drop) -> str:
    return _cut(text.encode("utf-8"), drop).decode("utf-8")


def _not_purpose(name: str) -> bool:
    return name != "Purpose"


def _add(files: dict, repo_root: Path, rel: str, transform=lambda d: d) -> None:
    path = repo_root / rel
    if path.is_file():
        files[rel] = transform(path.read_bytes())


def _md_files(repo_root: Path, rel_dir: str) -> list:
    return sorted(
        p.relative_to(repo_root).as_posix()
        for p in (repo_root / rel_dir).rglob("*.md")
        if p.is_file()
    )


def _code_files(repo_root: Path, rel_dir: str) -> list:
    base = repo_root / rel_dir
    out = []
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(base)
        if path.is_file() and not path.name.startswith(".") and "__pycache__" not in rel.parts:
            out.append((rel.as_posix(), path))
    return out


def _code_dir(comp, slug: str) -> str:
    source = _fm(comp).get("source_path")
    return source.strip("/") + "/" if source else f"gen/{slug}/"


def _digest(mode: str, files: dict) -> str:
    h = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for path in sorted(files):
        h.update(path.encode("utf-8") + b"\0" + files[path] + b"\0")
    return "sha256:" + h.hexdigest()


def _read_named(repo_root: Path, path: str) -> bytes:
    target = repo_root / path
    if not target.is_file():
        raise PreconditionFailure(f"{path} does not exist")
    return target.read_bytes()


# ------------------------------------------------------------ module loading


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p for p in here.parents if p.name == "gen").parent


def _module_file(directory: Path, name: str):
    for path in (directory / name / "__init__.py", directory / f"{name}.py"):
        if path.is_file():
            return path
    return None


def _load_module(name: str, path: Path):
    search = [str(path.parent)] if path.name == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=search)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(repo_root: Path, slug: str):
    directory = repo_root / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    name = slug.replace("-", "_")
    return _load_module(name, _module_file(directory, name))


def _find_adapter(repo_root: Path, prefix: str, name: str, message: str):
    rel = f"gen/{prefix}-{name}/{prefix}_{name.replace('-', '_')}.py"
    for root in (repo_root, _tool_root()):
        if (root / rel).is_file():
            return rel, root / rel
    raise PreconditionFailure(message)


def _guidance(path: Path, key: str) -> str:
    module = _load_module(path.stem, path)
    return _get(module.guidance(), key).strip()


def _kinds(comp) -> list:
    return sorted({str(item).split(":", 1)[0] for item in _fm_list(comp, "assets")})


def _drivers(comp) -> list:
    return sorted(set(_fm_list(comp, "drivers")))


# ------------------------------------------------------------ corpus reading


def _closure(corpus, slug: str) -> list:
    components = _get(corpus, "components")
    seen = [slug]
    stack = [slug]
    while stack:
        current = stack.pop()
        for dep_id in _fm_list(components.get(current), "depends_on"):
            dep = _slug(dep_id)
            if dep not in seen:
                seen.append(dep)
                stack.append(dep)
    return seen


def _in_bundle(file, slugs) -> bool:
    file = str(file or "")
    return (
        not file
        or file in ("specs/glossary.md", "SPEC_GUIDELINES.md")
        or file.startswith("specs/architecture/")
        or any(file.startswith(f"specs/components/{s}/") for s in slugs)
    )


def _check_lint(linter, repo_root: Path, slugs: list) -> None:
    report = linter.lint(None, repo_root)
    blocking = [
        f
        for f in _get(report, "findings") or []
        if _get(f, "severity") == "fail" and _in_bundle(_get(f, "file"), slugs)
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


def _prepare(component_id: str, repo_root: Path):
    linter = _load_dependency(repo_root, "spec-linter")
    gqe = _load_dependency(repo_root, "graph-query-engine")
    corpus = linter.load_corpus(repo_root)
    slug = _slug(component_id)
    comp = _get(corpus, "components")[slug]
    _check_lint(linter, repo_root, _closure(corpus, slug))
    gqe.load_views(_get(corpus, "graph"), repo_root)
    return corpus, slug, comp


def _interface_parts(repo_root: Path, slug: str, comp) -> list:
    docs = [_get(comp, "interface_cli"), _get(comp, "interface_library")]
    docs += sorted((_get(comp, "interface_data") or {}).values(), key=_rel)
    docs += sorted((_get(comp, "interface_guarantees") or {}).values(), key=_rel)
    parts = [_get(doc, "body") or "" for doc in docs]
    assets_dir = repo_root / "specs" / "components" / slug / "interface" / "assets"
    parts += [p.read_text(encoding="utf-8").strip() for p in sorted(assets_dir.glob("*.md"))]
    return parts


def _implements(repo_root: Path, comp) -> list:
    body = _get(_get(comp, "interface_library"), "body") or ""
    named = []
    for line in body.split("\n"):
        if line.startswith("Implements:"):
            for path in _BACKTICK.findall(line):
                named.append((path, _read_named(repo_root, path)))
    return named


def _type_index(corpus) -> dict:
    index: dict = {}
    for name, comp in _get(corpus, "components").items():
        for stem, doc in (_get(comp, "interface_data") or {}).items():
            index.setdefault(stem, []).append((name, doc))
    return index


def _dep_interface(repo_root: Path, slug: str, comp, type_index: dict):
    parts = _interface_parts(repo_root, slug, comp)
    owned = _get(comp, "interface_data") or {}
    type_paths = []
    for ident in sorted(set(_IDENT.findall("\n".join(parts)))):
        owners = type_index.get(ident, [])
        if ident not in owned and len(owners) == 1:
            owner, doc = owners[0]
            body = (_get(doc, "body") or "").strip()
            parts.append(f"## Type: {ident} (owned by comp-{owner})\n\n{body}")
            type_paths.append(_rel(doc))
    return _join(parts), type_paths


def _usage_card(repo_root: Path, slug: str, code_dir: str) -> str:
    name = slug.replace("-", "_")
    path = _module_file(repo_root / code_dir, name)
    if path is None:
        return ""
    module = _load_module(name, path)
    lines = [f"Importable as: `{name}` (module path `{code_dir}`)."]
    for attr, obj in sorted(vars(module).items(), key=lambda item: item[0]):
        if attr.startswith("_") or not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue
        owner = getattr(obj, "__module__", "") or ""
        if owner != name and not owner.startswith(name + "."):
            continue
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            continue
        doc = (obj.__doc__ or "").strip().split("\n")[0].strip()
        lines.append(f"- `{attr}{signature}`" + (f" -- {doc}" if doc else ""))
    return "\n".join(lines)


def _glossary(repo_root: Path, files: dict) -> str:
    _add(files, repo_root, "specs/glossary.md")
    return files.get("specs/glossary.md", b"").decode("utf-8").strip()


def _testing(repo_root: Path, slug: str, comp) -> str:
    files: dict = {}
    rel = f"specs/components/{slug}/testing.md"
    _add(files, repo_root, rel)
    text = files.get(rel, b"").decode("utf-8")
    first = text.split("\n", 1)[0]
    uses = _BACKTICK.findall(first) if first.startswith("Uses:") else []
    for path in uses:
        text += f"\n## Uses: {path}\n\n{_read_named(repo_root, path).decode('utf-8')}"
    for kind in _kinds(comp):
        _, adapter = _find_adapter(repo_root, "kind", kind, f"unknown asset kind: {kind}")
        text += f"\n## Asset kind: {kind}\n\n{_guidance(adapter, 'test_author')}"
    for name in _drivers(comp):
        _, adapter = _find_adapter(repo_root, "driver", name, f"unknown test driver: {name}")
        text += f"\n## Test driver: {name}\n\n{_guidance(adapter, 'test_author')}"
    return text


# ------------------------------------------------------------------ library


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    """Assemble the full generation input for one component."""
    repo_root = Path(repo_root)
    corpus, slug, comp = _prepare(component_id, repo_root)
    components = _get(corpus, "components")
    spec_files: dict = {}
    code_files: dict = {}

    base = f"specs/components/{slug}/"
    _add(spec_files, repo_root, base + "component.md", lambda d: _cut(d, _TARGET_CUT.__contains__))
    _add(spec_files, repo_root, base + "constraints.md")
    for rel in _md_files(repo_root, base + "requirements") + _md_files(repo_root, base + "interface"):
        _add(spec_files, repo_root, rel)

    root_body = _get(_get(comp, "root"), "body") or ""
    requirements = sorted(_get(comp, "requirements").values(), key=_rel)
    spec = _join(
        [_cut_text(root_body, _TARGET_CUT.__contains__)]
        + [_get(r, "body") for r in requirements]
    )

    interface = _join(_interface_parts(repo_root, slug, comp))
    for path, data in _implements(repo_root, comp):
        spec_files[path] = data
        interface += f"\n\n## Implements: {path}\n\n{data.decode('utf-8')}"
    for kind in _kinds(comp):
        rel, adapter = _find_adapter(repo_root, "kind", kind, f"unknown asset kind: {kind}")
        spec_files[rel] = adapter.read_bytes()
        interface += f"\n\n## Asset kind: {kind}\n\n{_guidance(adapter, 'generator')}"
    for name in _drivers(comp):
        rel, adapter = _find_adapter(repo_root, "driver", name, f"unknown test driver: {name}")
        spec_files[rel] = adapter.read_bytes()

    constraints = (_get(_get(comp, "constraints"), "body") or "").strip()

    graph = _get(corpus, "graph")
    type_index = _type_index(corpus)
    dep_interfaces: dict = {}
    dep_context: dict = {}
    dep_usage: dict = {}
    for dep_id in _fm_list(comp, "depends_on"):
        dep_slug = _slug(dep_id)
        dep = components[dep_slug]
        text, type_paths = _dep_interface(repo_root, dep_slug, dep, type_index)
        dep_interfaces[dep_id] = text
        for rel in type_paths:
            _add(spec_files, repo_root, rel)
        row = graph.execute(
            "SELECT purpose FROM component_context WHERE component_id = ?", [dep_id]
        ).fetchone()
        dep_context[dep_id] = (row[0] or "").strip()
        code_dir = _code_dir(dep, dep_slug)
        dep_usage[dep_id] = _usage_card(repo_root, dep_slug, code_dir)
        dep_base = f"specs/components/{dep_slug}/"
        _add(spec_files, repo_root, dep_base + "component.md", lambda d: _cut(d, _not_purpose))
        for rel in _md_files(repo_root, dep_base + "interface"):
            _add(spec_files, repo_root, rel)
        for rel, path in _code_files(repo_root, code_dir):
            code_files[code_dir + rel] = path.read_bytes()

    var_texts: dict = {}
    for var_id in _fm_list(comp, "uses_var"):
        doc = _get(corpus, "id_index")[var_id]
        data = Path(_get(doc, "path")).read_bytes()
        spec_files[_rel(doc)] = data
        var_texts[var_id] = data.decode("utf-8").strip()

    glossary = _glossary(repo_root, spec_files)

    hint_code = None
    if mode == "hint":
        hint_code = {}
        gen_dir = f"gen/{slug}/"
        for rel, path in _code_files(repo_root, gen_dir):
            data = path.read_bytes()
            spec_files[gen_dir + rel] = data
            hint_code[rel] = data.decode("utf-8", "replace")

    spec_only = {p: d for p, d in spec_files.items() if p not in code_files}
    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_digest(mode, {**spec_files, **code_files}),
        spec=spec,
        interface=interface,
        constraints=constraints,
        dependency_interfaces=dep_interfaces,
        dependency_context=dep_context,
        dependency_usage=dep_usage,
        vars=var_texts,
        glossary=glossary,
        hint_code=hint_code,
        spec_bundle_parts={
            "spec": _digest(mode, spec_only),
            "dependency_code": _digest(mode, code_files),
        },
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    """Assemble the narrower input test-author sees for one criterion."""
    repo_root = Path(repo_root)
    corpus, slug, comp = _prepare(component_id, repo_root)
    components = _get(corpus, "components")

    criterion = _get(comp, "acceptance")[criterion_id]
    covers = _get(corpus, "graph").execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' "
        "ORDER BY target_id",
        [criterion_id],
    ).fetchone()[0]
    requirement = _get(comp, "requirements")[covers]

    interface = _join(_interface_parts(repo_root, slug, comp)) + "".join(
        f"\n\n## Implements: {path}\n\n{data.decode('utf-8')}"
        for path, data in _implements(repo_root, comp)
    )

    type_index = _type_index(corpus)
    dep_interfaces: dict = {}
    for dep_id in _fm_list(comp, "depends_on") + _fm_list(comp, "context_interfaces"):
        dep_slug = _slug(dep_id)
        dep_interfaces[dep_id] = _dep_interface(
            repo_root, dep_slug, components[dep_slug], type_index
        )[0]

    testing = _testing(repo_root, slug, comp)

    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=(_get(criterion, "body") or "").strip(),
        requirement_text=(_get(requirement, "body") or "").strip(),
        interface=interface,
        glossary=_glossary(repo_root, {}),
        dependency_interfaces=dep_interfaces,
        testing=testing,
    )


# ---------------------------------------------------------------------- CLI


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    opts = {"--mode": "cold", "--repo-root": None, "--format": "text"}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in opts:
            if not eq:
                i += 1
                if i >= len(args):
                    return _usage_error(f"{name} requires a value")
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
        return _usage_error(f"bad --mode: {opts['--mode']}")
    if opts["--format"] not in ("json", "text"):
        return _usage_error(f"bad --format: {opts['--format']}")

    repo_root = Path(opts["--repo-root"] or Path.cwd())
    try:
        bundle = assemble(positional[0], repo_root, opts["--mode"])
    except KeyError:
        return _usage_error(f"unknown component id: {positional[0]}")
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if opts["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle), ensure_ascii=False))
    else:
        print(f"component_id: {bundle.component_id}")
        print(f"mode: {opts['--mode']}")
        print(f"spec_bundle_hash: {bundle.spec_bundle_hash}")
    return 0
