"""Spec Bundle Assembler: one component's full generation input as one payload.

`assemble` builds a `SpecBundle` for `generator`; `assemble_criterion` builds
the narrower `CriterionBundle` for `test-author`. Both read corpus structure
only through `spec-linter`'s `load_corpus`, and are pure functions over the
filesystem state at `repo_root`.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import duckdb

USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)

TARGET_DROPPED_SECTIONS = ("Rationale", "Open questions", "Change log")

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICKED = re.compile(r"`([^`]+)`")


class PreconditionFailure(Exception):
    """Assembly refused: the corpus or a named document does not allow a bundle."""


class UnknownId(LookupError):
    """The component id or criterion id names nothing in the corpus."""


class _ReadOnlyMapping:
    """Lets a dataclass read as a mapping: `bundle["x"]` and `bundle.get("x")`."""

    def __getitem__(self, key):
        if key in self.__dataclass_fields__:
            return getattr(self, key)
        raise KeyError(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default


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


# --------------------------------------------------------------------------
# Small helpers


def _get(obj, name, default=None):
    """Dual dict-or-attribute access for any value read from a dependency."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _body(doc):
    if doc is None:
        return ""
    return _get(doc, "body")


def _join(texts):
    stripped = (text.strip() for text in texts)
    return "\n\n".join(text for text in stripped if text)


def _read_text(path):
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return ""


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _frontmatter(component):
    return _get(_get(component, "root"), "frontmatter")


def _cut(data, keep):
    """Drop each `## ` section whose heading name `keep` rejects.

    A section runs from its `## ` heading line up to the next line starting
    `## ` or the end of the text. Works on `str` and `bytes` alike.
    """
    marker = b"## " if isinstance(data, bytes) else "## "
    kept = []
    keeping = True
    for line in data.splitlines(keepends=True):
        if line.startswith(marker):
            name = line[3:].strip()
            if isinstance(name, bytes):
                name = name.decode("utf-8", errors="replace")
            keeping = keep(name)
        if keeping:
            kept.append(line)
    return data[:0].join(kept)


def _keep_target_section(name):
    return name not in TARGET_DROPPED_SECTIONS


def _keep_purpose_only(name):
    return name == "Purpose"


# --------------------------------------------------------------------------
# Loading modules by path (R-ASSEMBLE-015)


def _tool_root():
    here = Path(__file__).resolve()
    return next(parent.parent for parent in here.parents if parent.name == "gen")


def _resolve(repo_root, rel):
    local = repo_root / rel
    if local.exists():
        return local
    return _tool_root() / rel


def _module_file(directory, name):
    package = directory / name / "__init__.py"
    if package.is_file():
        return package, True
    module = directory / f"{name}.py"
    if module.is_file():
        return module, False
    return None, False


def _load_path(name, path, package=False):
    spec = importlib.util.spec_from_file_location(
        name,
        path,
        submodule_search_locations=[str(path.parent)] if package else None,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(repo_root, slug):
    name = slug.replace("-", "_")
    path, package = _module_file(_resolve(repo_root, f"gen/{slug}"), name)
    return _load_path(name, path, package)


def _graph(repo_root):
    engine = _load_dependency(repo_root, "graph-query-engine")
    con = duckdb.connect()
    engine.load_views(con, repo_root)
    return con


# --------------------------------------------------------------------------
# Corpus access


def _lint_clean_corpus(repo_root):
    linter = _load_dependency(repo_root, "spec-linter")
    report = linter.lint(None, repo_root)
    failures = [f for f in _get(report, "findings") if _get(f, "severity") == "fail"]
    if failures:
        raise PreconditionFailure(
            f"corpus is not lint-clean: {len(failures)} hard failure(s)"
        )
    return linter.load_corpus(repo_root)


def _target(corpus, component_id):
    slug = _slug(component_id)
    component = _get(corpus, "components").get(slug)
    if _get(_get(component, "root"), "doc_id") != component_id:
        raise UnknownId(f"unknown component id: {component_id}")
    return slug, component


def _interface_docs(repo_root, component, slug):
    texts = [
        _body(_get(component, "interface_cli")),
        _body(_get(component, "interface_library")),
    ]
    data = _get(component, "interface_data")
    texts += [_body(data[key]) for key in sorted(data)]
    guarantees = _get(component, "interface_guarantees")
    texts += [_body(guarantees[key]) for key in sorted(guarantees)]
    assets_dir = repo_root / "specs" / "components" / slug / "interface" / "assets"
    texts += [path.read_text(encoding="utf-8") for path in sorted(assets_dir.glob("*.md"))]
    return texts


def _named_documents(repo_root, paths, label):
    documents = []
    for path in paths:
        file = repo_root / path
        if not file.is_file():
            raise PreconditionFailure(f"{label}: {path} does not exist")
        documents.append((path, file.read_text(encoding="utf-8")))
    return documents


def _implements(repo_root, component):
    paths = []
    for line in _body(_get(component, "interface_library")).splitlines():
        if line.startswith("Implements:"):
            paths += _BACKTICKED.findall(line)
    return _named_documents(repo_root, paths, "Implements")


def _target_interface(repo_root, component, slug, implements):
    text = _join(_interface_docs(repo_root, component, slug))
    return text + "".join(
        f"\n\n## Implements: {path}\n\n{document}" for path, document in implements
    )


def _type_owners(components):
    owners = {}
    for name in sorted(components):
        data = _get(components[name], "interface_data")
        for stem in sorted(data):
            owners.setdefault(stem, []).append((name, data[stem]))
    return owners


def _dependency_interfaces(repo_root, corpus, dependency_ids):
    """Each dependency's interface/ content, with one level of type resolution.

    Returns the entries and the rel paths of every type file appended.
    """
    components = _get(corpus, "components")
    owners = _type_owners(components)
    entries = {}
    type_paths = []
    for dependency_id in dependency_ids:
        slug = _slug(dependency_id)
        component = components[slug]
        texts = _interface_docs(repo_root, component, slug)
        owned = set(_get(component, "interface_data"))
        names = set(_IDENTIFIER.findall("\n".join(texts))) - owned
        for name in sorted(names):
            found = owners.get(name, [])
            if len(found) == 1:
                owner, doc = found[0]
                texts.append(
                    f"## Type: {name} (owned by comp-{owner})\n\n{_body(doc).strip()}"
                )
                type_paths.append(_get(doc, "rel_path"))
        entries[dependency_id] = _join(texts)
    return entries, type_paths


# --------------------------------------------------------------------------
# Asset kinds and test drivers (R-ASSEMBLE-016, R-ASSEMBLE-017)


def _declared_kinds(frontmatter):
    return sorted({item.split(":", 1)[0] for item in _get(frontmatter, "assets", [])})


def _declared_drivers(frontmatter):
    return sorted(_get(frontmatter, "drivers", []))


def _adapter(repo_root, prefix, name, label):
    rel = f"gen/{prefix}-{name}/{prefix}_{name.replace('-', '_')}.py"
    path = _resolve(repo_root, rel)
    if not path.is_file():
        raise PreconditionFailure(f"unknown {label}: {name}")
    return rel, path


def _adapters(repo_root, frontmatter):
    kinds = [
        (kind,) + _adapter(repo_root, "kind", kind, "asset kind")
        for kind in _declared_kinds(frontmatter)
    ]
    drivers = [
        (name,) + _adapter(repo_root, "driver", name, "test driver")
        for name in _declared_drivers(frontmatter)
    ]
    return kinds, drivers


def _guidance(rel, path, key):
    module = _load_path(Path(rel).stem, path)
    return _get(module.guidance(), key).strip()


# --------------------------------------------------------------------------
# Dependency usage cards (R-ASSEMBLE-011)


def _code_rel(component, slug):
    source = _get(_frontmatter(component), "source_path")
    if source:
        return source.rstrip("/")
    return f"gen/{slug}"


def _usage_card(repo_root, code_rel, slug):
    name = slug.replace("-", "_")
    path, package = _module_file(_resolve(repo_root, code_rel), name)
    if path is None:
        return ""
    module = _load_path(name, path, package)
    namespace = module.__dict__
    lines = [f"Importable as: `{name}` (module path `{code_rel}/`)."]
    for attr in sorted(namespace):
        obj = namespace[attr]
        if attr.startswith("_") or not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue
        owner = obj.__module__
        if owner != name and not owner.startswith(name + "."):
            continue
        try:
            signature = inspect.signature(obj)
        except (TypeError, ValueError):
            continue
        doc = (obj.__doc__ or "").strip().splitlines()
        line = f"- `{attr}{signature}`"
        if doc:
            line += f" -- {doc[0].strip()}"
        lines.append(line)
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Hashing (R-ASSEMBLE-007)


def _add(files, repo_root, rel, keep=None):
    path = repo_root / rel
    if path.is_file():
        data = path.read_bytes()
        files[rel] = data if keep is None else _cut(data, keep)


def _tree(repo_root, rel_dir, code):
    base = repo_root / rel_dir
    files = {}
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        parts = path.relative_to(base).parts
        if code and (path.name.startswith(".") or "__pycache__" in parts):
            continue
        if not code and path.suffix != ".md":
            continue
        files[f"{rel_dir}/{'/'.join(parts)}"] = path.read_bytes()
    return files


def _hash(mode, files):
    digest = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for rel in sorted(files):
        digest.update(rel.encode("utf-8") + b"\0" + files[rel] + b"\0")
    return "sha256:" + digest.hexdigest()


# --------------------------------------------------------------------------
# Entry points


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    """Assemble one component's full generation input as a `SpecBundle`."""
    repo_root = Path(repo_root)
    corpus = _lint_clean_corpus(repo_root)
    slug, component = _target(corpus, component_id)
    frontmatter = _frontmatter(component)
    components = _get(corpus, "components")
    comp_rel = f"specs/components/{slug}"

    implements = _implements(repo_root, component)
    kinds, drivers = _adapters(repo_root, frontmatter)

    root = _get(component, "root")
    requirements = _get(component, "requirements")
    spec = _join(
        [_cut(_body(root), _keep_target_section)]
        + [_body(requirements[key]) for key in sorted(requirements)]
    )
    interface = _target_interface(repo_root, component, slug, implements)
    interface += "".join(
        "\n\n## Asset kind: " + kind + "\n\n" + _guidance(rel, path, "generator")
        for kind, rel, path in kinds
    )
    constraints = _body(_get(component, "constraints")).strip()

    dependency_ids = list(_get(frontmatter, "depends_on", []))
    dependency_interfaces, type_paths = _dependency_interfaces(
        repo_root, corpus, dependency_ids
    )

    con = _graph(repo_root)
    dependency_context = {}
    dependency_usage = {}
    spec_files = {}
    dependency_files = {}
    for dependency_id in dependency_ids:
        dep_slug = _slug(dependency_id)
        row = con.execute(
            "SELECT purpose FROM component_context WHERE component_id = ?",
            [dependency_id],
        ).fetchone()
        dependency_context[dependency_id] = row[0].strip()
        code_rel = _code_rel(components[dep_slug], dep_slug)
        dependency_usage[dependency_id] = _usage_card(repo_root, code_rel, dep_slug)
        dep_rel = f"specs/components/{dep_slug}"
        _add(spec_files, repo_root, f"{dep_rel}/component.md", _keep_purpose_only)
        spec_files.update(_tree(repo_root, f"{dep_rel}/interface", False))
        dependency_files.update(_tree(repo_root, code_rel, True))

    var_docs = {
        _get(doc, "doc_id"): doc
        for doc in _get(corpus, "docs")
        if _get(doc, "doc_type") == "var"
    }
    bundle_vars = {}
    for var_id in _get(frontmatter, "uses_var", []):
        doc = var_docs[var_id]
        bundle_vars[var_id] = Path(_get(doc, "path")).read_text(encoding="utf-8").strip()
        _add(spec_files, repo_root, _get(doc, "rel_path"))

    glossary = _read_text(repo_root / "specs" / "glossary.md").strip()

    _add(spec_files, repo_root, f"{comp_rel}/component.md", _keep_target_section)
    _add(spec_files, repo_root, f"{comp_rel}/constraints.md")
    spec_files.update(_tree(repo_root, f"{comp_rel}/requirements", False))
    spec_files.update(_tree(repo_root, f"{comp_rel}/interface", False))
    for path, _document in implements:
        _add(spec_files, repo_root, path)
    for _name, rel, path in kinds + drivers:
        spec_files[rel] = path.read_bytes()
    for rel in type_paths:
        _add(spec_files, repo_root, rel)
    _add(spec_files, repo_root, "specs/glossary.md")

    hint_code = None
    if mode == "hint":
        gen_rel = f"gen/{slug}"
        hint_files = _tree(repo_root, gen_rel, True)
        spec_files.update(hint_files)
        hint_code = {
            rel[len(gen_rel) + 1:]: data.decode("utf-8", errors="replace")
            for rel, data in hint_files.items()
        }

    spec_only = {
        rel: data for rel, data in spec_files.items() if rel not in dependency_files
    }
    parts = {
        "spec": _hash(mode, spec_only),
        "dependency_code": _hash(mode, dependency_files),
    }
    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_hash(mode, {**spec_only, **dependency_files}),
        spec=spec,
        interface=interface,
        constraints=constraints,
        dependency_interfaces=dependency_interfaces,
        dependency_context=dependency_context,
        dependency_usage=dependency_usage,
        vars=bundle_vars,
        glossary=glossary,
        hint_code=hint_code,
        spec_bundle_parts=parts,
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    """Assemble one acceptance criterion's narrower `CriterionBundle`."""
    repo_root = Path(repo_root)
    corpus = _lint_clean_corpus(repo_root)
    slug, component = _target(corpus, component_id)
    frontmatter = _frontmatter(component)
    acceptance = _get(component, "acceptance")
    if criterion_id not in acceptance:
        raise UnknownId(f"unknown criterion id: {criterion_id}")

    implements = _implements(repo_root, component)
    kinds, drivers = _adapters(repo_root, frontmatter)

    con = _graph(repo_root)
    covers = con.execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' "
        "ORDER BY target_id",
        [criterion_id],
    ).fetchone()[0]
    requirement = _get(component, "requirements").get(covers)

    text = _read_text(repo_root / "specs" / "components" / slug / "testing.md")
    first_line = text.split("\n", 1)[0]
    uses_paths = _BACKTICKED.findall(first_line) if first_line.startswith("Uses:") else []
    uses = _named_documents(repo_root, uses_paths, "Uses")
    testing = (
        text
        + "".join(f"\n## Uses: {path}\n\n{document}" for path, document in uses)
        + "".join(
            f"\n## Asset kind: {kind}\n\n" + _guidance(rel, path, "test_author")
            for kind, rel, path in kinds
        )
        + "".join(
            f"\n## Test driver: {name}\n\n" + _guidance(rel, path, "test_author")
            for name, rel, path in drivers
        )
    )

    dependency_interfaces, _type_paths = _dependency_interfaces(
        repo_root, corpus, list(_get(frontmatter, "depends_on", []))
    )
    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=_body(acceptance[criterion_id]).strip(),
        requirement_text=_body(requirement).strip(),
        interface=_target_interface(repo_root, component, slug, implements),
        glossary=_read_text(repo_root / "specs" / "glossary.md").strip(),
        dependency_interfaces=dependency_interfaces,
        testing=testing,
    )


# --------------------------------------------------------------------------
# CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    options = {"mode": "cold", "repo-root": ".", "format": "text"}
    positional = []
    index = 0
    while index < len(args):
        token = args[index]
        index += 1
        if not token.startswith("-"):
            positional.append(token)
            continue
        name, has_value, value = token[2:].partition("=")
        if not token.startswith("--") or name not in options:
            return _usage_error(f"unknown argument: {token}")
        if not has_value:
            if index == len(args):
                return _usage_error(f"{token} needs a value")
            value = args[index]
            index += 1
        options[name] = value

    if not positional:
        return _usage_error("missing <component-id>")
    if len(positional) > 1:
        return _usage_error(f"unexpected argument: {positional[1]}")
    if options["mode"] not in ("cold", "hint"):
        return _usage_error(f"--mode must be cold or hint, not {options['mode']}")
    if options["format"] not in ("json", "text"):
        return _usage_error(f"--format must be json or text, not {options['format']}")

    try:
        bundle = assemble(positional[0], Path(options["repo-root"]), options["mode"])
    except UnknownId as exc:
        return _usage_error(str(exc))
    except PreconditionFailure as exc:
        print(f"precondition failure: {exc}", file=sys.stderr)
        return 1

    if options["format"] == "json":
        print(json.dumps(asdict(bundle), ensure_ascii=False, indent=2))
    else:
        print(f"component_id: {bundle.component_id}")
        print(f"mode: {options['mode']}")
        print(f"spec_bundle_hash: {bundle.spec_bundle_hash}")
        print(f"spec: {bundle.spec_bundle_parts['spec']}")
        print(f"dependency_code: {bundle.spec_bundle_parts['dependency_code']}")
        print(f"dependencies: {', '.join(bundle.dependency_interfaces)}")
    return 0
