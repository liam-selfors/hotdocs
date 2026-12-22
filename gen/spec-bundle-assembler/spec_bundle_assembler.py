"""Spec bundle assembler: one component's generation input as one payload."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import NamedTuple

_TARGET_DROP = ("Rationale", "Open questions", "Change log")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICKED = re.compile(r"`([^`]+)`")

USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)


class PreconditionFailure(Exception):
    """Assembly refused: the message says why."""


class _Mapping:
    def __getitem__(self, key):
        if key not in self.__dataclass_fields__:
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default


@dataclass
class SpecBundle(_Mapping):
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
class CriterionBundle(_Mapping):
    component_id: str
    criterion_id: str
    covers: str
    criterion_text: str
    requirement_text: str
    interface: str
    glossary: str
    dependency_interfaces: dict = field(default_factory=dict)
    testing: str = ""


class _Source(NamedTuple):
    root: Path
    corpus: object
    slug: str
    prefix: str
    name: str | None
    code: str


# ---------------------------------------------------------------- helpers


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p for p in here.parents if p.name == "gen").parent


def _module_file(directory: Path, module: str):
    single = directory / f"{module}.py"
    if single.is_file():
        return single, None
    package = directory / module / "__init__.py"
    if package.is_file():
        return package, directory / module
    return None, None


def _load_path(name: str, file: Path, package_dir: Path | None = None):
    if package_dir is not None:
        spec = importlib.util.spec_from_file_location(
            name, str(file), submodule_search_locations=[str(package_dir)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, str(file))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_tool(repo_root: Path, slug: str):
    module = slug.replace("-", "_")
    directory = repo_root / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    file, package_dir = _module_file(directory, module)
    return _load_path(module, file, package_dir)


def _adapter(repo_root: Path, prefix: str, name: str, message: str):
    module = f"{prefix}_{name.replace('-', '_')}"
    rel = f"gen/{prefix}-{name}/{module}.py"
    file = repo_root / rel
    if not file.is_file():
        file = _tool_root() / rel
        if not file.is_file():
            raise PreconditionFailure(message)
    return module, rel, file


def _items(frontmatter, key):
    value = _get(frontmatter, key)
    if not isinstance(value, list):
        return []
    out = []
    for item in value:
        text = str(item).strip()
        if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
            text = text[1:-1]
        if text:
            out.append(text)
    return out


def _frontmatter(components, slug):
    return _get(_get(components[slug], "root"), "frontmatter")


def _join(parts):
    return "\n\n".join(s for s in (p.strip() for p in parts) if s)


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _cut(data: bytes, drop) -> bytes:
    out = []
    keep = True
    for line in data.splitlines(keepends=True):
        if line.startswith(b"## "):
            keep = not drop(line[3:].strip().decode("utf-8"))
        if keep:
            out.append(line)
    return b"".join(out)


def _drop_target(name):
    return name in _TARGET_DROP


def _drop_not_purpose(name):
    return name != "Purpose"


def _add_file(files, root, prefix, rel):
    path = root / rel
    if path.is_file():
        files[prefix + rel] = path.read_bytes()


def _add_cut(files, root, prefix, rel, drop):
    path = root / rel
    if path.is_file():
        files[prefix + rel] = _cut(path.read_bytes(), drop)


def _add_md_tree(files, root, prefix, rel_dir):
    base = root / rel_dir
    for path in base.rglob("*.md"):
        if path.is_file():
            files[f"{prefix}{rel_dir}/{path.relative_to(base).as_posix()}"] = path.read_bytes()


def _code_walk(directory: Path):
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if path.is_file() and not path.name.startswith(".") and "__pycache__" not in rel.parts:
            yield rel.as_posix(), path


def _add_code(files, root, prefix, rel_dir):
    for rel, path in _code_walk(root / rel_dir):
        files[f"{prefix}{rel_dir}/{rel}"] = path.read_bytes()


def _digest(mode, files):
    h = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for path in sorted(files):
        h.update(path.encode("utf-8") + b"\0" + files[path] + b"\0")
    return "sha256:" + h.hexdigest()


# ---------------------------------------------------------------- corpus


def _closure(components, slug):
    seen = set()
    stack = [slug]
    while stack:
        current = stack.pop()
        if current in seen or current not in components:
            continue
        seen.add(current)
        for dep in _items(_frontmatter(components, current), "depends_on"):
            if ":" not in dep:
                stack.append(dep.removeprefix("comp-"))
    return seen


def _check_lint(linter, repo_root, slugs):
    report = linter.lint(None, repo_root)
    hits = []
    for finding in _get(report, "findings"):
        if _get(finding, "severity") != "fail":
            continue
        file = str(_get(finding, "file") or "")
        if (
            not file
            or file in ("specs/glossary.md", "SPEC_GUIDELINES.md")
            or file.startswith("specs/architecture/")
            or any(file.startswith(f"specs/components/{s}/") for s in slugs)
        ):
            hits.append(finding)
    if hits:
        first = hits[0]
        message = (
            f"corpus is not lint-clean: {_get(first, 'file') or ''}:{_get(first, 'line')}: "
            f"{_get(first, 'rule_id')}: {_get(first, 'message')}"
        )
        if len(hits) > 1:
            message += f" (and {len(hits) - 1} more)"
        raise PreconditionFailure(message)


def _upstreams(repo_root, linter, qualified):
    if not qualified:
        return {}
    upstream_linker = _load_tool(repo_root, "upstream-linker")
    try:
        resolved = upstream_linker.resolve(repo_root)
    except Exception as exc:
        raise PreconditionFailure(str(exc))
    corpora = {}
    out = {}
    for qid in qualified:
        name, comp = qid.split(":", 1)
        entry = _get(resolved, name)
        if entry is None:
            raise PreconditionFailure(f"{qid}: hotdocs.toml declares no upstream {name}")
        root = Path(_get(entry, "root"))
        slug = comp.removeprefix("comp-")
        if not (root / "specs" / "components" / slug / "component.md").is_file():
            raise PreconditionFailure(f"{qid}: upstream {name} has no component comp-{slug}")
        if name not in corpora:
            corpora[name] = linter.load_corpus(root)
        out[qid] = _Source(root, corpora[name], slug, f"upstream/{name}/", name, f"gen/{slug}")
    return out


def _prepare(component_id, repo_root):
    linter = _load_tool(repo_root, "spec-linter")
    corpus = linter.load_corpus(repo_root)
    components = _get(corpus, "components")
    slug = component_id.removeprefix("comp-")
    comp = components[slug]
    _check_lint(linter, repo_root, _closure(components, slug))
    frontmatter = _get(_get(comp, "root"), "frontmatter")
    deps = _items(frontmatter, "depends_on")
    qualified = list(dict.fromkeys(d for d in deps if ":" in d))
    upstreams = _upstreams(repo_root, linter, qualified)
    return corpus, comp, slug, frontmatter, deps, upstreams


def _source(dep_id, repo_root, corpus, upstreams):
    if ":" in dep_id:
        return upstreams[dep_id]
    slug = dep_id.removeprefix("comp-")
    source_path = _get(_frontmatter(_get(corpus, "components"), slug), "source_path")
    code = PurePosixPath(source_path).as_posix() if source_path else f"gen/{slug}"
    return _Source(repo_root, corpus, slug, "", None, code)


# ---------------------------------------------------------------- content


def _interface_docs(root, comp, slug):
    docs = []
    for key in ("interface_cli", "interface_library"):
        doc = _get(comp, key)
        if doc is not None:
            docs.append(_get(doc, "body"))
    data = _get(comp, "interface_data")
    docs += [_get(data[k], "body") for k in sorted(data)]
    guarantees = _get(comp, "interface_guarantees")
    docs += [_get(guarantees[k], "body") for k in sorted(guarantees)]
    assets = root / "specs" / "components" / slug / "interface" / "assets"
    docs += [p.read_text(encoding="utf-8").strip() for p in sorted(assets.glob("*.md")) if p.is_file()]
    return docs


def _implements(repo_root, comp):
    library = _get(comp, "interface_library")
    if library is None:
        return []
    out = []
    for line in _get(library, "body").splitlines():
        if line.startswith("Implements:"):
            for path in _BACKTICKED.findall(line):
                file = repo_root / path
                if not file.is_file():
                    raise PreconditionFailure(f"Implements: {path} does not exist")
                out.append((path, file))
    return out


def _dep_interface(src: _Source, files):
    components = _get(src.corpus, "components")
    comp = components[src.slug]
    docs = _interface_docs(src.root, comp, src.slug)
    own = _get(comp, "interface_data")
    owners = {}
    for slug in components:
        for stem in _get(components[slug], "interface_data"):
            owners.setdefault(stem, []).append(slug)
    parts = list(docs)
    for name in sorted(set(_IDENT.findall("\n".join(docs)))):
        if name in own or len(owners.get(name, [])) != 1:
            continue
        owner = owners[name][0]
        doc = _get(components[owner], "interface_data")[name]
        parts.append(f"## Type: {name} (owned by comp-{owner})\n\n{_get(doc, 'body').strip()}")
        files[src.prefix + _get(doc, "rel_path")] = Path(_get(doc, "path")).read_bytes()
    return _join(parts)


def _purpose(src: _Source):
    row = _get(src.corpus, "graph").execute(
        "SELECT purpose FROM component_context WHERE component_id = ?",
        [f"comp-{src.slug}"],
    ).fetchone()
    return ((row[0] if row else None) or "").strip()


def _card(module_name, directory, module):
    lines = [f"Importable as: `{module_name}` (module path `{directory}`)."]
    if module is not None:
        members = vars(module)
        for name in sorted(members):
            obj = members[name]
            if name.startswith("_") or not (inspect.isfunction(obj) or inspect.isclass(obj)):
                continue
            origin = getattr(obj, "__module__", "") or ""
            if origin != module.__name__ and not origin.startswith(module.__name__ + "."):
                continue
            try:
                signature = str(inspect.signature(obj))
            except (TypeError, ValueError):
                continue
            doc = (obj.__doc__ or "").strip()
            first = doc.splitlines()[0] if doc else ""
            lines.append(f"- `{name}{signature}`" + (f" -- {first}" if first else ""))
    return "\n".join(lines)


def _usage(src: _Source):
    module_name = src.slug.replace("-", "_")
    directory = src.root / src.code
    file, package_dir = _module_file(directory, module_name)
    if src.name is None:
        if file is None:
            return ""
        return _card(module_name, src.code + "/", _load_path(module_name, file, package_dir))
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        module = _load_path(module_name, file or directory / f"{module_name}.py", package_dir)
    except Exception:
        module = None
    finally:
        sys.dont_write_bytecode = saved
    shim_module = f"{src.name.replace('-', '_')}__{module_name}"
    return _card(shim_module, f"gen/{src.name}--{src.slug}/", module)


def _kinds(frontmatter):
    return sorted({item.split(":", 1)[0] for item in _items(frontmatter, "assets")})


def _drivers(frontmatter):
    return sorted(set(_items(frontmatter, "drivers")))


# ---------------------------------------------------------------- entry points


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    """Assemble a component's SpecBundle."""
    repo_root = Path(repo_root)
    corpus, comp, slug, frontmatter, deps, upstreams = _prepare(component_id, repo_root)
    spec_files: dict = {}
    code_files: dict = {}
    base = f"specs/components/{slug}"

    root_body = _get(_get(comp, "root"), "body")
    requirements = _get(comp, "requirements")
    spec = _join(
        [_cut(root_body.encode("utf-8"), _drop_target).decode("utf-8")]
        + [_get(requirements[k], "body") for k in sorted(requirements)]
    )
    _add_cut(spec_files, repo_root, "", f"{base}/component.md", _drop_target)
    _add_file(spec_files, repo_root, "", f"{base}/constraints.md")
    for sub in ("requirements", "interface", "acceptance"):
        _add_md_tree(spec_files, repo_root, "", f"{base}/{sub}")

    constraints_doc = _get(comp, "constraints")
    constraints = "" if constraints_doc is None else _get(constraints_doc, "body").strip()

    interface = _join(_interface_docs(repo_root, comp, slug))
    for path, file in _implements(repo_root, comp):
        interface += f"\n\n## Implements: {path}\n\n{file.read_text(encoding='utf-8')}"
        spec_files[path] = file.read_bytes()
    for kind in _kinds(frontmatter):
        module, rel, file = _adapter(repo_root, "kind", kind, f"unknown asset kind: {kind}")
        spec_files[rel] = file.read_bytes()
        guide = _load_path(module, file).guidance()
        interface += "\n\n## Asset kind: " + kind + "\n\n" + _get(guide, "generator").strip()
    for name in _drivers(frontmatter):
        _module, rel, file = _adapter(repo_root, "driver", name, f"unknown test driver: {name}")
        spec_files[rel] = file.read_bytes()

    dependency_interfaces = {}
    dependency_context = {}
    dependency_usage = {}
    for dep in deps:
        src = _source(dep, repo_root, corpus, upstreams)
        dep_base = f"specs/components/{src.slug}"
        dependency_interfaces[dep] = _dep_interface(src, spec_files)
        _add_cut(spec_files, src.root, src.prefix, f"{dep_base}/component.md", _drop_not_purpose)
        _add_md_tree(spec_files, src.root, src.prefix, f"{dep_base}/interface")
        _add_code(code_files, src.root, src.prefix, src.code)
        dependency_context[dep] = _purpose(src)
        dependency_usage[dep] = _usage(src)

    id_index = _get(corpus, "id_index")
    var_texts = {}
    for var_id in _items(frontmatter, "uses_var"):
        doc = id_index[var_id]
        path = Path(_get(doc, "path"))
        var_texts[var_id] = path.read_text(encoding="utf-8").strip()
        spec_files[_get(doc, "rel_path")] = path.read_bytes()

    glossary = _text(repo_root / "specs" / "glossary.md").strip()
    _add_file(spec_files, repo_root, "", "specs/glossary.md")

    hint_code = None
    if mode == "hint":
        hint_code = {
            rel: path.read_bytes().decode("utf-8", errors="replace")
            for rel, path in sorted(_code_walk(repo_root / "gen" / slug))
        }
        _add_code(spec_files, repo_root, "", f"gen/{slug}")

    spec_only = {p: v for p, v in spec_files.items() if p not in code_files}
    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_digest(mode, {**spec_only, **code_files}),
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
            "dependency_code": _digest(mode, code_files),
        },
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    """Assemble one acceptance criterion's CriterionBundle."""
    repo_root = Path(repo_root)
    corpus, comp, slug, frontmatter, deps, upstreams = _prepare(component_id, repo_root)

    criterion = _get(comp, "acceptance")[criterion_id]
    covers = _get(corpus, "graph").execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' ORDER BY target_id",
        [criterion_id],
    ).fetchone()[0]
    requirement = _get(comp, "requirements")[covers]

    interface = _join(_interface_docs(repo_root, comp, slug))
    for path, file in _implements(repo_root, comp):
        interface += f"\n\n## Implements: {path}\n\n{file.read_text(encoding='utf-8')}"

    dependency_interfaces = {}
    for dep in deps + _items(frontmatter, "context_interfaces"):
        dependency_interfaces[dep] = _dep_interface(_source(dep, repo_root, corpus, upstreams), {})

    testing = _text(repo_root / "specs" / "components" / slug / "testing.md")
    lines = testing.splitlines()
    if lines and lines[0].startswith("Uses:"):
        for path in _BACKTICKED.findall(lines[0]):
            file = repo_root / path
            if not file.is_file():
                raise PreconditionFailure(f"Uses: {path} does not exist")
            testing += f"\n## Uses: {path}\n\n{file.read_text(encoding='utf-8')}"
    for kind in _kinds(frontmatter):
        module, _rel, file = _adapter(repo_root, "kind", kind, f"unknown asset kind: {kind}")
        guide = _load_path(module, file).guidance()
        testing += "\n## Asset kind: " + kind + "\n\n" + _get(guide, "test_author").strip()
    for name in _drivers(frontmatter):
        module, _rel, file = _adapter(repo_root, "driver", name, f"unknown test driver: {name}")
        guide = _load_path(module, file).guidance()
        testing += "\n## Test driver: " + name + "\n\n" + _get(guide, "test_author").strip()

    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=_get(criterion, "body").strip(),
        requirement_text=_get(requirement, "body").strip(),
        interface=interface,
        glossary=_text(repo_root / "specs" / "glossary.md").strip(),
        dependency_interfaces=dependency_interfaces,
        testing=testing,
    )


# ---------------------------------------------------------------- CLI


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    """Run `hotdocs assemble` and return its exit code."""
    args = sys.argv[1:] if argv is None else list(argv)
    options = {"--mode": "cold", "--repo-root": ".", "--format": "text"}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        if token.startswith("--"):
            flag, eq, value = token.partition("=")
            if flag not in options:
                return _usage_error(f"unknown argument {token}")
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{flag} needs a value")
                i += 1
                value = args[i]
            options[flag] = value
        else:
            positional.append(token)
        i += 1
    if not positional:
        return _usage_error("missing <component-id>")
    if len(positional) > 1:
        return _usage_error(f"unknown argument {positional[1]}")
    if options["--mode"] not in ("cold", "hint"):
        return _usage_error(f"--mode must be cold or hint, not {options['--mode']}")
    if options["--format"] not in ("json", "text"):
        return _usage_error(f"--format must be json or text, not {options['--format']}")

    component_id = positional[0]
    try:
        bundle = assemble(component_id, Path(options["--repo-root"]), options["--mode"])
    except KeyError:
        return _usage_error(f"unknown component id {component_id}")
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if options["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle), indent=2, ensure_ascii=False))
    else:
        print(bundle.component_id)
        print(f"spec_bundle_hash: {bundle.spec_bundle_hash}")
        print(f"dependencies: {len(bundle.dependency_interfaces)}")
    return 0
