"""Spec linter: mechanically validates a spec corpus before anything downstream runs."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

USAGE = "usage: hotdocs lint [<path>...] [--format=json|text] [--strict] [--repo-root=<dir>]"
FRONTMATTER_TYPES = ("component-root", "product", "architecture", "var", "decision")
LIST_FIELDS = ("depends_on", "realizes", "uses_var", "depends_on_guarantees", "builds_on")
RFC2119 = re.compile(r"\b(MUST|SHOULD|SHALL|MAY|REQUIRED|RECOMMENDED|OPTIONAL)\b")
NAME_RE = r"[a-z][a-z0-9-]*"
KIND_SECTIONS = (
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
)
SHARED_NAME_RE = r"[a-z][a-z0-9]*(-[a-z0-9]+)*"
DECISION_RE = re.compile(r"(?<![A-Za-z0-9_-])D\d+(?![A-Za-z0-9_])")

_LOADED: dict = {}


# ---------------------------------------------------------------- helpers


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load_dep(repo_root, slug):
    name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{name}.py"
    locations = None
    if not path.is_file():
        path = base / name / "__init__.py"
        locations = [str(path.parent)]
    key = (str(path.resolve()), path.stat().st_mtime_ns)
    if key not in _LOADED:
        spec = importlib.util.spec_from_file_location(
            name, path, submodule_search_locations=locations
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        _LOADED[key] = module
    sys.modules[name] = _LOADED[key]
    return _LOADED[key]


def __getattr__(name):
    if name == "load_corpus":
        return _load_dep(_tool_root(), "corpus-loader").load_corpus
    raise AttributeError(name)


def _fm_lines(lines):
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                return [(i + 1, lines[i]) for i in range(1, j)]
    return []


def _key_line(lines, key):
    for n, text in _fm_lines(lines):
        if text.startswith(key + ":"):
            return n
    return 1


def _section(lines, name):
    out = None
    for n, text in enumerate(lines, 1):
        if text.startswith("## "):
            if out is not None:
                break
            if text[3:].strip() == name:
                out = []
        elif out is not None:
            out.append((n, text))
    return out


def _one_line_list(lines, key):
    for n, text in _fm_lines(lines):
        if text.startswith(key + ":"):
            value = text[len(key) + 1:].strip()
            if value.startswith("[") and value.endswith("]"):
                return n, [i.strip() for i in value[1:-1].split(",") if i.strip()]
            return n, None
    return None


def _reach_from(adj, starts):
    seen = set()
    stack = list(starts)
    while stack:
        node = stack.pop()
        if node not in seen:
            seen.add(node)
            stack.extend(adj.get(node, []))
    return seen


def _cycle_groups(pairs):
    targets: dict = {}
    for s, t in pairs:
        targets.setdefault(s, set()).add(t)
    groups = []
    for s in sorted(targets):
        group = sorted(targets[s] | {s})
        if group not in groups:
            groups.append(group)
    return groups


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


# ---------------------------------------------------------------- report


@dataclass
class Finding:
    rule_id: str
    severity: str
    file: str
    line: int
    message: str
    rationale: str | None = None

    def to_json(self):
        out = {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "file": self.file,
            "line": self.line,
            "message": self.message,
        }
        if self.rationale is not None:
            out["rationale"] = self.rationale
        return out


@dataclass
class LintReport:
    findings: list = field(default_factory=list)
    strict: bool = False

    @property
    def hard_failures(self):
        counted = ("fail", "warn") if self.strict else ("fail",)
        return sum(1 for f in self.findings if f.severity in counted)

    @property
    def warnings(self):
        return sum(1 for f in self.findings if f.severity == "warn")

    @property
    def skipped(self):
        return sum(1 for f in self.findings if f.severity == "skipped")

    def to_json(self):
        return {
            "findings": [f.to_json() for f in self.findings],
            "summary": {
                "hard_failures": self.hard_failures,
                "warnings": self.warnings,
                "skipped": self.skipped,
            },
        }


def F(rule, file, line, message, severity="fail", rationale=None):
    return Finding(rule, severity, file, line, message, rationale)


# ---------------------------------------------------------------- context


class _Ctx:
    def __init__(self, repo_root, corpus, sql, judge):
        self.repo_root = repo_root
        self.docs = list(_get(corpus, "docs"))
        self.components = _get(corpus, "components")
        self.glossary_defs = _get(corpus, "glossary_defs")
        self.glossary_files = list(_get(corpus, "glossary_files"))
        self.graph = _get(corpus, "graph")
        self.sql = sql
        self.judge = judge
        self.root_docs = [d for d in self.docs if self.type(d) == "component-root"]
        self.roots = {self.comp_name(d): d for d in self.root_docs}
        self.root_by_id = {_get(d, "doc_id"): d for d in self.root_docs}
        self._lines: dict = {}

    @staticmethod
    def type(doc):
        return _get(doc, "doc_type")

    @staticmethod
    def rel(doc):
        return _get(doc, "rel_path")

    @staticmethod
    def fm(doc):
        return _get(doc, "frontmatter") or {}

    def comp_name(self, doc):
        return self.rel(doc).split("/")[2]

    def owner(self, doc):
        return _get(self.roots.get(self.comp_name(doc)), "doc_id")

    def read(self, path):
        key = str(path)
        if key not in self._lines:
            self._lines[key] = Path(path).read_text(encoding="utf-8").splitlines()
        return self._lines[key]

    def lines(self, doc):
        return self.read(_get(doc, "path"))

    def query(self, name):
        return self.graph.execute(self.sql[name]).fetchall()

    def unit_files(self, root, sub):
        comp_dir = Path(_get(root, "path")).parent
        rel_dir = self.rel(root).rsplit("/", 1)[0]
        base = comp_dir / sub
        files = sorted(p for p in base.rglob("*.md") if p.name != "README.md") if base.is_dir() else []
        return [(f"{rel_dir}/{p.relative_to(comp_dir).as_posix()}", p) for p in files]


# ---------------------------------------------------------------- rules


def _r001(c, out):
    for doc in c.docs:
        if c.type(doc) not in FRONTMATTER_TYPES:
            continue
        fm, rel, lines = c.fm(doc), c.rel(doc), c.lines(doc)
        for key in ("id", "title", "status", "owners"):
            if key not in fm:
                out.append(F("R-LINT-001", rel, 1, f"frontmatter lacks required field '{key}'"))
        if "status" in fm and fm["status"] not in ("draft", "ratified", "deprecated"):
            out.append(F("R-LINT-001", rel, _key_line(lines, "status"),
                         f"status '{fm['status']}' is not draft, ratified or deprecated"))
        for key in LIST_FIELDS:
            if key in fm and not isinstance(fm[key], list):
                out.append(F("R-LINT-001", rel, _key_line(lines, key),
                             f"frontmatter field '{key}' must be a list"))
        if "sealed" in fm and not isinstance(fm["sealed"], bool):
            out.append(F("R-LINT-001", rel, _key_line(lines, "sealed"),
                         "frontmatter field 'sealed' must be a boolean"))


def _r002(c, out):
    for doc in c.docs:
        if c.type(doc) not in FRONTMATTER_TYPES or c.fm(doc).get("status") != "ratified":
            continue
        rel, lines = c.rel(doc), c.lines(doc)
        filled = [n for n, t in (_section(lines, "Open questions") or []) if t.strip()]
        if filled:
            out.append(F("R-LINT-002", rel, filled[0],
                         "status is ratified but the Open questions section is not empty"))
        if not c.fm(doc).get("last_ratified_commit"):
            out.append(F("R-LINT-002", rel, _key_line(lines, "status"),
                         "status is ratified but last_ratified_commit is missing"))


def _reference_message(key, target, known):
    if target not in known:
        return f"{key} references '{target}', which does not exist"
    if known[target]:
        return f"{key} references '{target}', which is deprecated"


def _r003(c, out):
    known = {row[0]: row[1] for row in c.query("deprecated_status")}
    for source, edge_type, target in c.query("reference_edges"):
        message = _reference_message(edge_type, target, known)
        if message:
            root = c.root_by_id[source]
            out.append(F("R-LINT-003", c.rel(root), _key_line(c.lines(root), edge_type), message))
    docs = {_get(d, "doc_id"): d for d in c.docs if c.type(d) in FRONTMATTER_TYPES}
    status = {k: c.fm(d).get("status") == "deprecated" for k, d in docs.items()}
    for doc in c.docs:
        if c.type(doc) != "architecture":
            continue
        deps = c.fm(doc).get("depends_on")
        for target in deps if isinstance(deps, list) else []:
            message = _reference_message("depends_on", target, status)
            if message:
                out.append(F("R-LINT-003", c.rel(doc), _key_line(c.lines(doc), "depends_on"), message))


def _r004(c, out):
    for group in _cycle_groups(c.query("dependency_cycles")):
        root = c.root_by_id[group[0]]
        out.append(F("R-LINT-004", c.rel(root), _key_line(c.lines(root), "depends_on"),
                     f"depends_on cycle among {', '.join(group)}"))
    arch = {_get(d, "doc_id"): d for d in c.docs if c.type(d) == "architecture"}
    adj = {}
    for key, doc in arch.items():
        deps = c.fm(doc).get("depends_on")
        adj[key] = [t for t in deps if t in arch] if isinstance(deps, list) else []
    reach = {s: _reach_from(adj, adj[s]) for s in adj}
    pairs = [(s, t) for s in adj for t in reach[s] if s in reach[t]]
    for group in _cycle_groups(pairs):
        doc = arch[group[0]]
        out.append(F("R-LINT-004", c.rel(doc), _key_line(c.lines(doc), "depends_on"),
                     f"depends_on cycle among {', '.join(group)}"))


def _r005(c, out):
    for root in c.root_docs:
        fm, rel, lines = c.fm(root), c.rel(root), c.lines(root)
        sealed = fm.get("sealed") is True
        if sealed and not fm.get("source_path"):
            out.append(F("R-LINT-005", rel, _key_line(lines, "sealed"),
                         "sealed: true requires a source_path"))
        if fm.get("source_path") and not sealed:
            out.append(F("R-LINT-005", rel, _key_line(lines, "source_path"),
                         "source_path is set but sealed is not true"))


def _r006(c, out):
    for root in c.root_docs:
        fm = c.fm(root)
        if fm.get("sealed") is not True and not fm.get("realizes"):
            out.append(F("R-LINT-006", c.rel(root), _key_line(c.lines(root), "realizes"),
                         "a non-sealed component must have at least one realizes entry"))


def _unit_ids(c, out, rule, sub, prefix):
    seen = {}
    pattern = prefix + r"-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3}"
    for root in c.root_docs:
        for rel, path in c.unit_files(root, sub):
            stem, lines = path.stem, c.read(path)
            heading = next((t[2:].strip() for t in lines if t.startswith("# ")), None)
            if not re.fullmatch(pattern, stem) or heading != stem:
                out.append(F(rule, rel, 1,
                             f"{rel} has no {prefix}-<comp>-NNN id heading matching its filename"))
            elif stem in seen:
                out.append(F(rule, rel, 1, f"{stem} is also the id of {seen[stem]}"))
            else:
                seen[stem] = rel
            if not RFC2119.search("\n".join(lines)):
                out.append(F(rule, rel, 1, f"{rel} uses no RFC 2119 keyword"))


def _r007(c, out):
    _unit_ids(c, out, "R-LINT-007", "requirements", "R")


def _r008(c, out):
    reqs = [d for d in c.docs if c.type(d) == "component-requirement"]
    for rid, owner in c.query("uncovered_requirements"):
        for doc in reqs:
            if _get(doc, "doc_id") == rid and c.owner(doc) == owner:
                out.append(F("R-LINT-008", c.rel(doc), 1,
                             f"{rid} has no covering acceptance criterion"))


def _covers_site(c, source, owner):
    for doc in c.docs:
        lines = c.lines(doc)
        if c.type(doc) == "component-acceptance" and _get(doc, "doc_id") == source \
                and c.owner(doc) == owner:
            return c.rel(doc), next((i + 1 for i, t in enumerate(lines)
                                     if t.strip().startswith("Covers:")), 1)
        if c.type(doc) == "product":
            for i, text in enumerate(lines):
                if re.match(r"###\s+`?" + re.escape(source) + r"(?![A-Za-z0-9_-])", text):
                    return c.rel(doc), next((k + 1 for k in range(i + 1, len(lines))
                                             if lines[k].strip().startswith("Covers:")), i + 1)


def _r009(c, out):
    for source, target, owner in c.query("dangling_covers"):
        site = _covers_site(c, source, owner)
        if target.startswith("R-"):
            message = f"{source} Covers: {target}, which is not a real R-id"
        elif target.startswith("P-"):
            message = f"{source} Covers: {target}, which is not a real P-id"
        else:
            message = f"{source} Covers: {target}, which is neither an R-id nor a P-id"
        if site:
            out.append(F("R-LINT-009", site[0], site[1], message))


def _r010(c, out):
    for doc in c.docs:
        if c.type(doc) != "component-acceptance":
            continue
        cid, rel = _get(doc, "doc_id"), c.rel(doc)
        stripped = [t.strip() for t in c.lines(doc)]
        if not any(re.match(r"Kind:\s*(compiled|generated-test|llm-judge)\s*$", s) for s in stripped):
            out.append(F("R-LINT-010", rel, 1,
                         f"{cid} has no Kind: line (compiled, generated-test or llm-judge)"))
        missing = [w for w in ("Given", "When", "Then") if not any(s.startswith(w) for s in stripped)]
        if missing:
            out.append(F("R-LINT-010", rel, 1,
                         f"{cid} lacks a complete Given/When/Then block (missing {', '.join(missing)})"))


def _definition_entries(lines):
    entries = []
    for n, text in _section(lines, "Definitions") or []:
        m = re.match(r"- \*\*(.+?)\*\*(.*)$", text)
        if m:
            entries.append([n, m.group(1), m.group(2)])
        elif entries:
            entries[-1][2] += "\n" + text
    return [(n, term, rest.lstrip(" \t\n—-").strip()) for n, term, rest in entries]


def _r011_015(c, out):
    for root in c.root_docs:
        rel = c.rel(root)
        for n, term, local in _definition_entries(c.lines(root)):
            gloss = c.glossary_defs.get(term.lower())
            if gloss is None:
                continue
            gtokens = _tokens(gloss)
            ratio = len(_tokens(local) & gtokens) / max(len(gtokens), 1)
            if ratio >= 0.8:
                out.append(F("R-LINT-011", rel, n,
                             f"Definitions entry '{term}' near-verbatim copies the glossary's "
                             f"definition (token overlap {ratio:.2f})"))
                continue
            if c.judge is None:
                out.append(F("R-LINT-015", rel, n,
                             f"R-LINT-015 skipped for '{term}': no model configured", "skipped"))
                continue
            result = c.judge(term, local, gloss)
            if result is None:
                out.append(F("R-LINT-015", rel, n,
                             f"R-LINT-015 skipped for '{term}': the judge could not decide", "skipped"))
                continue
            conflicts, rationale = result
            if conflicts:
                out.append(F("R-LINT-015", rel, n,
                             f"Definitions entry '{term}' conflicts with the glossary's definition",
                             "fail", rationale))


def _r013(c, out):
    bullet = re.compile(r"\s*[-*]\s+[*`]*([A-Za-z_]+)[*`]*\s*:[*`]*\s*(.*)$")
    for doc in c.docs:
        if c.type(doc) != "var":
            continue
        fields = {}
        for n, text in enumerate(c.lines(doc), 1):
            m = bullet.match(text)
            if m:
                fields.setdefault(m.group(1).lower(), (n, m.group(2).strip(" *`")))
        if fields.get("sensitivity", (0, ""))[1].lower() == "secret":
            for key in ("example", "default"):
                if key in fields:
                    out.append(F("R-LINT-013", c.rel(doc), fields[key][0],
                                 f"a secret var declaration must not carry '{key}'"))


def _r014(c, out):
    if len(c.glossary_files) < 2:
        return
    split = any(re.search(r"bounded[ -]context", _get(d, "body") or "", re.I)
                for d in c.docs if c.type(d) == "architecture")
    if split:
        return
    for path in c.glossary_files:
        name = Path(path).name
        if name != "glossary.md":
            rel = f"specs/{name}"
            out.append(F("R-LINT-014", rel, 1,
                         f"{rel} splits the glossary without an architecture-level "
                         f"bounded-context decision"))


def _r016(c, out):
    for root in c.root_docs:
        units = []
        for sub in ("requirements", "interface", "acceptance"):
            units.extend(c.unit_files(root, sub))
        constraints = Path(_get(root, "path")).parent / "constraints.md"
        if constraints.is_file():
            units.append((c.rel(root).rsplit("/", 1)[0] + "/constraints.md", constraints))
        for rel, path in units:
            if _fm_lines(c.read(path)) or c.read(path)[:2] == ["---", "---"]:
                out.append(F("R-LINT-016", rel, 1,
                             f"{rel} is a unit file and must not carry a frontmatter block"))


def _r017(c, out):
    _unit_ids(c, out, "R-LINT-017", "interface/guarantees", "G")


def _r018(c, out):
    for source, target, guarantee, owner, listed in c.query("guarantee_references"):
        root = c.root_by_id[source]
        line = _key_line(c.lines(root), "depends_on_guarantees")
        if guarantee is None:
            out.append(F("R-LINT-018", c.rel(root), line,
                         f"depends_on_guarantees references '{target}', which is not an existing guarantee id"))
        elif not listed:
            out.append(F("R-LINT-018", c.rel(root), line,
                         f"depends_on_guarantees references '{target}', owned by {owner}, "
                         f"which is not listed in depends_on"))


def _r019(c, out):
    files = {c.rel(d): _get(d, "path") for d in c.docs}
    for path in c.glossary_files:
        files[f"specs/{Path(path).name}"] = path
    for rel in sorted(files):
        for n, text in enumerate(c.read(files[rel]), 1):
            if text != text.rstrip():
                out.append(F("R-LINT-019", rel, n, f"line {n} ends in trailing whitespace"))


def _r024(c, out):
    for root in c.root_docs:
        for n, text in _section(c.lines(root), "Purpose") or []:
            for m in DECISION_RE.finditer(text):
                out.append(F("R-LINT-024", c.rel(root), n,
                             f"Purpose cites decision {m.group(0)}; decision citations belong in Rationale"))


def _r031(c, out):
    covered = {row[0] for row in c.query("covered_targets")}
    for root in c.root_docs:
        comp = c.components[c.comp_name(root)]
        cli = _get(comp, "interface_cli")
        if cli is None:
            continue
        reqs = _get(comp, "requirements") or {}
        if not any(rid in covered and "interface/cli.md" in (_get(req, "body") or "")
                   for rid, req in reqs.items()):
            out.append(F("R-LINT-031", c.rel(cli), 1,
                         f"{_get(root, 'doc_id')}: no requirement citing interface/cli.md is covered "
                         f"by a criterion (specs/architecture/acceptance-criteria.md)", "warn"))


def _r032(c, out):
    if not (c.repo_root / ".hotdocs-tool.json").exists():
        return
    tool_gen = _tool_root() / "gen"
    for root in c.root_docs:
        slug = c.comp_name(root)
        if (tool_gen / slug).is_dir():
            out.append(F("R-LINT-032", c.rel(root), 1,
                         f"component '{slug}' would shadow the tool's gen/{slug}/; rename it"))


def _has_adapter(c, prefix, name, module_prefix):
    module = name.replace("-", "_")
    return any((base / "gen" / f"{prefix}-{name}" / f"{module_prefix}_{module}.py").is_file()
               for base in (c.repo_root, _tool_root()))


def _r034(c, out):
    for root in c.root_docs:
        found = _one_line_list(c.lines(root), "assets")
        if found is None:
            continue
        n, items = found
        rel = c.rel(root)
        if items is None:
            out.append(F("R-LINT-034", rel, n, "assets must be a list of <kind>:<path> strings"))
            continue
        deps = c.fm(root).get("depends_on") or []
        seen = set()
        for entry in items:
            kind, sep, path = entry.partition(":")
            if not sep or not re.fullmatch(NAME_RE, kind) or not path:
                out.append(F("R-LINT-034", rel, n, f"asset '{entry}' is not <kind>:<path>"))
                continue
            if path.startswith("/") or "\\" in path:
                out.append(F("R-LINT-034", rel, n,
                             f"asset '{entry}': path must be relative with / separators"))
            if ".." in path.split("/"):
                out.append(F("R-LINT-034", rel, n, f"asset '{entry}': path contains .."))
            if path.endswith(".py"):
                out.append(F("R-LINT-034", rel, n, f"asset '{entry}': path ends in .py"))
            if kind == "python":
                out.append(F("R-LINT-034", rel, n, f"asset '{entry}': python is never declared"))
                continue
            if kind in seen:
                continue
            seen.add(kind)
            definition = c.repo_root / "specs" / "architecture" / f"asset-kind-{kind}.md"
            if not definition.is_file():
                if not _has_adapter(c, "kind", kind, "kind"):
                    out.append(F("R-LINT-034", rel, n,
                                 f"asset kind '{kind}' has no definition; run hotdocs kind new {kind}"))
                continue
            dlines = c.read(definition)
            for name in KIND_SECTIONS:
                section = _section(dlines, name)
                if section is None:
                    out.append(F("R-LINT-034", rel, n,
                                 f"asset kind '{kind}' definition lacks section '{name}'"))
                elif not any(t.strip() for _, t in section):
                    out.append(F("R-LINT-034", rel, n,
                                 f"asset kind '{kind}' definition has empty section '{name}'"))
            if f"comp-kind-{kind}" not in deps:
                out.append(F("R-LINT-034", rel, n,
                             f"asset kind '{kind}' is defined in this repository; "
                             f"depends_on must list comp-kind-{kind}"))


def _r036(c, out):
    for doc in c.docs:
        if c.type(doc) not in ("component-root", "product"):
            continue
        found = _one_line_list(c.lines(doc), "drivers")
        if found is None:
            continue
        n, items = found
        rel = c.rel(doc)
        if items is None:
            out.append(F("R-LINT-036", rel, n, "drivers must be one line: [a, b]"))
            continue
        deps = c.fm(doc).get("depends_on") or []
        for item in items:
            if not re.fullmatch(NAME_RE, item):
                out.append(F("R-LINT-036", rel, n, f"driver '{item}' is not a driver name"))
                continue
            defined = (c.repo_root / "specs" / "architecture" / f"test-driver-{item}.md").is_file()
            if not defined and not _has_adapter(c, "driver", item, "driver"):
                out.append(F("R-LINT-036", rel, n,
                             f"test driver '{item}' has no definition or adapter"))
            if c.type(doc) == "component-root" and defined and f"comp-driver-{item}" not in deps:
                out.append(F("R-LINT-036", rel, n,
                             f"test driver '{item}' is defined in this repository; "
                             f"depends_on must list comp-driver-{item}"))


def _r037(c, out):
    base = c.repo_root / "specs" / "components"
    if not base.is_dir():
        return
    for d in sorted(p for p in base.iterdir() if p.is_dir()):
        if not (d / "component.md").exists() and any(p.is_file() for p in d.rglob("*")):
            out.append(F("R-LINT-037", f"specs/components/{d.name}/", 1,
                         f"specs/components/{d.name}/ has no component.md"))


def _r039(c, out):
    blocks = []
    for doc in c.docs:
        if c.type(doc) != "architecture":
            continue
        lines, i = c.lines(doc), 0
        while i < len(lines):
            if not lines[i].strip().startswith("```"):
                i += 1
                continue
            info = lines[i].strip()[3:].strip()
            close = next((k for k in range(i + 1, len(lines))
                          if lines[k].strip().startswith("```")), len(lines))
            m = re.fullmatch(r"python\s+shared=(.*)", info)
            if m and close < len(lines):
                after = lines[close + 1].strip() if close + 1 < len(lines) else ""
                blocks.append((doc, i + 1, m.group(1).strip(), after))
            i = close + 1
    counts = Counter(name for _, _, name, _ in blocks)
    for doc, n, name, after in blocks:
        rel = c.rel(doc)
        if not re.fullmatch(SHARED_NAME_RE, name):
            out.append(F("R-LINT-039", rel, n, f"shared block {name}: invalid name"))
        if counts[name] > 1:
            out.append(F("R-LINT-039", rel, n, f"shared block {name}: name used twice"))
        m = re.fullmatch(r"Tested by: comp-(\S+)", after)
        library = _get(c.components.get(m.group(1)), "interface_library") if m else None
        body = _get(library, "body") or ""
        if not any(t.strip().startswith("Implements:") and rel in t for t in body.splitlines()):
            out.append(F("R-LINT-039", rel, n,
                         f"shared block {name}: needs a Tested by line naming a component "
                         f"that implements {rel}"))


def _r040(c, out):
    adj = {}
    for root in c.root_docs:
        deps = c.fm(root).get("depends_on")
        adj[_get(root, "doc_id")] = deps if isinstance(deps, list) else []
    for root in c.root_docs:
        found = _one_line_list(c.lines(root), "context_interfaces")
        if found is None:
            continue
        n, items = found
        rel = c.rel(root)
        if items is None:
            out.append(F("R-LINT-040", rel, n, "context_interfaces must be one line: [a, b]"))
            continue
        direct = adj[_get(root, "doc_id")]
        deeper = _reach_from(adj, [t for d in direct for t in adj.get(d, [])])
        for item in items:
            if item in direct:
                out.append(F("R-LINT-040", rel, n,
                             f"context interface '{item}' is already a direct dependency"))
            elif item not in deeper:
                out.append(F("R-LINT-040", rel, n,
                             f"context interface '{item}' is not a transitive dependency"))


_RULES = (
    _r001, _r002, _r003, _r004, _r005, _r006, _r007, _r008, _r009, _r010,
    _r011_015, _r013, _r014, _r016, _r017, _r018, _r019, _r024, _r031, _r032,
    _r034, _r036, _r037, _r039, _r040,
)


# ---------------------------------------------------------------- entry points


def lint(paths, repo_root, strict=False, judge=None):
    repo_root = Path(repo_root)
    loader = _load_dep(repo_root, "corpus-loader")
    engine = _load_dep(repo_root, "graph-query-engine")
    corpus = loader.load_corpus(repo_root)
    text = (Path(__file__).parent / "sql" / "rules.sql").read_text(encoding="utf-8")
    sql = {_get(s, "name"): _get(s, "sql") for s in engine.split_sql(text)}
    c = _Ctx(repo_root, corpus, sql, judge)
    findings: list = []
    for rule in _RULES:
        rule(c, findings)
    rootless = [f.file for f in findings if f.rule_id == "R-LINT-037"]
    findings = [f for f in findings
                if f.rule_id == "R-LINT-037" or not any(f.file.startswith(p) for p in rootless)]
    for slug in ("citation-checker", "size-checker"):
        for d in _load_dep(repo_root, slug).check(repo_root):
            findings.append(Finding(_get(d, "rule_id"), _get(d, "severity"), _get(d, "file"),
                                    _get(d, "line"), _get(d, "message")))
    if paths is not None:
        base = repo_root.resolve()
        prefixes = []
        for p in paths:
            p = Path(p)
            full = p if p.is_absolute() else repo_root / p
            prefixes.append(full.resolve().relative_to(base).as_posix())
        findings = [f for f in findings
                    if any(f.file.rstrip("/") == p or f.file.startswith(p + "/") for p in prefixes)]
    return LintReport(findings, strict)


def _usage(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _git_root(start):
    for p in [start, *start.parents]:
        if (p / ".git").exists():
            return p


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    fmt, strict, repo, paths = "text", False, None, []
    i = 0
    while i < len(args):
        arg = args[i]
        name, eq, value = arg.partition("=")
        if arg == "--strict":
            strict = True
        elif name in ("--format", "--repo-root"):
            if not eq:
                if i + 1 >= len(args):
                    return _usage(f"{name} needs a value")
                i += 1
                value = args[i]
            if name == "--format":
                if value not in ("json", "text"):
                    return _usage(f"--format must be json or text, not '{value}'")
                fmt = value
            else:
                repo = value
        elif arg.startswith("-"):
            return _usage(f"unknown argument {arg}")
        else:
            paths.append(arg)
        i += 1
    repo_root = Path(repo) if repo else _git_root(Path.cwd().resolve())
    if repo_root is None:
        return _usage("not inside a git repository; pass --repo-root")
    if not repo_root.is_dir():
        return _usage(f"cannot read --repo-root {repo}")
    for p in paths:
        full = Path(p) if Path(p).is_absolute() else repo_root / p
        if not full.exists():
            return _usage(f"cannot read {p}")
    report = lint([Path(p) for p in paths] or None, repo_root, strict=strict)
    if fmt == "json":
        print(json.dumps(report.to_json(), indent=2))
    else:
        for f in report.findings:
            print(f"{f.file}:{f.line}: {f.severity} {f.rule_id}: {f.message}")
            if f.rationale is not None:
                print(f"    rationale: {f.rationale}")
        print(f"{report.hard_failures} hard failure(s), {report.warnings} warning(s), "
              f"{report.skipped} skipped")
    return 1 if report.hard_failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
