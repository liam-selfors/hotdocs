"""Provenance checker: decides whether a committed provenance manifest still
proves a component verified against the current spec state."""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

_USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)
_FLAGS = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")

_ENV_KEYS = ("versions", "lockfile_sha256", "adapter_sha256")
_ENV_MISSES = ("environment differs", "assets differ", "drivers differ")
_MISSING = object()

_COMPONENT_RE = r"comp-[a-z0-9]+(-[a-z0-9]+)*"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"
_WRITTEN_AT_RE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path",
    "source_hash", "verifier_version", "characterization", "written_at",
}
_CHARACTERIZATION_KEYS = {"overall", "criteria_passed", "criteria_total"}


@dataclass
class ProvenanceKey:
    spec_bundle_hash: str
    spec_bundle_parts: dict
    gate_versions: dict
    assets: list
    drivers: list
    indirect_code: dict
    testing_hash: str


@dataclass
class SealedKey:
    owners: list
    source_path: str
    source_hash: str
    verifier_version: str


# ---------------------------------------------------------------- helpers

def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _get(obj, name):
    return obj[name] if isinstance(obj, dict) else getattr(obj, name)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load(rel_dir, module, repo_root):
    base = Path(repo_root) / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    path = base / f"{module}.py"
    locations = None
    if not path.is_file():
        path = base / module / "__init__.py"
        locations = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module, path, submodule_search_locations=locations
    )
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[module] = loaded
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(loaded)
    finally:
        sys.dont_write_bytecode = previous
    return loaded


def _frontmatter(text):
    lines = text.splitlines()
    marks = [i for i, line in enumerate(lines) if line.strip() == "---"]
    if len(marks) < 2:
        return ""
    return "\n".join(lines[marks[0] + 1:marks[1]])


def _component_md(repo_root, slug):
    return Path(repo_root) / "specs" / "components" / slug / "component.md"


def _frontmatter_lines(repo_root, slug):
    path = _component_md(repo_root, slug)
    if not path.is_file():
        return []
    return [line.strip() for line in _frontmatter(path.read_text(encoding="utf-8")).splitlines()]


def _is_sealed(repo_root, slug):
    return "sealed: true" in _frontmatter_lines(repo_root, slug)


def _depends_on_of(text):
    data = yaml.safe_load(_frontmatter(text)) or {}
    return set(data.get("depends_on") or [])


def _current_depends_on(repo_root, slug):
    path = _component_md(repo_root, slug)
    if not path.is_file():
        return set()
    return _depends_on_of(path.read_text(encoding="utf-8"))


def _current_environment(component_id, repo_root):
    """Return (ok, failure_message, assets, drivers)."""
    if _is_sealed(repo_root, _slug(component_id)):
        return True, None, [], []
    run_environment = _load("gen/run-environment", "run_environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    ok = _get(env, "ok")
    failure_message = _get(env, "failure_message")
    assets = list(_get(env, "assets") or [])
    drivers = list(_get(env, "drivers") or [])
    _get(env, "close")()
    return ok, failure_message, assets, drivers


def _fmt(value):
    return value if isinstance(value, str) else json.dumps(value)


def _entry_changes(label, m, c):
    lines = []
    if m.get("adapter_sha256") != c.get("adapter_sha256"):
        lines.append(f"{label}: adapter changed")
    if m.get("lockfile_sha256") != c.get("lockfile_sha256"):
        lines.append(f"{label}: lockfile changed")
    mv = m.get("versions")
    mv = mv if isinstance(mv, dict) else {}
    cv = c.get("versions")
    cv = cv if isinstance(cv, dict) else {}
    for key in sorted(set(mv) | set(cv)):
        old = mv.get(key, _MISSING)
        new = cv.get(key, _MISSING)
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                if name not in old:
                    lines.append(f"{label}: {name} added ({_fmt(new[name])})")
                elif name not in new:
                    lines.append(f"{label}: {name} removed ({_fmt(old[name])})")
                elif old[name] != new[name]:
                    lines.append(f"{label}: {name} {_fmt(old[name])} -> {_fmt(new[name])}")
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {key} {old} -> {new}")
        else:
            lines.append(f"{label}: {key} changed")
    return lines


def _environment_only(recorded, current):
    return len(recorded) == len(current) and all(
        isinstance(m, dict)
        and set(m) == set(c)
        and all(m[k] == c[k] for k in c if k not in _ENV_KEYS)
        for m, c in zip(recorded, current)
    )


def _environment_verdict(component_id, repo_root, manifest):
    """Return (verdict, environment_changes, environment_error)."""
    ok, failure_message, assets, drivers = _current_environment(component_id, repo_root)
    if not ok:
        return "environment unavailable", [], failure_message
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    if m_assets == assets and m_drivers == drivers:
        return None, [], None
    if _environment_only(m_assets, assets) and _environment_only(m_drivers, drivers):
        changes = []
        for m, c in zip(m_assets, assets):
            label = c["kind"] if c["path"] == "." else c["path"]
            changes += _entry_changes(label, m, c)
        for m, c in zip(m_drivers, drivers):
            changes += _entry_changes(c["name"], m, c)
        return "environment differs", changes, None
    if m_assets != assets:
        return "assets differ", [], None
    return "drivers differ", [], None


def _git(repo_root, *args):
    try:
        return subprocess.run(
            ["git", *args], cwd=repo_root, capture_output=True,
            encoding="utf-8", errors="replace",
        )
    except OSError:
        return None


def _ok(proc):
    return proc is not None and proc.returncode == 0


def _manifest_commit(repo_root, slug):
    """Return (commit, why, boundary) for gen/<slug>/.provenance.json."""
    rel = f"gen/{slug}/.provenance.json"
    inside = _git(repo_root, "rev-parse", "--is-inside-work-tree")
    if not _ok(inside) or inside.stdout.strip() != "true":
        return None, "not a git repository", False
    tracked = _git(repo_root, "ls-files", "--error-unmatch", "--", rel)
    status = _git(repo_root, "status", "--porcelain", "--", rel)
    log = _git(repo_root, "log", "-1", "--format=%H", "--", rel)
    commit = log.stdout.strip() if _ok(log) else ""
    if not (_ok(tracked) and _ok(status) and status.stdout.strip() == "" and commit):
        return None, "manifest not committed", False
    shallow = _git(repo_root, "rev-parse", "--git-path", "shallow")
    if not _ok(shallow):
        return None, "not a git repository", False
    shallow_file = Path(repo_root) / shallow.stdout.strip()
    boundary = shallow_file.is_file() and commit in [
        line.strip() for line in shallow_file.read_text(encoding="utf-8").splitlines()
    ]
    return commit, None, boundary


def _note(why):
    return [f"couldn't compare depends_on: {why}"]


def _depends_on_check(manifest, current, commit_info, repo_root, slug):
    """Return (changed, notes)."""
    if "depends_on" in manifest:
        return set(manifest["depends_on"] or []) != current, []
    commit, why, boundary = commit_info()
    if commit is None:
        return False, _note(why)
    show = _git(repo_root, "show", f"{commit}:specs/components/{slug}/component.md")
    if not _ok(show):
        return False, _note(f"spec not available at {commit[:8]}")
    if _depends_on_of(show.stdout) != current:
        return True, []
    if boundary:
        return False, _note(f"history before {commit[:8]} not available (shallow clone)")
    return False, []


def _spec_inputs_unchanged(repo_root, slug, commit, dependencies):
    paths = [
        f"specs/components/{slug}/", "specs/architecture/",
        "specs/asset-kinds/", "specs/glossary.md",
    ]
    excludes = []
    for dependency in sorted(dependencies):
        dep = _slug(dependency)
        paths += [f"specs/components/{dep}/interface/", f"gen/{dep}/"]
        excludes.append(f":(exclude)gen/{dep}/.provenance.json")
    return _ok(_git(repo_root, "diff", "--quiet", commit, "--", *paths, *excludes))


def _parts_test(given, recorded):
    return (
        given is not None
        and isinstance(recorded, dict)
        and recorded.get("spec") == given.get("spec")
        and recorded.get("dependency_code") != given.get("dependency_code")
    )


def _judge_trusted():
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def _result(reason, manifest=None, *, environment_changes=(), environment_error=None,
            code_changes=(), notes=()):
    reports = manifest if reason is None or reason == "environment unavailable" else {}
    return {
        "hit": reason is None,
        "reason": reason,
        "verification_report": reports.get("verification_report"),
        "license_scan": reports.get("license_scan"),
        "secret_scan": reports.get("secret_scan"),
        "environment_changes": list(environment_changes),
        "environment_error": environment_error,
        "code_changes": list(code_changes),
        "notes": list(notes),
    }


# ---------------------------------------------------------------- library

def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load("gen/spec-bundle-assembler", "spec_bundle_assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    compiler = _load("pipeline/criterion-compiler", "criterion_compiler", repo_root)
    test_author = _load("gen/test-author", "test_author", repo_root)
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    license_scanner = _load("gen/license-scanner", "license_scanner", repo_root)
    secret_scanner = _load("gen/secret-scanner", "secret_scanner", repo_root)
    generator = _load("gen/generator", "generator", repo_root)
    gate_versions = {
        "compiler": _get(compiler, "GATE_VERSION"),
        "generated_test": _get(test_author, "GATE_VERSION"),
        "verifier": _get(verifier, "GATE_VERSION"),
        "license_scanner": license_scanner.gate_version(repo_root),
        "secret_scanner": secret_scanner.gate_version(repo_root),
        "generator": f"{_get(generator, 'GATE_VERSION')}+{_get(generator, 'PROMPT_VERSION')}",
    }
    _, _, assets, drivers = _current_environment(component_id, repo_root)
    return ProvenanceKey(
        spec_bundle_hash=_get(bundle, "spec_bundle_hash"),
        spec_bundle_parts=dict(_get(bundle, "spec_bundle_parts")),
        gate_versions=gate_versions,
        assets=assets,
        drivers=drivers,
        indirect_code=dict(_get(bundle, "indirect_code")),
        testing_hash=_get(bundle, "testing_hash"),
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,
                     spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    manifest_path = repo_root / "gen" / slug / ".provenance.json"
    if not manifest_path.is_file():
        return _result("no manifest")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)

    recorded_code = manifest.get("code_files")
    code_changes = []
    if isinstance(recorded_code, dict):
        writer = _load("gen/provenance-writer", "provenance_writer", repo_root)
        current_code = dict(writer.code_files(component_id, repo_root))
        code_changes = sorted(
            path for path in set(recorded_code) | set(current_code)
            if path not in recorded_code or path not in current_code
            or recorded_code[path] != current_code[path]
        )

    env_cache = []

    def environment():
        if not env_cache:
            env_cache.append(_environment_verdict(component_id, repo_root, manifest))
        return env_cache[0]

    commit_cache = []

    def commit_info():
        if not commit_cache:
            commit_cache.append(_manifest_commit(repo_root, slug))
        return commit_cache[0]

    recorded_gates = manifest.get("gate_versions") or {}
    differing = {
        key for key in set(recorded_gates) | set(gate_versions)
        if recorded_gates.get(key) != gate_versions.get(key)
    }
    gates_lenient = "generator" not in differing

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        if (gates_lenient
                and _parts_test(spec_bundle_parts, manifest.get("spec_bundle_parts"))
                and environment()[0] not in _ENV_MISSES):
            return _result("dependency code differs", code_changes=code_changes)
        current_deps = _current_depends_on(repo_root, slug)
        changed, notes = _depends_on_check(manifest, current_deps, commit_info, repo_root, slug)
        reason = "spec_bundle_hash differs"
        if changed:
            reason = "depends_on changed"
        elif gates_lenient:
            commit, _, boundary = commit_info()
            if (commit is not None and not boundary
                    and _spec_inputs_unchanged(repo_root, slug, commit, current_deps)
                    and environment()[0] not in ("assets differ", "drivers differ")):
                reason = "hash formula differs"
        return _result(reason, code_changes=code_changes, notes=notes)

    if differing:
        reason = "gates differ" if gates_lenient else "gate_versions differ"
        return _result(reason, code_changes=code_changes)

    verdict, environment_changes, environment_error = environment()
    if verdict in _ENV_MISSES:
        return _result(verdict, environment_changes=environment_changes,
                       code_changes=code_changes)
    if not isinstance(recorded_code, dict):
        return _result("hash formula differs", code_changes=code_changes)
    if any(path.startswith("gen/") for path in code_changes):
        return _result("code differs", code_changes=code_changes)
    if code_changes:
        return _result("tests differ", code_changes=code_changes)
    record = repo_root / "verification" / slug / ".provenance.json"
    if not record.is_file() or record.read_bytes() != manifest_bytes:
        return _result("records differ", code_changes=code_changes)
    report = manifest.get("verification_report") or {}
    criteria = report.get("criteria") or []
    if any(c.get("kind") == "llm-judge" for c in criteria) and not _judge_trusted():
        return _result("llm-judge results not trusted", code_changes=code_changes)
    if verdict == "environment unavailable":
        return _result(verdict, manifest, environment_error=environment_error,
                       code_changes=code_changes)
    return _result(None, manifest, code_changes=code_changes)


# ---------------------------------------------------------------- sealed

def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_owners(owners):
    return isinstance(owners, list) and len(owners) > 0 and all(
        _matches(_OWNER_RE, owner) for owner in owners
    )


def _valid_source_path(source_path):
    return _matches(_SOURCE_PATH_RE, source_path) and source_path.split("/")[0] != "gen"


def _field(lines, pattern):
    for line in lines:
        match = re.fullmatch(pattern, line)
        if match:
            return match.group(1)
    return None


def _source_hash(root):
    digest = hashlib.sha256()
    files = sorted(
        (path.relative_to(root).as_posix(), path)
        for path in root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.relative_to(root).parts[:-1]
        and path.name != ".sealed-provenance.json"
    )
    for rel, path in files:
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    lines = _frontmatter_lines(repo_root, _slug(component_id))
    if "sealed: true" not in lines:
        return None
    owners_text = _field(lines, r"owners:\s*\[(.*)\]")
    source_path = _field(lines, r"source_path:\s*(.*)")
    if owners_text is None or source_path is None:
        raise ValueError("sealed component.md needs owners and source_path lines")
    owners = [owner.strip() for owner in owners_text.split(",")]
    if not _valid_owners(owners):
        raise ValueError(f"invalid owners: {owners_text}")
    if not _valid_source_path(source_path):
        raise ValueError(f"invalid source_path: {source_path}")
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=_source_hash(repo_root / source_path),
        verifier_version=_get(verifier, "GATE_VERSION"),
    )


def _valid_sealed(doc):
    if not isinstance(doc, dict) or set(doc) != _SEALED_KEYS:
        return False
    ch = doc["characterization"]
    if not isinstance(ch, dict) or set(ch) != _CHARACTERIZATION_KEYS:
        return False
    passed = ch["criteria_passed"]
    total = ch["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        return False
    return (
        doc["kind"] == "sealed-provenance"
        and _is_int(doc["version"]) and doc["version"] == 1
        and _matches(_COMPONENT_RE, doc["component_id"])
        and _valid_owners(doc["owners"])
        and _valid_source_path(doc["source_path"])
        and _matches(_HASH_RE, doc["source_hash"])
        and _matches(_VERIFIER_RE, doc["verifier_version"])
        and ch["overall"] in ("pass", "fail")
        and (ch["overall"] != "pass" or (total >= 1 and passed == total))
        and _matches(_WRITTEN_AT_RE, doc["written_at"])
    )


def _sealed_result(reason, manifest=None):
    hit = reason is None
    return {
        "hit": hit,
        "sealed": reason != "not_sealed",
        "reason": reason,
        "verification_report": (
            {"overall": manifest["characterization"]["overall"]} if hit else None
        ),
        "license_scan": None,
        "secret_scan": None,
        "owners": manifest["owners"] if hit else None,
        "source_hash": manifest["source_hash"] if hit else None,
        "written_at": manifest["written_at"] if hit else None,
    }


def check_sealed_provenance(component_id, repo_root):
    repo_root = Path(repo_root)
    key = current_sealed_key(component_id, repo_root)
    if key is None:
        return _sealed_result("not_sealed")
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_result("manifest_missing")
    try:
        doc = json.loads(path.read_bytes())
    except (OSError, ValueError):
        doc = None
    if not _valid_sealed(doc):
        return _sealed_result("manifest_invalid")
    if (doc["component_id"] != "comp-" + _slug(component_id)
            or doc["source_path"] != key.source_path):
        return _sealed_result("component_mismatch")
    if doc["source_hash"] != key.source_hash:
        return _sealed_result("source_changed")
    if doc["owners"] != key.owners:
        return _sealed_result("owners_changed")
    if doc["verifier_version"] != key.verifier_version:
        return _sealed_result("verifier_changed")
    if doc["characterization"]["overall"] != "pass":
        return _sealed_result("characterization_failed")
    return _sealed_result(None, doc)


# ---------------------------------------------------------------- CLI

def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return _usage_error("missing subcommand check")
    if args[0] != "check":
        return _usage_error(f"unknown subcommand: {args[0]}")
    values = {}
    positionals = []
    i = 1
    while i < len(args):
        token = args[i]
        name, sep, value = token.partition("=")
        if name in _FLAGS:
            if not sep:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = args[i]
            values[name] = value
        elif token.startswith("-") or positionals:
            return _usage_error(f"unknown argument: {token}")
        else:
            positionals.append(token)
        i += 1

    if not positionals:
        return _usage_error("missing <component-id>")
    if "--spec-bundle-hash" not in values:
        return _usage_error("missing --spec-bundle-hash")
    if "--gate-versions" not in values:
        return _usage_error("missing --gate-versions")
    component_id = positionals[0]
    if not re.fullmatch(r"(comp-)?[a-z0-9]+(-[a-z0-9]+)*", component_id):
        return _usage_error(f"invalid component id: {component_id}")
    spec_bundle_hash = values["--spec-bundle-hash"]
    if not re.fullmatch(r"sha256:[0-9a-f]+", spec_bundle_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    try:
        gate_versions = json.loads(values["--gate-versions"])
    except ValueError:
        gate_versions = None
    if not isinstance(gate_versions, dict) or not all(
        isinstance(v, str) for v in gate_versions.values()
    ):
        return _usage_error("--gate-versions must be a JSON object of strings")
    output_format = values.get("--format", "text")
    if output_format not in ("json", "text"):
        return _usage_error(f"invalid --format: {output_format}")

    result = check_provenance(
        component_id, spec_bundle_hash, gate_versions,
        Path(values.get("--repo-root", ".")),
    )
    if output_format == "json":
        print(json.dumps(result))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
