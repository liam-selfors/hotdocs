"""Impact analyzer: computes the minimal blast radius of a spec change."""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

__all__ = ["ImpactedComponent", "BlastRadiusReport", "compute_blast_radius", "main"]

USAGE = (
    "usage: hotdocs impact --changed <spec-id>... "
    "[--repo-root=<dir>] [--format=json|text]"
)


@dataclass
class ImpactedComponent:
    component_id: str
    reason: str
    via: str | None = None
    guarantee_ids: list | None = None

    def __getitem__(self, key):
        return getattr(self, key)

    def to_dict(self) -> dict:
        out = {"component_id": self.component_id, "reason": self.reason, "via": self.via}
        if self.reason == "transitive-guarantee":
            out["guarantee_ids"] = list(self.guarantee_ids)
        return out


@dataclass
class BlastRadiusReport:
    impacted: list = field(default_factory=list)
    precondition_error: str | None = None

    def __getitem__(self, key):
        return getattr(self, key)

    def to_dict(self) -> dict:
        return {
            "impacted": [entry.to_dict() for entry in self.impacted],
            "precondition_error": self.precondition_error,
        }


# --------------------------------------------------------------------------
# helpers


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_dependency(repo_root: Path, slug: str, module_name: str):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    pkg_init = base / module_name / "__init__.py"
    if pkg_init.is_file():
        spec = importlib.util.spec_from_file_location(
            module_name, pkg_init, submodule_search_locations=[str(pkg_init.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location(module_name, base / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True
    )


def _prior_commit(root: Path) -> str | None:
    ref = _git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    candidates = [ref.stdout.strip()] if ref.returncode == 0 else []
    candidates += ["refs/heads/main", "refs/heads/master"]
    for candidate in candidates:
        if _git(root, "rev-parse", "--verify", "--quiet", candidate + "^{commit}").returncode == 0:
            mb = _git(root, "merge-base", "HEAD", candidate)
            return mb.stdout.strip() if mb.returncode == 0 else None
    return None


def _wt_files(root: Path, rel: str, pattern: str) -> list[str]:
    return [
        p.relative_to(root).as_posix()
        for p in (root / rel).glob(pattern)
        if p.is_file()
    ]


def _base_files(root: Path, base: str | None, rel: str, recursive: bool, pattern: str) -> list[str]:
    if base is None:
        return []
    args = ["ls-tree", "-z", "--name-only"] + (["-r"] if recursive else []) + [base, "--", f"./{rel}/"]
    names = [n for n in _git(root, *args).stdout.split("\0") if n]
    return [n for n in names if fnmatch.fnmatchcase(n.rsplit("/", 1)[-1], pattern)]


def _wt_content(root: Path, rel: str) -> bytes | None:
    path = root / rel
    return path.read_bytes() if path.is_file() else None


def _base_content(root: Path, base: str | None, rel: str) -> bytes | None:
    if base is None:
        return None
    r = subprocess.run(
        ["git", "-C", str(root), "cat-file", "blob", f"{base}:./{rel}"],
        capture_output=True,
    )
    return r.stdout if r.returncode == 0 else None


def _changed_paths(root: Path, base: str | None, paths) -> list[str]:
    return sorted(p for p in set(paths) if _wt_content(root, p) != _base_content(root, base, p))


def _interface_changed(root: Path, base: str | None, slug: str) -> bool:
    iface = f"specs/components/{slug}/interface"
    paths = {f"{iface}/cli.md", f"{iface}/library.md"}
    paths |= set(_wt_files(root, f"{iface}/data", "**/*"))
    paths |= set(_base_files(root, base, f"{iface}/data", True, "*"))
    return bool(_changed_paths(root, base, paths))


def _changed_guarantees(root: Path, base: str | None, slug: str) -> list[str]:
    gdir = f"specs/components/{slug}/interface/guarantees"
    paths = set(_wt_files(root, gdir, "G-*.md"))
    paths |= set(_base_files(root, base, gdir, False, "G-*.md"))
    return sorted(Path(p).stem for p in _changed_paths(root, base, paths))


def _list(frontmatter, key: str) -> list[str]:
    return [x for x in (_get(frontmatter, key) or []) if x]


# --------------------------------------------------------------------------
# analysis


def _analyze(changed_ids, repo_root) -> tuple[BlastRadiusReport, list[str]]:
    root = Path(repo_root)
    linter = _load_dependency(root, "spec-linter", "spec_linter")

    lint_report = linter.lint(None, root)
    fails = [f for f in (_get(lint_report, "findings") or []) if _get(f, "severity") == "fail"]
    if fails:
        first = fails[0]
        message = (
            f"corpus did not pass spec-linter cleanly: {len(fails)} fail-severity finding(s); "
            f"first: {_get(first, 'rule_id')} {_get(first, 'file')}: {_get(first, 'message')}"
        )
        return BlastRadiusReport([], message), []

    corpus = linter.load_corpus(root)
    components = _get(corpus, "components") or {}
    docs = _get(corpus, "docs") or []

    comp_fm = {
        f"comp-{name}": _get(_get(comp, "root"), "frontmatter") or {}
        for name, comp in components.items()
    }
    holder: dict[str, str] = {}
    owner: dict[str, str] = {}
    for name, comp in sorted(components.items()):
        for key in ("requirements", "acceptance"):
            for doc_id in _get(comp, key) or {}:
                holder.setdefault(doc_id, f"comp-{name}")
        for gid in _get(comp, "interface_guarantees") or {}:
            owner[gid] = f"comp-{name}"

    var_ids = {_get(d, "doc_id") for d in docs if _get(d, "doc_type") == "var"}
    cap_ids = {_get(d, "doc_id") for d in docs if _get(d, "doc_type") == "product"}
    known = {_get(d, "doc_id") for d in docs} | set(comp_fm)

    direct: set[str] = set()
    changed_vars: set[str] = set()
    changed_caps: set[str] = set()
    unknown: list[str] = []
    for cid in changed_ids:
        if cid in comp_fm:
            direct.add(cid)
        elif cid in holder:
            direct.add(holder[cid])
        elif cid in var_ids:
            changed_vars.add(cid)
        elif cid in cap_ids:
            changed_caps.add(cid)
        if cid not in known:
            unknown.append(cid)

    found: dict[str, ImpactedComponent] = {}

    def add(cid: str, reason: str, via: str, gids: list | None = None) -> None:
        if cid not in direct and cid not in found:
            found[cid] = ImpactedComponent(cid, reason, via, gids)

    base = _prior_commit(root)
    for up in sorted(direct):
        slug = up[len("comp-"):]
        dependents = sorted(c for c, fm in comp_fm.items() if up in _list(fm, "depends_on"))
        if _interface_changed(root, base, slug):
            for dep in dependents:
                add(dep, "transitive-interface", up)
        g_changed = _changed_guarantees(root, base, slug)
        if g_changed:
            for dep in dependents:
                declared = {
                    g for g in _list(comp_fm[dep], "depends_on_guarantees") if owner.get(g) == up
                }
                gids = sorted(declared & set(g_changed)) if declared else g_changed
                if gids:
                    add(dep, "transitive-guarantee", up, gids)

    for var in sorted(changed_vars):
        for cid in sorted(comp_fm):
            if var in _list(comp_fm[cid], "uses_var"):
                add(cid, "transitive-var", var)

    for cap in sorted(changed_caps):
        for cid in sorted(comp_fm):
            if cap in _list(comp_fm[cid], "realizes"):
                add(cid, "transitive-capability", cap)

    impacted = [ImpactedComponent(cid, "direct", None) for cid in sorted(direct)]
    impacted += [found[cid] for cid in sorted(found)]
    return BlastRadiusReport(impacted, None), unknown


def compute_blast_radius(changed_ids: list[str], repo_root: Path) -> BlastRadiusReport:
    return _analyze(changed_ids, repo_root)[0]


# --------------------------------------------------------------------------
# CLI


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    changed: list[str] = []
    values = {"--repo-root": None, "--format": "text"}
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--changed" or tok.startswith("--changed="):
            if tok.startswith("--changed="):
                changed.append(tok[len("--changed="):])
            i += 1
            while i < len(args) and not args[i].startswith("-"):
                changed.append(args[i])
                i += 1
            continue
        name, eq, value = tok.partition("=")
        if name not in values:
            return _usage_error(f"unknown argument: {tok}")
        if not eq:
            if i + 1 >= len(args):
                return _usage_error(f"{name} requires a value")
            i += 1
            value = args[i]
        values[name] = value
        i += 1

    fmt = values["--format"]
    if fmt not in ("json", "text"):
        return _usage_error(f"--format must be json or text, got {fmt!r}")
    if not changed:
        return _usage_error("--changed requires at least one spec id")

    if values["--repo-root"] is None:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        repo_root = Path(top.stdout.strip()) if top.returncode == 0 else Path.cwd()
    else:
        repo_root = Path(values["--repo-root"])

    report, unknown = _analyze(changed, repo_root)
    if report.precondition_error is None and unknown:
        return _usage_error(f"unknown spec id: {unknown[0]}")

    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif report.precondition_error is not None:
        print(f"precondition error: {report.precondition_error}")
    elif not report.impacted:
        print("no components impacted")
    else:
        for entry in report.impacted:
            line = f"{entry.component_id}\t{entry.reason}"
            if entry.via is not None:
                line += f"\tvia {entry.via}"
            if entry.reason == "transitive-guarantee":
                line += "\t" + ",".join(entry.guarantee_ids)
            print(line)
    return 1 if report.precondition_error is not None else 0
