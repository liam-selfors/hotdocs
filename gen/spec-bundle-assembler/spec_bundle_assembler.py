"""Spec Bundle Assembler: assembles a component's generation input.

One assembly implementation, shared by canonical generation and hint-mode
previews (`SpecBundle`), and by test authoring (`CriterionBundle`).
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

_DROPPED = ("Rationale", "Open questions", "Change log")
_IDENT = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_]*")
_TICKED = re.compile(r"`([^`]+)`")
USAGE = (
    "usage: hotdocs assemble <component-id> [--mode=cold|hint] "
    "[--repo-root=<dir>] [--format=json|text]"
)


class PreconditionFailure(Exception):
    """Raised for every refusal the requirements name."""


class _UnknownComponent(KeyError):
    """The component id names no component of the corpus."""


class _BundleMapping:
    def __getitem__(self, key):
        if key not in {f.name for f in dataclasses.fields(self)}:
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default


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
    indirect_code: dict = field(default_factory=dict)
    testing_hash: str = ""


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
    fixtures: dict = field(default_factory=dict)


# --------------------------------------------------------------------------
# helpers


def _get(obj, name, default=None):
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _unquote(text):
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _frontmatter(comp):
    return _get(_get(comp, "root"), "frontmatter") or {}


def _list(fm, key):
    return [_unquote(str(item).strip()) for item in (_get(fm, key) or [])]


def _join(texts):
    return "\n\n".join(t.strip() for t in texts if t.strip())


def _read_text(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _cut(text, keep):
    out = []
    keeping = True
    for line in text.splitlines(keepends=True):
        if line.startswith("## "):
            keeping = keep(line[3:].strip())
        if keeping:
            out.append(line)
    return "".join(out)


def _digest(mode, items):
    h = hashlib.sha256()
    h.update(mode.encode("utf-8") + b"\0")
    for path in sorted(items):
        h.update(path.encode("utf-8") + b"\0" + items[path] + b"\0")
    return "sha256:" + h.hexdigest()


def _add_file(out, root, rel, prefix=""):
    path = root / rel
    if path.is_file():
        out[prefix + rel] = path.read_bytes()


def _add_tree(out, root, rel_dir, pattern, prefix=""):
    for path in sorted((root / rel_dir).rglob(pattern)):
        if path.is_file():
            out[prefix + path.relative_to(root).as_posix()] = path.read_bytes()


def _code_files(root, rel_dir, prefix):
    out = {}
    directory = root / rel_dir
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory)
        if path.is_file() and not path.name.startswith(".") and "__pycache__" not in rel.parts:
            out[prefix + path.relative_to(root).as_posix()] = path.read_bytes()
    return out


def _interface_text(comp, root, slug):
    data = _get(comp, "interface_data") or {}
    guarantees = _get(comp, "interface_guarantees") or {}
    bodies = [
        _get(_get(comp, "interface_cli"), "body") or "",
        _get(_get(comp, "interface_library"), "body") or "",
    ]
    bodies += [_get(data[k], "body") or "" for k in sorted(data)]
    bodies += [_get(guarantees[k], "body") or "" for k in sorted(guarantees)]
    assets = root / "specs" / "components" / slug / "interface" / "assets"
    bodies += [p.read_text(encoding="utf-8") for p in sorted(assets.glob("*.md")) if p.is_file()]
    return _join(bodies)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _module_location(directory, module):
    package = directory / module
    if (package / "__init__.py").is_file():
        return package
    single = directory / f"{module}.py"
    if single.is_file():
        return single
    return None


def _load_path(name, location):
    location = Path(location)
    for key in [k for k in sys.modules if k.startswith(name + ".")]:
        del sys.modules[key]
    if location.is_dir():
        spec = importlib.util.spec_from_file_location(
            name, location / "__init__.py", submodule_search_locations=[str(location)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, location)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(repo_root, slug):
    module = slug.replace("-", "_")
    directory = repo_root / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    return _load_path(module, _module_location(directory, module))


def _card(module_name, directory, location, load_name):
    lines = [f"Importable as: `{module_name}` (module path `{directory}`)."]
    try:
        module = _load_path(load_name, location)
    except Exception:
        return lines[0]
    own = module.__name__
    for name, obj in sorted(vars(module).items()):
        if name.startswith("_"):
            continue
        if not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue
        owner = getattr(obj, "__module__", "") or ""
        if owner != own and not owner.startswith(own + "."):
            continue
        try:
            signature = str(inspect.signature(obj))
        except Exception:
            continue
        line = f"- `{name}{signature}`"
        doc = (obj.__doc__ or "").strip()
        if doc:
            line += " -- " + doc.splitlines()[0].strip()
        lines.append(line)
    return "\n".join(lines)


def _upstream_card(name, slug, root):
    slug_ = slug.replace("-", "_")
    module = f"{name.replace('-', '_')}__{slug_}"
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        return _card(module, f"gen/{name}--{slug}/", _module_location(root / "gen" / slug, slug_), module)
    finally:
        sys.dont_write_bytecode = old


def _blocks(file, slugs):
    if not file:
        return True
    file = str(file)
    return (
        file in ("specs/glossary.md", "SPEC_GUIDELINES.md")
        or file.startswith("specs/architecture/")
        or any(file.startswith(f"specs/components/{s}/") for s in slugs)
    )


def _header(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# one call's state


class _Context:
    def __init__(self, component_id, repo_root):
        self.component_id = component_id
        self.repo_root = Path(repo_root)
        self.slug = component_id.removeprefix("comp-")
        self._deps = {}
        self._indexes = {}
        self._covers = None
        self.adapter_files = {}
        self.linter = _load_dependency(self.repo_root, "spec-linter")
        self.corpus = self.linter.load_corpus(self.repo_root)
        self.components = _get(self.corpus, "components") or {}
        if self.slug not in self.components:
            raise _UnknownComponent(component_id)
        self.comp = self.components[self.slug]
        fm = _frontmatter(self.comp)
        self.deps = _list(fm, "depends_on")
        self.context_interfaces = _list(fm, "context_interfaces")
        self._check_lint()
        self._resolve_upstreams()

        self.kinds = []
        for kind in sorted({a.split(":", 1)[0].strip() for a in _list(fm, "assets")}):
            guide = self._adapter("kind", kind, f"unknown asset kind: {kind}").guidance()
            self.kinds.append((kind, _get(guide, "generator").strip(), _get(guide, "test_author").strip()))
        self.drivers = []
        for name in sorted(set(_list(fm, "drivers"))):
            guide = self._adapter("driver", name, f"unknown test driver: {name}").guidance()
            self.drivers.append((name, _get(guide, "test_author").strip()))

        root = self.repo_root
        self.implements = []
        library = _get(_get(self.comp, "interface_library"), "body") or ""
        for line in library.splitlines():
            if line.startswith("Implements:"):
                for path in _TICKED.findall(line):
                    if not (root / path).is_file():
                        raise PreconditionFailure(f"Implements: {path} does not exist")
                    self.implements.append((path, (root / path).read_text(encoding="utf-8")))
        self.interface = _interface_text(self.comp, root, self.slug) + "".join(
            f"\n\n## Implements: {path}\n\n{text}" for path, text in self.implements
        )

        self.testing_text = _read_text(root / f"specs/components/{self.slug}/testing.md")
        first = (self.testing_text.splitlines() or [""])[0]
        self.uses = []
        for path in _TICKED.findall(first) if first.startswith("Uses:") else []:
            if not (root / path).is_file():
                raise PreconditionFailure(f"Uses: {path} does not exist")
            self.uses.append((path, (root / path).read_text(encoding="utf-8")))

        fixtures_dir = root / "specs" / "components" / self.slug / "acceptance" / "fixtures"
        self.fixtures = [
            (p.stem, p.read_text(encoding="utf-8")) for p in sorted(fixtures_dir.glob("*.py")) if p.is_file()
        ]
        self.testing = (
            self.testing_text
            + "".join(f"\n## Uses: {path}\n\n{doc}" for path, doc in self.uses)
            + "".join(f"\n## Asset kind: {kind}\n\n{ta}" for kind, _gen, ta in self.kinds)
            + "".join(f"\n## Test driver: {name}\n\n{ta}" for name, ta in self.drivers)
            + "".join(
                f"\n## Fixture: hotdocs_fixtures.{name}\n\nImport it; never copy it.\n\n{src}"
                for name, src in self.fixtures
            )
        )
        self.glossary = _read_text(root / "specs" / "glossary.md").strip()

    # -- preconditions

    def _closure(self):
        seen, stack = [], [self.slug]
        while stack:
            slug = stack.pop()
            if slug not in seen:
                seen.append(slug)
                stack += [
                    d.removeprefix("comp-")
                    for d in _list(_frontmatter(self.components.get(slug)), "depends_on")
                    if ":" not in d
                ]
        return seen

    def _check_lint(self):
        slugs = self._closure()
        report = self.linter.lint(None, self.repo_root)
        blocking = [
            f
            for f in (_get(report, "findings") or [])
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

    def _resolve_upstreams(self):
        self.upstream_roots = {}
        self.upstream_corpora = {}
        qualified = [d for d in self.deps if ":" in d]
        if not qualified:
            return
        linker = _load_dependency(self.repo_root, "upstream-linker")
        try:
            resolved = linker.resolve(self.repo_root)
        except Exception as exc:
            raise PreconditionFailure(str(exc)) from exc
        for qid in qualified:
            name, _, rest = qid.partition(":")
            slug = rest.removeprefix("comp-")
            entry = _get(resolved, name)
            if entry is None:
                raise PreconditionFailure(f"{qid}: hotdocs.toml declares no upstream {name}")
            root = Path(_get(entry, "root"))
            if not (root / "specs" / "components" / slug / "component.md").is_file():
                raise PreconditionFailure(f"{qid}: upstream {name} has no component comp-{slug}")
            if name not in self.upstream_corpora:
                self.upstream_roots[name] = root
                self.upstream_corpora[name] = self.linter.load_corpus(root)

    def _adapter(self, family, name, message):
        module = f"{family}_{name.replace('-', '_')}"
        rel = f"gen/{family}-{name}/{module}.py"
        path = self.repo_root / rel
        if not path.is_file():
            path = _tool_root() / rel
        if not path.is_file():
            raise PreconditionFailure(message)
        self.adapter_files[rel] = path.read_bytes()
        return _load_path(module, path)

    # -- dependencies

    def _type_index(self, root, components):
        key = str(root)
        if key not in self._indexes:
            index = {}
            for name in sorted(components):
                for type_name in _get(components[name], "interface_data") or {}:
                    index.setdefault(type_name, []).append(name)
            self._indexes[key] = index
        return self._indexes[key]

    def _dep(self, dep_id):
        if dep_id in self._deps:
            return self._deps[dep_id]
        if ":" in dep_id:
            name, _, rest = dep_id.partition(":")
            slug = rest.removeprefix("comp-")
            root = self.upstream_roots[name]
            corpus = self.upstream_corpora[name]
            prefix = f"upstream/{name}/"
            code_rel = f"gen/{slug}/"
            usage = _upstream_card(name, slug, root)
        else:
            slug = dep_id.removeprefix("comp-")
            root = self.repo_root
            corpus = self.corpus
            prefix = ""
            source = _get(_frontmatter(self.components[slug]), "source_path")
            code_rel = (str(source).rstrip("/") + "/") if source else f"gen/{slug}/"
            module = slug.replace("-", "_")
            location = _module_location(root / code_rel, module)
            usage = _card(module, code_rel, location, module) if location else ""
        components = _get(corpus, "components") or {}
        comp = components[slug]
        own = _interface_text(comp, root, slug)
        owned = set(_get(comp, "interface_data") or {})
        index = self._type_index(root, components)
        cm_rel = f"specs/components/{slug}/component.md"
        spec_files = {
            prefix + cm_rel: _cut((root / cm_rel).read_bytes().decode("utf-8"), lambda n: n == "Purpose").encode(
                "utf-8"
            )
        }
        _add_tree(spec_files, root, f"specs/components/{slug}/interface", "*.md", prefix)
        text = own
        for type_name in sorted(set(_IDENT.findall(own)) - owned):
            owners = index.get(type_name, [])
            if len(owners) == 1:
                owner = owners[0]
                type_doc = (_get(components[owner], "interface_data") or {})[type_name]
                text += f"\n\n## Type: {type_name} (owned by comp-{owner})\n\n" + (
                    _get(type_doc, "body") or ""
                ).strip()
                _add_file(spec_files, root, f"specs/components/{owner}/interface/data/{type_name}.md", prefix)
        row = _get(corpus, "graph").execute(
            "SELECT purpose FROM component_context WHERE component_id = ?", ["comp-" + slug]
        ).fetchone()
        purpose = ((row or [None])[0] or "").strip()
        entry = {
            "interface": text,
            "purpose": purpose,
            "usage": usage,
            "spec_files": spec_files,
            "code_files": _code_files(root, code_rel, prefix),
        }
        self._deps[dep_id] = entry
        return entry

    def _indirect(self, mode):
        direct = [d.removeprefix("comp-") for d in self.deps if ":" not in d]
        seen = {self.slug, *direct}
        reached = []
        queue = list(direct)
        while queue:
            slug = queue.pop(0)
            for dep in _list(_frontmatter(self.components.get(slug)), "depends_on"):
                if ":" in dep:
                    continue
                target = dep.removeprefix("comp-")
                if target not in seen:
                    seen.add(target)
                    reached.append(target)
                    queue.append(target)
        result = {}
        for slug in sorted(reached):
            source = _get(_frontmatter(self.components.get(slug)), "source_path")
            code_rel = (str(source).rstrip("/") + "/") if source else f"gen/{slug}/"
            result[slug] = _digest(mode, _code_files(self.repo_root, code_rel, ""))
        return result

    def _testing_hash(self):
        h = hashlib.sha256()
        rel = f"specs/components/{self.slug}/testing.md"
        paths = ([rel] if (self.repo_root / rel).is_file() else []) + [p for p, _doc in self.uses]
        for path in paths:
            h.update(path.encode("utf-8") + b"\0" + (self.repo_root / path).read_bytes() + b"\0")
        return "sha256:" + h.hexdigest()

    def _cover_map(self):
        if self._covers is None:
            rows = _get(self.corpus, "graph").execute(
                "SELECT source_id, target_id FROM edges WHERE edge_type = 'covers' ORDER BY source_id, target_id"
            ).fetchall()
            self._covers = {}
            for source, target in rows:
                self._covers.setdefault(source, target)
        return self._covers

    # -- bundles

    def spec_bundle(self, mode):
        root = self.repo_root
        base = f"specs/components/{self.slug}/"
        keep = lambda name: name not in _DROPPED  # noqa: E731
        spec_files = {
            base + "component.md": _cut((root / base / "component.md").read_bytes().decode("utf-8"), keep).encode(
                "utf-8"
            )
        }
        _add_file(spec_files, root, base + "constraints.md")
        for sub in ("requirements", "interface", "acceptance"):
            _add_tree(spec_files, root, base + sub, "*.md")
        for name, _src in self.fixtures:
            _add_file(spec_files, root, f"{base}acceptance/fixtures/{name}.py")
        for path, _text in self.implements:
            _add_file(spec_files, root, path)
        spec_files.update(self.adapter_files)

        dep_code = {}
        interfaces, context, usage = {}, {}, {}
        for dep in self.deps:
            entry = self._dep(dep)
            interfaces[dep] = entry["interface"]
            context[dep] = entry["purpose"]
            usage[dep] = entry["usage"]
            spec_files.update(entry["spec_files"])
            dep_code.update(entry["code_files"])

        var_texts = {}
        id_index = _get(self.corpus, "id_index") or {}
        for var_id in _list(_frontmatter(self.comp), "uses_var"):
            doc = id_index[var_id]
            var_texts[var_id] = (_get(doc, "body") or "").strip()
            _add_file(spec_files, root, _get(doc, "rel_path"))
        _add_file(spec_files, root, "specs/glossary.md")

        hint_code = None
        if mode == "hint":
            code_rel = f"gen/{self.slug}/"
            code = _code_files(root, code_rel, "")
            spec_files.update(code)
            hint_code = {path[len(code_rel):]: data.decode("utf-8") for path, data in code.items()}

        spec_only = {path: data for path, data in spec_files.items() if path not in dep_code}
        requirements = _get(self.comp, "requirements") or {}
        constraints = _get(self.comp, "constraints")
        return SpecBundle(
            component_id=self.component_id,
            spec_bundle_hash=_digest(mode, {**spec_only, **dep_code}),
            spec=_join(
                [_cut(_get(_get(self.comp, "root"), "body") or "", keep)]
                + [_get(requirements[k], "body") or "" for k in sorted(requirements)]
            ),
            interface=self.interface
            + "".join(f"\n\n## Asset kind: {kind}\n\n{gen}" for kind, gen, _ta in self.kinds),
            constraints=_join([_get(constraints, "body") or ""]),
            dependency_interfaces=interfaces,
            dependency_context=context,
            dependency_usage=usage,
            vars=var_texts,
            glossary=self.glossary,
            hint_code=hint_code,
            spec_bundle_parts={"spec": _digest(mode, spec_only), "dependency_code": _digest(mode, dep_code)},
            indirect_code=self._indirect(mode),
            testing_hash=self._testing_hash(),
        )

    def criterion_bundle(self, criterion_id):
        doc = (_get(self.comp, "acceptance") or {})[criterion_id]
        covers = self._cover_map().get(criterion_id, "")
        requirement = (_get(self.comp, "requirements") or {}).get(covers)
        interfaces = {}
        for dep in self.deps + self.context_interfaces:
            interfaces[dep] = self._dep(dep)["interface"]
        return CriterionBundle(
            component_id=self.component_id,
            criterion_id=criterion_id,
            covers=covers,
            criterion_text=(_get(doc, "body") or "").strip(),
            requirement_text=(_get(requirement, "body") or "").strip(),
            interface=self.interface,
            glossary=self.glossary,
            dependency_interfaces=interfaces,
            testing=self.testing,
            fixtures={name: src for name, src in self.fixtures},
        )


# --------------------------------------------------------------------------
# library


def assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle:
    """Assemble the component's full generation input."""
    return _Context(component_id, repo_root).spec_bundle(mode)


def assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle:
    """Assemble one acceptance criterion's narrower bundle for test authoring."""
    return _Context(component_id, repo_root).criterion_bundle(criterion_id)


def criterion_headers(component_id: str, repo_root: Path) -> dict:
    """Map each generated-test criterion id to its criterion header line."""
    ctx = _Context(component_id, repo_root)
    acceptance = _get(ctx.comp, "acceptance") or {}
    headers = {}
    for criterion_id in sorted(acceptance):
        body = _get(acceptance[criterion_id], "body") or ""
        if any(line.strip() == "Kind: generated-test" for line in body.splitlines()):
            headers[criterion_id] = _header(ctx.criterion_bundle(criterion_id))
    return headers


# --------------------------------------------------------------------------
# CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    """Run `hotdocs assemble`."""
    args = list(sys.argv[1:] if argv is None else argv)
    allowed = {"--mode": ("cold", "hint"), "--format": ("json", "text"), "--repo-root": None}
    values = {"--mode": "cold", "--format": "text", "--repo-root": "."}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        if token.startswith("-"):
            flag, eq, value = token.partition("=")
            if flag not in allowed:
                return _usage_error(f"unknown argument {token}")
            if not eq:
                if i + 1 == len(args):
                    return _usage_error(f"{flag} needs a value")
                i += 1
                value = args[i]
            if allowed[flag] is not None and value not in allowed[flag]:
                return _usage_error(f"{flag} must be one of {', '.join(allowed[flag])}, not {value}")
            values[flag] = value
        else:
            positional.append(token)
        i += 1
    if not positional:
        return _usage_error("missing <component-id>")
    if len(positional) > 1:
        return _usage_error(f"unexpected argument {positional[1]}")
    try:
        bundle = assemble(positional[0], Path(values["--repo-root"]), values["--mode"])
    except _UnknownComponent:
        return _usage_error(f"unknown component id {positional[0]}")
    except PreconditionFailure as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if values["--format"] == "json":
        print(json.dumps(dataclasses.asdict(bundle), indent=2, ensure_ascii=False))
    else:
        print(f"{bundle.component_id} ({values['--mode']}): {bundle.spec_bundle_hash}")
    return 0
