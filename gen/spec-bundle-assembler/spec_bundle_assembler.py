"""Spec bundle assembler: one component's generation input as one payload."""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import re
import sys
from pathlib import Path

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_TICKS = re.compile(r"`([^`]+)`")
_TARGET_DROP = ("Rationale", "Open questions", "Change log")
_USAGE = ("usage: hotdocs assemble <component-id> [--mode=cold|hint] "
          "[--repo-root=<dir>] [--format=json|text]")


class PreconditionFailure(Exception):
    """A refusal a requirement names; its str is the requirement's message."""


class _Mapping:
    def keys(self):
        return [f.name for f in dataclasses.fields(self)]

    def __getitem__(self, key):
        if key not in self.keys():
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return self[key] if key in self.keys() else default


@dataclasses.dataclass
class SpecBundle(_Mapping):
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
    indirect_code: dict = dataclasses.field(default_factory=dict)
    testing_hash: str = ""


@dataclasses.dataclass
class CriterionBundle(_Mapping):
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

def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _items(fm, key):
    return [str(v).strip().strip("'\"") for v in (_get(fm, key) or [])]


def _fm(comp):
    return _get(_get(comp, "root"), "frontmatter") or {}


def _body(doc):
    return _get(doc, "body") or ""


def _docs(dct):
    return sorted((dct or {}).values(), key=lambda d: _get(d, "rel_path"))


def _join(parts):
    return "\n\n".join(t.strip() for t in parts if t.strip())


def _text(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _keep_target(name):
    return name not in _TARGET_DROP


def _keep_purpose(name):
    return name == "Purpose"


def _cut(data, keep):
    marker = "## " if isinstance(data, str) else b"## "
    out, on = [], True
    for line in data.splitlines(keepends=True):
        if line.startswith(marker):
            name = line[3:].strip()
            on = keep(name if isinstance(name, str) else name.decode("utf-8", "replace"))
        if on:
            out.append(line)
    return data[:0].join(out)


def _tool_root():
    return next(d for d in Path(__file__).resolve().parents if d.name == "gen").parent


def _load_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _module_file(directory, module):
    single = directory / f"{module}.py"
    return single if single.is_file() else directory / module / "__init__.py"


def _load_dep(repo_root, slug):
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    module = slug.replace("-", "_")
    return _load_path(module, _module_file(directory, module))


def _code_files(directory):
    directory = Path(directory)
    return sorted(
        (p for p in directory.rglob("*")
         if p.is_file() and not p.name.startswith(".")
         and "__pycache__" not in p.relative_to(directory).parts),
        key=lambda p: p.as_posix())


def _md_files(directory):
    return sorted((p for p in Path(directory).rglob("*.md") if p.is_file()),
                  key=lambda p: p.as_posix())


def _digest(mode, items):
    h = hashlib.sha256(mode.encode("utf-8") + b"\0")
    for path, data in sorted(items):
        h.update(path.encode("utf-8") + b"\0" + data + b"\0")
    return "sha256:" + h.hexdigest()


def _put(entries, rel, data, code=False):
    entries[rel] = (data, code or entries.get(rel, (b"", False))[1])


def _add(entries, rel, path, code=False, keep=None):
    if path.is_file():
        data = path.read_bytes()
        _put(entries, rel, _cut(data, keep) if keep else data, code)


def _closure(comps, start):
    seen, todo = [], list(start)
    while todo:
        slug = todo.pop(0)
        comp = comps.get(slug)
        if slug in seen or comp is None:
            continue
        seen.append(slug)
        todo += [_slug(d) for d in _items(_fm(comp), "depends_on") if ":" not in d]
    return seen


def _in_scope(file, scope):
    return (not file or file in ("specs/glossary.md", "SPEC_GUIDELINES.md")
            or file.startswith(("specs/architecture/", *scope)))


def _purpose(corpus, component_id):
    row = _get(corpus, "graph").execute(
        "SELECT purpose FROM component_context WHERE component_id = ?",
        [component_id]).fetchone()
    return ((row or [None])[0] or "").strip()


def _symbol_lines(module):
    lines = []
    for name in sorted(vars(module)):
        obj = getattr(module, name)
        owner = getattr(obj, "__module__", None) or ""
        if (name.startswith("_")
                or not (inspect.isfunction(obj) or inspect.isclass(obj))
                or not (owner == module.__name__ or owner.startswith(module.__name__ + "."))):
            continue
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            continue
        doc = (obj.__doc__ or "").strip().splitlines()
        lines.append(f"- `{name}{signature}`" + (f" -- {doc[0].strip()}" if doc else ""))
    return lines


def _upstream_card(upstream_root, name, slug):
    module = f"{name.replace('-', '_')}__{slug.replace('-', '_')}"
    head = f"Importable as: `{module}` (module path `gen/{name}--{slug}/`)."
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        real = slug.replace("-", "_")
        lines = _symbol_lines(_load_path(real, _module_file(upstream_root / "gen" / slug, real)))
    except Exception:
        lines = []
    finally:
        sys.dont_write_bytecode = saved
    return "\n".join([head, *lines])


# ---------------------------------------------------------------- context

class _Ctx:
    def __init__(self, component_id, repo_root):
        self.component_id = component_id
        self.root = Path(repo_root)
        self.tool = _tool_root()
        self.slug = _slug(component_id)
        self.cdir = self.root / "specs" / "components" / self.slug
        _load_dep(self.root, "graph-query-engine")
        linter = _load_dep(self.root, "spec-linter")
        self.corpus = linter.load_corpus(self.root)
        self.comps = _get(self.corpus, "components")
        self.comp = self.comps[self.slug]
        self.fm = _fm(self.comp)
        self.deps = _items(self.fm, "depends_on")
        self._lint(linter)
        self.upstream = self._upstreams(linter)
        self.kinds = [
            (k, *self._adapter(f"gen/kind-{k}/kind_{k.replace('-', '_')}.py",
                               f"unknown asset kind: {k}"))
            for k in sorted({i.split(":", 1)[0].strip() for i in _items(self.fm, "assets")})]
        self.drivers = [
            (n, *self._adapter(f"gen/driver-{n}/driver_{n.replace('-', '_')}.py",
                               f"unknown test driver: {n}"))
            for n in sorted(_items(self.fm, "drivers"))]

    def _lint(self, linter):
        scope = [f"specs/components/{s}/" for s in _closure(self.comps, [self.slug])]
        bad = [f for f in _get(linter.lint(None, self.root), "findings")
               if _get(f, "severity") == "fail" and _in_scope(_get(f, "file"), scope)]
        if bad:
            first = bad[0]
            message = (f"corpus is not lint-clean: {_get(first, 'file')}:{_get(first, 'line')}: "
                       f"{_get(first, 'rule_id')}: {_get(first, 'message')}")
            if len(bad) > 1:
                message += f" (and {len(bad) - 1} more)"
            raise PreconditionFailure(message)

    def _upstreams(self, linter):
        qualified = [d for d in self.deps if ":" in d]
        if not qualified:
            return {}
        uplink = _load_dep(self.root, "upstream-linker")
        try:
            resolved = uplink.resolve(self.root)
        except Exception as exc:
            raise PreconditionFailure(str(exc)) from exc
        out = {}
        for qid in qualified:
            name, cid = qid.split(":", 1)
            entry = _get(resolved, name)
            if entry is None:
                raise PreconditionFailure(f"{qid}: hotdocs.toml declares no upstream {name}")
            upstream_root = Path(_get(entry, "root"))
            if not (upstream_root / "specs" / "components" / _slug(cid) / "component.md").is_file():
                raise PreconditionFailure(f"{qid}: upstream {name} has no component {cid}")
            if name not in out:
                out[name] = (upstream_root, linter.load_corpus(upstream_root))
        return out

    def _adapter(self, rel, message):
        path = self.root / rel
        if not path.is_file():
            path = self.tool / rel
        if not path.is_file():
            raise PreconditionFailure(message)
        module = _load_path(Path(rel).stem, path)
        return rel, path.read_bytes(), module.guidance()

    def _interface(self, comp, cdir):
        docs = [_get(comp, "interface_cli"), _get(comp, "interface_library"),
                *_docs(_get(comp, "interface_data")),
                *_docs(_get(comp, "interface_guarantees"))]
        assets = sorted((cdir / "interface" / "assets").glob("*.md"), key=lambda p: p.name)
        return _join([_body(d) for d in docs] + [p.read_text(encoding="utf-8") for p in assets])

    def _implements(self):
        out, paths = "", []
        for line in _body(_get(self.comp, "interface_library")).splitlines():
            if line.startswith("Implements:"):
                paths += _TICKS.findall(line)
        for rel in paths:
            path = self.root / rel
            if not path.is_file():
                raise PreconditionFailure(f"Implements: {rel} does not exist")
            out += f"\n\n## Implements: {rel}\n\n" + path.read_text(encoding="utf-8")
        return out, paths

    def _dep_source(self, dep):
        if ":" in dep:
            name, cid = dep.split(":", 1)
            upstream_root, corpus = self.upstream[name]
            return corpus, upstream_root, _slug(cid), f"upstream/{name}/"
        return self.corpus, self.root, _slug(dep), ""

    def _dep_interface(self, corpus, base, slug):
        comps = _get(corpus, "components")
        comp = comps[slug]
        text = self._interface(comp, base / "specs" / "components" / slug)
        own = _get(comp, "interface_data") or {}
        owners = {}
        for owner, other in comps.items():
            for name, doc in (_get(other, "interface_data") or {}).items():
                owners.setdefault(name, []).append((owner, doc))
        parts, types = [text], []
        for ident in sorted(set(_IDENT.findall(text)) - set(own)):
            found = owners.get(ident, [])
            if len(found) == 1:
                owner, doc = found[0]
                parts.append(f"## Type: {ident} (owned by comp-{owner})\n\n{_body(doc)}")
                types.append(doc)
        return _join(parts), types

    def _code_dir(self, slug):
        source_path = _get(_fm(self.comps[slug]), "source_path")
        rel = f"{str(source_path).rstrip('/')}/" if source_path else f"gen/{slug}/"
        return self.root / rel, rel

    def _local_card(self, slug):
        directory, rel = self._code_dir(slug)
        module = slug.replace("-", "_")
        path = _module_file(directory, module)
        if not path.is_file():
            return ""
        lines = _symbol_lines(_load_path(module, path))
        return "\n".join([f"Importable as: `{module}` (module path `{rel}`).", *lines])

    def _fixtures(self):
        return sorted((p for p in (self.cdir / "acceptance" / "fixtures").glob("*.py") if p.is_file()),
                      key=lambda p: p.name)

    def _testing(self):
        path = self.cdir / "testing.md"
        digest = hashlib.sha256()
        text, uses = "", []
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            first = text.split("\n", 1)[0]
            names = _TICKS.findall(first) if first.startswith("Uses:") else []
            digest.update(f"specs/components/{self.slug}/testing.md".encode("utf-8")
                          + b"\0" + path.read_bytes() + b"\0")
            for rel in names:
                used = self.root / rel
                if not used.is_file():
                    raise PreconditionFailure(f"Uses: {rel} does not exist")
                digest.update(rel.encode("utf-8") + b"\0" + used.read_bytes() + b"\0")
                uses.append((rel, used.read_text(encoding="utf-8")))
        return text, uses, "sha256:" + digest.hexdigest()

    def _rel(self, path):
        return path.relative_to(self.root).as_posix()

    def spec_bundle(self, mode):
        root, cdir, entries = self.root, self.cdir, {}
        _add(entries, self._rel(cdir / "component.md"), cdir / "component.md", keep=_keep_target)
        _add(entries, self._rel(cdir / "constraints.md"), cdir / "constraints.md")
        for sub in ("requirements", "interface", "acceptance"):
            for path in _md_files(cdir / sub):
                _add(entries, self._rel(path), path)
        for path in self._fixtures():
            _add(entries, self._rel(path), path)
        implements, paths = self._implements()
        for rel in paths:
            _add(entries, rel, root / rel)
        for _, rel, data, _ in self.kinds + self.drivers:
            _put(entries, rel, data)

        interfaces, context, usage = {}, {}, {}
        for dep in self.deps:
            corpus, base, slug, prefix = self._dep_source(dep)
            interfaces[dep], types = self._dep_interface(corpus, base, slug)
            context[dep] = _purpose(corpus, f"comp-{slug}")
            ddir = base / "specs" / "components" / slug
            _add(entries, prefix + (ddir / "component.md").relative_to(base).as_posix(),
                 ddir / "component.md", keep=_keep_purpose)
            for path in _md_files(ddir / "interface"):
                _add(entries, prefix + path.relative_to(base).as_posix(), path)
            for doc in types:
                _add(entries, prefix + _get(doc, "rel_path"), Path(_get(doc, "path")))
            if prefix:
                usage[dep] = _upstream_card(base, dep.split(":", 1)[0], slug)
                code_dir = base / "gen" / slug
            else:
                usage[dep] = self._local_card(slug)
                code_dir = self._code_dir(slug)[0]
            for path in _code_files(code_dir):
                _add(entries, prefix + path.relative_to(base).as_posix(), path, code=True)

        var_texts = {}
        for vid in _items(self.fm, "uses_var"):
            doc = _get(self.corpus, "id_index")[vid]
            path = Path(_get(doc, "path"))
            var_texts[vid] = path.read_text(encoding="utf-8")
            _add(entries, _get(doc, "rel_path"), path)
        glossary_path = root / "specs" / "glossary.md"
        _add(entries, "specs/glossary.md", glossary_path)

        hint = None
        if mode == "hint":
            gdir = root / "gen" / self.slug
            hint = {}
            for path in _code_files(gdir):
                hint[path.relative_to(gdir).as_posix()] = path.read_text(encoding="utf-8")
                _add(entries, self._rel(path), path)

        direct = {_slug(d) for d in self.deps if ":" not in d}
        indirect = {}
        for slug in _closure(self.comps, [self.slug]):
            if slug != self.slug and slug not in direct:
                indirect[slug] = _digest(mode, [(self._rel(p), p.read_bytes())
                                                for p in _code_files(self._code_dir(slug)[0])])

        spec = _join([_cut(_body(_get(self.comp, "root")), _keep_target),
                      *(_body(d) for d in _docs(_get(self.comp, "requirements")))])
        interface = (self._interface(self.comp, cdir) + implements
                     + "".join(f"\n\n## Asset kind: {k}\n\n{_get(g, 'generator').strip()}"
                               for k, _, _, g in self.kinds))
        return SpecBundle(
            component_id=self.component_id,
            spec_bundle_hash=_digest(mode, [(k, v[0]) for k, v in entries.items()]),
            spec=spec,
            interface=interface,
            constraints=_join([_body(_get(self.comp, "constraints"))]),
            dependency_interfaces=interfaces,
            dependency_context=context,
            dependency_usage=usage,
            vars=var_texts,
            glossary=_text(glossary_path),
            hint_code=hint,
            spec_bundle_parts={
                "spec": _digest(mode, [(k, v[0]) for k, v in entries.items() if not v[1]]),
                "dependency_code": _digest(mode, [(k, v[0]) for k, v in entries.items() if v[1]]),
            },
            indirect_code=indirect,
            testing_hash=self._testing()[2],
        )

    def criterion(self, criterion_id):
        doc = _get(self.comp, "acceptance")[criterion_id]
        covers = _get(self.corpus, "graph").execute(
            "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'covers' "
            "ORDER BY target_id", [criterion_id]).fetchone()[0]
        requirement = _body(_get(self.comp, "requirements")[covers]).strip()
        dependencies = {}
        for dep in self.deps + _items(self.fm, "context_interfaces"):
            corpus, base, slug, _ = self._dep_source(dep)
            dependencies[dep] = self._dep_interface(corpus, base, slug)[0]
        text, uses, _ = self._testing()
        fixtures = {p.stem: p.read_text(encoding="utf-8") for p in self._fixtures()}
        testing = (text
                   + "".join(f"\n## Uses: {u}\n\n{t}" for u, t in uses)
                   + "".join(f"\n## Asset kind: {k}\n\n{_get(g, 'test_author').strip()}"
                             for k, _, _, g in self.kinds)
                   + "".join(f"\n## Test driver: {n}\n\n{_get(g, 'test_author').strip()}"
                             for n, _, _, g in self.drivers)
                   + "".join(f"\n## Fixture: hotdocs_fixtures.{n}\n\nImport it; never copy it.\n\n{t}"
                             for n, t in fixtures.items()))
        implements, _ = self._implements()
        return CriterionBundle(
            component_id=self.component_id,
            criterion_id=criterion_id,
            covers=covers,
            criterion_text=_body(doc).strip(),
            requirement_text=requirement,
            interface=self._interface(self.comp, self.cdir) + implements,
            glossary=_text(self.root / "specs" / "glossary.md"),
            dependency_interfaces=dependencies,
            testing=testing,
            fixtures=fixtures,
        )


# ---------------------------------------------------------------- public API

def assemble(component_id, repo_root, mode="cold"):
    """Assemble the component's SpecBundle."""
    return _Ctx(component_id, repo_root).spec_bundle(mode)


def assemble_criterion(component_id, criterion_id, repo_root):
    """Assemble one acceptance criterion's CriterionBundle."""
    return _Ctx(component_id, repo_root).criterion(criterion_id)


def criterion_headers(component_id, repo_root):
    """Map each generated-test criterion id to its criterion header line."""
    ctx = _Ctx(component_id, repo_root)
    out = {}
    for criterion_id, doc in _get(ctx.comp, "acceptance").items():
        if any(line.strip() == "Kind: generated-test" for line in _body(doc).splitlines()):
            bundle = ctx.criterion(criterion_id)
            payload = json.dumps(
                {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface",
                                        "glossary", "testing")},
                sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            out[criterion_id] = ("# hotdocs-criterion: sha256:"
                                 + hashlib.sha256(payload.encode("utf-8")).hexdigest())
    return out


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    """`hotdocs assemble` command line."""
    args = list(sys.argv[1:] if argv is None else argv)
    opts = {"--mode": "cold", "--repo-root": ".", "--format": "text"}
    positional = []
    i = 0
    while i < len(args):
        arg = args[i]
        i += 1
        flag, eq, value = arg.partition("=")
        if flag in opts:
            if not eq:
                if i == len(args):
                    return _usage_error(f"{flag} needs a value")
                value = args[i]
                i += 1
            opts[flag] = value
        elif arg.startswith("-") or positional:
            return _usage_error(f"unknown argument {arg}")
        else:
            positional.append(arg)
    if not positional:
        return _usage_error("missing <component-id>")
    if opts["--mode"] not in ("cold", "hint"):
        return _usage_error(f"bad --mode {opts['--mode']}")
    if opts["--format"] not in ("json", "text"):
        return _usage_error(f"bad --format {opts['--format']}")
    root = Path(opts["--repo-root"])
    component_id = positional[0]
    if not (root / "specs" / "components" / _slug(component_id) / "component.md").is_file():
        return _usage_error(f"unknown component id {component_id}")
    try:
        bundle = assemble(component_id, root, opts["--mode"])
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if opts["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle), ensure_ascii=False))
    else:
        print(f"{bundle.component_id} {bundle.spec_bundle_hash}")
    return 0
