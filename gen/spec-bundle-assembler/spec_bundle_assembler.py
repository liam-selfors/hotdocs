"""Spec Bundle Assembler: assembles a component's generation input (SpecBundle)
and a test author's narrower input (CriterionBundle) from the spec corpus."""

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

_TARGET_DROPPED = {"Rationale", "Open questions", "Change log"}
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICKED = re.compile(r"`([^`]+)`")
_USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)
_FLAGS = {"--mode": ("cold", "hint"), "--format": ("json", "text"), "--repo-root": None}


class PreconditionFailure(Exception):
    """The corpus does not allow a bundle to be assembled."""


class UnknownComponent(LookupError):
    """No component in the corpus has the requested id."""


class _MappingAccess:
    def __getitem__(self, key):
        if key in {f.name for f in dataclasses.fields(self)}:
            return getattr(self, key)
        raise KeyError(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default


@dataclass
class SpecBundle(_MappingAccess):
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
class CriterionBundle(_MappingAccess):
    component_id: str
    criterion_id: str
    covers: str
    criterion_text: str
    requirement_text: str
    interface: str
    glossary: str
    dependency_interfaces: dict = field(default_factory=dict)
    testing: str = ""


# --- generic helpers -------------------------------------------------------


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _body(doc):
    return "" if doc is None else _get(doc, "body")


def _join(parts):
    return "\n\n".join(s for s in (p.strip() for p in parts) if s)


def _sorted_docs(mapping):
    return sorted(mapping.values(), key=lambda d: _get(d, "rel_path"))


def _cut(data, drop):
    out = []
    skipping = False
    for line in data.splitlines(keepends=True):
        if line.startswith(b"## "):
            skipping = drop(line[3:].strip().decode("utf-8", "replace"))
        if not skipping:
            out.append(line)
    return b"".join(out)


def _drop_target(title):
    return title in _TARGET_DROPPED


def _drop_non_purpose(title):
    return title != "Purpose"


def _keep_all(title):
    return False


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


def _add(entries, repo_root, path, drop=_keep_all):
    if path.is_file():
        entries[path.relative_to(repo_root).as_posix()] = _cut(path.read_bytes(), drop)


def _digest(mode, entries):
    h = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for path in sorted(entries):
        h.update(path.encode("utf-8") + b"\0" + entries[path] + b"\0")
    return "sha256:" + h.hexdigest()


# --- module loading --------------------------------------------------------


def _tool_root():
    here = Path(__file__).resolve()
    for directory in here.parents:
        if directory.name == "gen":
            return directory.parent
    return None


def _module_file(directory, name):
    for path in (directory / name / "__init__.py", directory / f"{name}.py"):
        if path.is_file():
            return path
    return None


def _load_module(name, path):
    for key in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
        del sys.modules[key]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(slug, repo_root):
    rel = Path("gen") / slug
    directory = repo_root / rel
    if not directory.is_dir():
        directory = _tool_root() / rel
    name = slug.replace("-", "_")
    return _load_module(name, _module_file(directory, name))


def _adapter(repo_root, prefix, name, label):
    rel = f"gen/{prefix}-{name}/{prefix}_{name.replace('-', '_')}.py"
    path = repo_root / rel
    if not path.is_file():
        path = _tool_root() / rel
    if not path.is_file():
        raise PreconditionFailure(f"{label}: {name}")
    return rel, path


def _guidance(path, key):
    module = _load_module(path.stem, path)
    return _get(module.guidance(), key).strip()


# --- corpus access ---------------------------------------------------------


def _find(corpus, component_id):
    for slug, comp in _get(corpus, "components").items():
        if _get(_get(comp, "root"), "doc_id") == component_id:
            return slug, comp
    raise UnknownComponent(component_id)


def _prepare(component_id, repo_root):
    linter = _load_dependency("spec-linter", repo_root)
    gqe = _load_dependency("graph-query-engine", repo_root)
    corpus = linter.load_corpus(repo_root)
    slug, comp = _find(corpus, component_id)
    report = linter.lint(None, repo_root)
    failures = _get(report, "hard_failures")
    if failures:
        raise PreconditionFailure(
            f"corpus is not lint-clean: {failures} hard-fail finding(s)"
        )
    con = _get(corpus, "graph")
    gqe.load_views(con, repo_root)
    return corpus, slug, comp, con


def _frontmatter(comp):
    return _get(_get(comp, "root"), "frontmatter")


def _list(fm, key):
    return list(_get(fm, key) or [])


def _declared(fm, key):
    return sorted({str(item).split(":", 1)[0] for item in _list(fm, key)})


def _comp_dir(repo_root, slug):
    return repo_root / "specs" / "components" / slug


def _interface_parts(comp, comp_dir):
    parts = [_body(_get(comp, "interface_cli")), _body(_get(comp, "interface_library"))]
    parts += [_get(d, "body") for d in _sorted_docs(_get(comp, "interface_data"))]
    parts += [_get(d, "body") for d in _sorted_docs(_get(comp, "interface_guarantees"))]
    assets = sorted((comp_dir / "interface" / "assets").glob("*.md"), key=lambda p: p.name)
    parts += [p.read_text(encoding="utf-8") for p in assets]
    return parts


def _named_docs(repo_root, lines, label):
    docs = []
    for line in lines:
        if line.startswith(label + ":"):
            for rel in _BACKTICKED.findall(line):
                path = repo_root / rel
                if not path.is_file():
                    raise PreconditionFailure(f"{label}: {rel} does not exist")
                docs.append((rel, path))
    return docs


def _target_interface(comp, comp_dir, repo_root):
    implements = _named_docs(
        repo_root, _body(_get(comp, "interface_library")).splitlines(), "Implements"
    )
    text = _join(_interface_parts(comp, comp_dir)) + "".join(
        f"\n\n## Implements: {rel}\n\n{path.read_text(encoding='utf-8')}"
        for rel, path in implements
    )
    return text, implements


def _owners(corpus):
    owners = {}
    for comp in _get(corpus, "components").values():
        owner_id = _get(_get(comp, "root"), "doc_id")
        for stem, doc in _get(comp, "interface_data").items():
            owners.setdefault(stem, []).append((owner_id, doc))
    return owners


def _dependency_interfaces(corpus, fm, repo_root):
    owners = _owners(corpus)
    texts = {}
    type_paths = []
    for dep_id in _list(fm, "depends_on"):
        dslug, dcomp = _find(corpus, dep_id)
        parts = _interface_parts(dcomp, _comp_dir(repo_root, dslug))
        owned = set(_get(dcomp, "interface_data"))
        for name in sorted(set(_IDENT.findall("\n".join(parts))) - owned):
            found = owners.get(name, [])
            if len(found) == 1:
                owner_id, doc = found[0]
                parts.append(
                    f"## Type: {name} (owned by {owner_id})\n\n{_get(doc, 'body').strip()}"
                )
                type_paths.append(repo_root / _get(doc, "rel_path"))
        texts[dep_id] = _join(parts)
    return texts, type_paths


def _purpose(con, dep_id):
    row = con.execute(
        "SELECT purpose FROM component_context WHERE component_id = ?", [dep_id]
    ).fetchone()
    return (row[0] or "").strip()


def _code_dir(fm, slug, repo_root):
    source = _get(fm, "source_path")
    rel = source.rstrip("/") + "/" if source else f"gen/{slug}/"
    return rel, repo_root / rel


def _usage_card(name, rel, directory):
    path = _module_file(directory, name)
    if path is None:
        return ""
    module = _load_module(name, path)
    lines = [f"Importable as: `{name}` (module path `{rel}`)."]
    members = module.__dict__
    for attr in sorted(members):
        obj = members[attr]
        if attr.startswith("_") or not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue
        owner = getattr(obj, "__module__", "") or ""
        if owner != name and not owner.startswith(name + "."):
            continue
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            continue
        doc = (obj.__doc__ or "").strip().splitlines()
        line = f"- `{attr}{signature}`"
        if doc:
            line += " -- " + doc[0].strip()
        lines.append(line)
    return "\n".join(lines)


# --- public entry points ---------------------------------------------------


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    """Assemble the full generation input for one component."""
    repo_root = Path(repo_root)
    corpus, slug, comp, con = _prepare(component_id, repo_root)
    fm = _frontmatter(comp)
    root = _get(comp, "root")
    comp_dir = _comp_dir(repo_root, slug)
    spec_entries = {}
    code_entries = {}

    spec = _join(
        [_cut(_get(root, "body").encode("utf-8"), _drop_target).decode("utf-8")]
        + [_get(d, "body") for d in _sorted_docs(_get(comp, "requirements"))]
    )
    _add(spec_entries, repo_root, comp_dir / "component.md", _drop_target)
    _add(spec_entries, repo_root, comp_dir / "constraints.md")
    for path in _md_files(comp_dir / "requirements") + _md_files(comp_dir / "interface"):
        _add(spec_entries, repo_root, path)

    interface, implements = _target_interface(comp, comp_dir, repo_root)
    for _rel, path in implements:
        _add(spec_entries, repo_root, path)

    for kind in _declared(fm, "assets"):
        rel, path = _adapter(repo_root, "kind", kind, "unknown asset kind")
        interface += f"\n\n## Asset kind: {kind}\n\n" + _guidance(path, "generator")
        spec_entries[rel] = path.read_bytes()
    for name in _declared(fm, "drivers"):
        rel, path = _adapter(repo_root, "driver", name, "unknown test driver")
        spec_entries[rel] = path.read_bytes()

    dependency_interfaces, type_paths = _dependency_interfaces(corpus, fm, repo_root)
    for path in type_paths:
        _add(spec_entries, repo_root, path)

    dependency_context = {}
    dependency_usage = {}
    for dep_id in _list(fm, "depends_on"):
        dslug, dcomp = _find(corpus, dep_id)
        ddir = _comp_dir(repo_root, dslug)
        dependency_context[dep_id] = _purpose(con, dep_id)
        rel, code_dir = _code_dir(_frontmatter(dcomp), dslug, repo_root)
        dependency_usage[dep_id] = _usage_card(dslug.replace("-", "_"), rel, code_dir)
        _add(spec_entries, repo_root, ddir / "component.md", _drop_non_purpose)
        for path in _md_files(ddir / "interface"):
            _add(spec_entries, repo_root, path)
        for path in _code_files(code_dir):
            _add(code_entries, repo_root, path)

    var_texts = {}
    id_index = _get(corpus, "id_index")
    for var_id in _list(fm, "uses_var"):
        path = repo_root / _get(id_index[var_id], "rel_path")
        var_texts[var_id] = path.read_text(encoding="utf-8").strip()
        _add(spec_entries, repo_root, path)

    glossary_path = repo_root / "specs" / "glossary.md"
    glossary = glossary_path.read_text(encoding="utf-8").strip()
    _add(spec_entries, repo_root, glossary_path)

    hint_code = None
    if mode == "hint":
        target_code = repo_root / "gen" / slug
        hint_code = {}
        for path in _code_files(target_code):
            hint_code[path.relative_to(target_code).as_posix()] = path.read_text(
                encoding="utf-8"
            )
            _add(spec_entries, repo_root, path)

    for key in code_entries:
        spec_entries.pop(key, None)

    constraints = _body(_get(comp, "constraints")).strip()
    return SpecBundle(
        component_id=component_id,
        spec_bundle_hash=_digest(mode, {**spec_entries, **code_entries}),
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
            "spec": _digest(mode, spec_entries),
            "dependency_code": _digest(mode, code_entries),
        },
    )


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    """Assemble one acceptance criterion's test-authoring input."""
    repo_root = Path(repo_root)
    corpus, slug, comp, con = _prepare(component_id, repo_root)
    fm = _frontmatter(comp)
    comp_dir = _comp_dir(repo_root, slug)

    criterion = _get(comp, "acceptance")[criterion_id]
    covers = con.execute(
        "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' "
        "ORDER BY target_id",
        [criterion_id],
    ).fetchone()[0]
    requirement_text = _get(_get(comp, "requirements")[covers], "body").strip()

    interface, _implements = _target_interface(comp, comp_dir, repo_root)
    dependency_interfaces, _types = _dependency_interfaces(corpus, fm, repo_root)

    testing_path = comp_dir / "testing.md"
    testing = testing_path.read_text(encoding="utf-8") if testing_path.is_file() else ""
    uses = _named_docs(repo_root, testing.splitlines()[:1], "Uses")
    testing += "".join(
        f"\n## Uses: {rel}\n\n{path.read_text(encoding='utf-8')}" for rel, path in uses
    )
    for kind in _declared(fm, "assets"):
        _rel, path = _adapter(repo_root, "kind", kind, "unknown asset kind")
        testing += f"\n## Asset kind: {kind}\n\n" + _guidance(path, "test_author")
    for name in _declared(fm, "drivers"):
        _rel, path = _adapter(repo_root, "driver", name, "unknown test driver")
        testing += f"\n## Test driver: {name}\n\n" + _guidance(path, "test_author")

    glossary = (repo_root / "specs" / "glossary.md").read_text(encoding="utf-8").strip()
    return CriterionBundle(
        component_id=component_id,
        criterion_id=criterion_id,
        covers=covers,
        criterion_text=_get(criterion, "body").strip(),
        requirement_text=requirement_text,
        interface=interface,
        glossary=glossary,
        dependency_interfaces=dependency_interfaces,
        testing=testing,
    )


# --- CLI -------------------------------------------------------------------


class _UsageError(Exception):
    pass


def _parse(argv):
    opts = {"--mode": "cold", "--format": "text", "--repo-root": "."}
    positional = []
    i = 0
    while i < len(argv):
        token = argv[i]
        i += 1
        if token.startswith("--"):
            flag, eq, value = token.partition("=")
            if flag not in _FLAGS:
                raise _UsageError(f"unknown argument: {token}")
            if not eq:
                if i >= len(argv):
                    raise _UsageError(f"{flag} needs a value")
                value = argv[i]
                i += 1
            choices = _FLAGS[flag]
            if choices and value not in choices:
                raise _UsageError(f"{flag} must be one of {'|'.join(choices)}, not {value!r}")
            opts[flag] = value
        else:
            positional.append(token)
    if not positional:
        raise _UsageError("missing <component-id>")
    if len(positional) > 1:
        raise _UsageError(f"unexpected argument: {positional[1]}")
    return positional[0], opts


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        component_id, opts = _parse(argv)
    except _UsageError as exc:
        return _usage_error(str(exc))
    try:
        bundle = assemble(component_id, Path(opts["--repo-root"]), opts["--mode"])
    except UnknownComponent:
        return _usage_error(f"unknown component id: {component_id}")
    except PreconditionFailure as exc:
        print(f"precondition failure: {exc}", file=sys.stderr)
        return 1
    if opts["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle)))
    else:
        print(f"{bundle.component_id} {bundle.spec_bundle_hash}")
    return 0
