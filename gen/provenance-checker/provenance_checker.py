"""Provenance checker: decides whether a committed provenance manifest proves
a component was already verified against the current spec state."""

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

USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)

_FLAGS = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")

_ID_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_HASH_RE = r"sha256:[0-9a-f]+"

_COMPONENT_ID_RE = r"comp-[a-z0-9]+(-[a-z0-9]+)*"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_SOURCE_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"
_WRITTEN_AT_RE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"

_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path",
    "source_hash", "verifier_version", "characterization", "written_at",
}
_CHARACTERIZATION_KEYS = {"overall", "criteria_passed", "criteria_total"}

_ENV_KEYS = {"versions", "lockfile_sha256", "adapter_sha256"}


# ---------------------------------------------------------------------------
# Result and key types
# ---------------------------------------------------------------------------


class ProvenanceCheckResult(dict):
    """A ProvenanceCheckResult, readable as a dict or by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


@dataclass
class ProvenanceKey:
    spec_bundle_hash: str
    spec_bundle_parts: dict
    gate_versions: dict
    assets: list
    drivers: list


@dataclass
class SealedKey:
    owners: list
    source_path: str
    source_hash: str
    verifier_version: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load(rel_dir, module, repo_root):
    directory = Path(repo_root) / rel_dir
    if not directory.is_dir():
        directory = _tool_root() / rel_dir
    path = directory / f"{module}.py"
    locations = None
    if not path.is_file():
        path = directory / module / "__init__.py"
        locations = [str(path.parent)]
    name = f"_provenance_checker_dep_{module}"
    spec = importlib.util.spec_from_file_location(
        name, path, submodule_search_locations=locations
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


def _frontmatter(text):
    lines = text.splitlines()
    marks = [i for i, line in enumerate(lines) if line.strip() == "---"][:2]
    if len(marks) < 2:
        return ""
    return "\n".join(lines[marks[0] + 1:marks[1]])


def _fm_lines(text):
    return [line.strip() for line in _frontmatter(text).splitlines()]


def _component_md(repo_root, slug):
    return Path(repo_root) / "specs" / "components" / slug / "component.md"


def _is_sealed(repo_root, slug):
    path = _component_md(repo_root, slug)
    return path.is_file() and "sealed: true" in _fm_lines(path.read_text(encoding="utf-8"))


def _depends_on(text):
    data = yaml.safe_load(_frontmatter(text)) or {}
    return set(data.get("depends_on") or [])


def _current_depends_on(repo_root, slug):
    path = _component_md(repo_root, slug)
    if not path.is_file():
        return set()
    return _depends_on(path.read_text(encoding="utf-8"))


def _git(repo_root, *args):
    return subprocess.run(
        ["git", *args], cwd=repo_root, capture_output=True, text=True
    )


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _valid_owners(value):
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(_matches(_OWNER_RE, o) for o in value)
    )


def _valid_source_path(value):
    return _matches(_SOURCE_PATH_RE, value) and value.split("/")[0] != "gen"


def _is_int(value):
    return type(value) is int


# ---------------------------------------------------------------------------
# Current key
# ---------------------------------------------------------------------------


def _current_environment(component_id, repo_root, slug):
    if _is_sealed(repo_root, slug):
        return True, None, [], []
    run_environment = _load("gen/run-environment", "run_environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    try:
        ok = _get(env, "ok")
        message = _get(env, "failure_message")
        assets = _get(env, "assets")
        drivers = _get(env, "drivers")
    finally:
        _get(env, "close")()
    return ok, message, assets, drivers


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    assembler = _load("gen/spec-bundle-assembler", "spec_bundle_assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts"))
    compiler = _load("pipeline/criterion-compiler", "criterion_compiler", repo_root)
    compiler_version = compiler.GATE_VERSION
    author = _load("gen/test-author", "test_author", repo_root)
    author_version = author.GATE_VERSION
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    verifier_version = verifier.GATE_VERSION
    license_scanner = _load("gen/license-scanner", "license_scanner", repo_root)
    license_version = license_scanner.gate_version(repo_root)
    secret_scanner = _load("gen/secret-scanner", "secret_scanner", repo_root)
    secret_version = secret_scanner.gate_version(repo_root)
    generator = _load("gen/generator", "generator", repo_root)
    generator_version = f"{generator.GATE_VERSION}+{generator.PROMPT_VERSION}"
    gate_versions = {
        "compiler": compiler_version,
        "generated_test": author_version,
        "verifier": verifier_version,
        "license_scanner": license_version,
        "secret_scanner": secret_version,
        "generator": generator_version,
    }
    _ok, _message, assets, drivers = _current_environment(component_id, repo_root, slug)
    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions=gate_versions,
        assets=list(assets),
        drivers=list(drivers),
    )


# ---------------------------------------------------------------------------
# Environment comparison
# ---------------------------------------------------------------------------


def _env_only(manifest_list, current_list):
    return len(manifest_list) == len(current_list) and all(
        isinstance(m, dict)
        and set(m) == set(c)
        and all(m[k] == c[k] for k in c if k not in _ENV_KEYS)
        for m, c in zip(manifest_list, current_list)
    )


def _fmt(value):
    return value if isinstance(value, str) else json.dumps(value)


def _entry_changes(label, m, c):
    lines = []
    if m.get("adapter_sha256") != c.get("adapter_sha256"):
        lines.append(f"{label}: adapter changed")
    if m.get("lockfile_sha256") != c.get("lockfile_sha256"):
        lines.append(f"{label}: lockfile changed")
    mv = m.get("versions")
    cv = c.get("versions")
    mv = mv if isinstance(mv, dict) else {}
    cv = cv if isinstance(cv, dict) else {}
    for k in sorted(set(mv) | set(cv)):
        if k in mv and k in cv and mv[k] == cv[k]:
            continue
        old = mv.get(k)
        new = cv.get(k)
        if k in mv and k in cv and isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                if name not in old:
                    lines.append(f"{label}: {name} added ({_fmt(new[name])})")
                elif name not in new:
                    lines.append(f"{label}: {name} removed ({_fmt(old[name])})")
                elif old[name] != new[name]:
                    lines.append(f"{label}: {name} {_fmt(old[name])} -> {_fmt(new[name])}")
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {k} {old} -> {new}")
        else:
            lines.append(f"{label}: {k} changed")
    return lines


def _environment_changes(m_assets, assets, m_drivers, drivers):
    changes = []
    for m, c in zip(m_assets, assets):
        label = c.get("kind") if c.get("path") == "." else c.get("path")
        changes.extend(_entry_changes(label, m, c))
    for m, c in zip(m_drivers, drivers):
        changes.extend(_entry_changes(c.get("name"), m, c))
    return changes


def _compare_environment(component_id, repo_root, slug, manifest):
    ok, message, assets, drivers = _current_environment(component_id, repo_root, slug)
    if not ok:
        return "environment unavailable", [], message
    assets = list(assets)
    drivers = list(drivers)
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    if m_assets == assets and m_drivers == drivers:
        return None, [], None
    if _env_only(m_assets, assets) and _env_only(m_drivers, drivers):
        changes = _environment_changes(m_assets, assets, m_drivers, drivers)
        return "environment differs", changes, None
    if m_assets != assets:
        return "assets differ", [], None
    return "drivers differ", [], None


# ---------------------------------------------------------------------------
# Git history checks
# ---------------------------------------------------------------------------


def _recorded_commit(repo_root, slug):
    rel = f"gen/{slug}/.provenance.json"
    if _git(repo_root, "rev-parse", "--git-dir").returncode != 0:
        return None, "not a git repository", False
    if _git(repo_root, "status", "--porcelain", "--", rel).stdout.strip():
        return None, "manifest not committed", False
    commit = _git(repo_root, "log", "-1", "--format=%H", "--", rel).stdout.strip()
    if not commit:
        return None, "manifest not committed", False
    shallow_rel = _git(repo_root, "rev-parse", "--git-path", "shallow").stdout.strip()
    shallow = Path(repo_root) / shallow_rel
    boundary = shallow.is_file() and commit in shallow.read_text().splitlines()
    return commit, None, boundary


def _depends_on_check(manifest, current, repo_root, slug, git_state):
    if "depends_on" in manifest:
        return set(manifest["depends_on"] or []) != current, None
    commit, why, boundary = git_state()
    if commit is None:
        return False, why
    shown = _git(repo_root, "show", f"{commit}:./specs/components/{slug}/component.md")
    if shown.returncode != 0:
        return False, f"spec not available at {commit[:8]}"
    if _depends_on(shown.stdout) != current:
        return True, None
    if boundary:
        return False, f"history before {commit[:8]} not available (shallow clone)"
    return False, None


def _spec_inputs_unchanged(repo_root, slug, commit, deps):
    paths = [
        f"specs/components/{slug}/",
        "specs/architecture/",
        "specs/asset-kinds/",
        "specs/glossary.md",
    ]
    excludes = []
    for dep in sorted(deps):
        dep_slug = _slug(dep)
        paths.append(f"specs/components/{dep_slug}/interface/")
        paths.append(f"gen/{dep_slug}/")
        excludes.append(f":(exclude)gen/{dep_slug}/.provenance.json")
    result = _git(repo_root, "diff", "--quiet", commit, "--", *paths, *excludes)
    return result.returncode == 0


# ---------------------------------------------------------------------------
# check_provenance
# ---------------------------------------------------------------------------


def _miss(reason, code_changes=(), environment_changes=(), environment_error=None, notes=()):
    return ProvenanceCheckResult(
        hit=False,
        reason=reason,
        verification_report=None,
        license_scan=None,
        secret_scan=None,
        environment_changes=list(environment_changes),
        environment_error=environment_error,
        code_changes=list(code_changes),
        notes=list(notes),
    )


def _trust_judge():
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def _has_llm_judge(manifest):
    report = manifest.get("verification_report") or {}
    return any(c.get("kind") == "llm-judge" for c in report.get("criteria") or [])


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    gen_manifest = repo_root / "gen" / slug / ".provenance.json"
    if not gen_manifest.exists():
        return _miss("no manifest")
    raw = gen_manifest.read_bytes()
    manifest = json.loads(raw)

    recorded_code = manifest.get("code_files")
    code_changes = []
    if isinstance(recorded_code, dict):
        writer = _load("gen/provenance-writer", "provenance_writer", repo_root)
        current_code = dict(writer.code_files(component_id, repo_root))
        code_changes = sorted(
            p for p in set(recorded_code) | set(current_code)
            if p not in recorded_code or p not in current_code
            or recorded_code[p] != current_code[p]
        )

    recorded_gates = manifest.get("gate_versions") or {}
    differing = {
        k for k in set(recorded_gates) | set(gate_versions)
        if recorded_gates.get(k) != gate_versions.get(k)
    }
    gates_allowed = "generator" not in differing

    env_memo = []

    def env():
        if not env_memo:
            env_memo.append(_compare_environment(component_id, repo_root, slug, manifest))
        return env_memo[0]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        recorded_parts = manifest.get("spec_bundle_parts")
        if (
            spec_bundle_parts is not None
            and isinstance(recorded_parts, dict)
            and recorded_parts.get("spec") == spec_bundle_parts.get("spec")
            and recorded_parts.get("dependency_code") != spec_bundle_parts.get("dependency_code")
            and gates_allowed
            and env()[0] is None
        ):
            return _miss("dependency code differs", code_changes)

        git_memo = []

        def git_state():
            if not git_memo:
                git_memo.append(_recorded_commit(repo_root, slug))
            return git_memo[0]

        current_deps = _current_depends_on(repo_root, slug)
        changed, why = _depends_on_check(manifest, current_deps, repo_root, slug, git_state)
        if changed:
            return _miss("depends_on changed", code_changes)
        notes = [f"couldn't compare depends_on: {why}"] if why else []

        reason = "spec_bundle_hash differs"
        if gates_allowed:
            commit, _why, boundary = git_state()
            if (
                commit is not None
                and not boundary
                and _spec_inputs_unchanged(repo_root, slug, commit, current_deps)
                and env()[0] in (None, "environment differs")
            ):
                reason = "hash formula differs"
        return _miss(reason, code_changes, notes=notes)

    if differing:
        return _miss("gates differ" if gates_allowed else "gate_versions differ", code_changes)

    env_reason, env_changes, env_error = env()
    if env_reason is not None:
        return _miss(env_reason, code_changes, env_changes, env_error)

    if not isinstance(recorded_code, dict):
        return _miss("hash formula differs", code_changes)
    if any(p.startswith("gen/") for p in code_changes):
        return _miss("code differs", code_changes)
    if code_changes:
        return _miss("tests differ", code_changes)
    verification_manifest = repo_root / "verification" / slug / ".provenance.json"
    if not verification_manifest.exists() or verification_manifest.read_bytes() != raw:
        return _miss("records differ", code_changes)
    if _has_llm_judge(manifest) and not _trust_judge():
        return _miss("llm-judge results not trusted", code_changes)

    return ProvenanceCheckResult(
        hit=True,
        reason=None,
        verification_report=manifest.get("verification_report"),
        license_scan=manifest.get("license_scan"),
        secret_scan=manifest.get("secret_scan"),
        environment_changes=[],
        environment_error=None,
        code_changes=code_changes,
        notes=[],
    )


# ---------------------------------------------------------------------------
# Sealed components
# ---------------------------------------------------------------------------


def _field(lines, name):
    prefix = name + ":"
    for line in lines:
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    raise ValueError(f"{name} missing from component.md frontmatter")


def _parse_owners(value):
    if not (value.startswith("[") and value.endswith("]")):
        raise ValueError("owners is not a list")
    owners = [item.strip() for item in value[1:-1].split(",")]
    if not _valid_owners(owners):
        raise ValueError("owners is not valid")
    return owners


def _source_hash(base):
    files = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for filename in filenames:
            if filename != ".sealed-provenance.json":
                full = Path(dirpath) / filename
                files.append((full.relative_to(base).as_posix(), full))
    digest = hashlib.sha256()
    for rel, full in sorted(files):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(full.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    path = _component_md(repo_root, _slug(component_id))
    if not path.is_file():
        return None
    lines = _fm_lines(path.read_text(encoding="utf-8"))
    if "sealed: true" not in lines:
        return None
    owners = _parse_owners(_field(lines, "owners"))
    source_path = _field(lines, "source_path")
    if not _valid_source_path(source_path):
        raise ValueError("source_path is not valid")
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=_source_hash(repo_root / source_path),
        verifier_version=verifier.GATE_VERSION,
    )


def _valid_sealed(doc):
    if not isinstance(doc, dict) or set(doc) != _SEALED_KEYS:
        return False
    characterization = doc["characterization"]
    if not isinstance(characterization, dict) or set(characterization) != _CHARACTERIZATION_KEYS:
        return False
    overall = characterization["overall"]
    passed = characterization["criteria_passed"]
    total = characterization["criteria_total"]
    if overall not in ("pass", "fail") or not _is_int(passed) or not _is_int(total):
        return False
    if not 0 <= passed <= total:
        return False
    if overall == "pass" and not (total >= 1 and passed == total):
        return False
    return (
        doc["kind"] == "sealed-provenance"
        and _is_int(doc["version"])
        and doc["version"] == 1
        and _matches(_COMPONENT_ID_RE, doc["component_id"])
        and _valid_owners(doc["owners"])
        and _valid_source_path(doc["source_path"])
        and _matches(_SOURCE_HASH_RE, doc["source_hash"])
        and _matches(_VERIFIER_RE, doc["verifier_version"])
        and _matches(_WRITTEN_AT_RE, doc["written_at"])
    )


def _sealed_result(reason, sealed=True, doc=None):
    hit = reason is None
    return {
        "hit": hit,
        "sealed": sealed,
        "reason": reason,
        "verification_report": {"overall": doc["characterization"]["overall"]} if hit else None,
        "license_scan": None,
        "secret_scan": None,
        "owners": doc["owners"] if hit else None,
        "source_hash": doc["source_hash"] if hit else None,
        "written_at": doc["written_at"] if hit else None,
    }


def check_sealed_provenance(component_id, repo_root):
    repo_root = Path(repo_root)
    key = current_sealed_key(component_id, repo_root)
    if key is None:
        return _sealed_result("not_sealed", sealed=False)
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_result("manifest_missing")
    try:
        doc = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return _sealed_result("manifest_invalid")
    if not _valid_sealed(doc):
        return _sealed_result("manifest_invalid")
    if doc["component_id"] != "comp-" + _slug(component_id) or doc["source_path"] != key.source_path:
        return _sealed_result("component_mismatch")
    if doc["source_hash"] != key.source_hash:
        return _sealed_result("source_changed")
    if doc["owners"] != key.owners:
        return _sealed_result("owners_changed")
    if doc["verifier_version"] != key.verifier_version:
        return _sealed_result("verifier_changed")
    if doc["characterization"]["overall"] != "pass":
        return _sealed_result("characterization_failed")
    return _sealed_result(None, doc=doc)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] != "check":
        return _usage_error("expected subcommand 'check'")
    values = {"--repo-root": ".", "--format": "text"}
    positional = []
    i = 1
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in _FLAGS:
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = args[i]
            values[name] = value
        elif token.startswith("-") or positional:
            return _usage_error(f"unknown argument: {token}")
        else:
            positional.append(token)
        i += 1

    if not positional:
        return _usage_error("missing <component-id>")
    for flag in ("--spec-bundle-hash", "--gate-versions"):
        if flag not in values:
            return _usage_error(f"missing {flag}")
    component_id = positional[0]
    if not re.fullmatch(_ID_RE, component_id):
        return _usage_error(f"invalid component id: {component_id}")
    if not re.fullmatch(_HASH_RE, values["--spec-bundle-hash"]):
        return _usage_error("invalid --spec-bundle-hash")
    try:
        gate_versions = json.loads(values["--gate-versions"])
    except ValueError:
        gate_versions = None
    if not isinstance(gate_versions, dict) or not all(
        isinstance(v, str) for v in gate_versions.values()
    ):
        return _usage_error("--gate-versions must be a JSON object of strings")
    if values["--format"] not in ("json", "text"):
        return _usage_error(f"invalid --format: {values['--format']}")

    result = check_provenance(
        component_id, values["--spec-bundle-hash"], gate_versions, Path(values["--repo-root"])
    )
    if values["--format"] == "json":
        print(json.dumps(result))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
