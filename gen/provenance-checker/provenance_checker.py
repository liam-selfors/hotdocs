"""Provenance checker: decides whether a committed provenance manifest still
proves a component verified against the current spec state."""

import dataclasses
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)
_FLAGS = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")
_ID_RE = re.compile(r"(comp-)?[a-z0-9]+(-[a-z0-9]+)*")
_HASH_RE = re.compile(r"sha256:[0-9a-f]+")

_COMPONENT_ID_RE = re.compile(r"comp-[a-z0-9]+(-[a-z0-9]+)*")
_OWNER_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_SOURCE_PATH_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?")
_SOURCE_HASH_RE = re.compile(r"sha256:[0-9a-f]{64}")
_VERIFIER_RE = re.compile(r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+")
_WRITTEN_AT_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path", "source_hash",
    "verifier_version", "characterization", "written_at",
}
_CHARACTERIZATION_KEYS = {"overall", "criteria_passed", "criteria_total"}
_ENV_KEYS = ("versions", "lockfile_sha256", "adapter_sha256")
_MISSING = object()


@dataclasses.dataclass
class ProvenanceCheckResult:
    hit: bool
    reason: str | None
    verification_report: object
    license_scan: object
    secret_scan: object
    environment_changes: list
    environment_error: str | None

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def to_dict(self):
        return dataclasses.asdict(self)


@dataclasses.dataclass
class ProvenanceKey:
    spec_bundle_hash: str
    spec_bundle_parts: dict
    gate_versions: dict
    assets: list
    drivers: list


@dataclasses.dataclass
class SealedKey:
    owners: list
    source_path: str
    source_hash: str
    verifier_version: str


# ---------------------------------------------------------------- helpers


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _dep_dir(slug, repo_root):
    rel = Path("pipeline", "criterion-compiler") if slug == "criterion-compiler" else Path("gen", slug)
    directory = repo_root / rel
    if directory.is_dir():
        return directory
    return _tool_root() / rel


def _load_dep(slug, repo_root):
    module = slug.replace("-", "_")
    directory = _dep_dir(slug, repo_root)
    path = directory / f"{module}.py"
    locations = None
    if not path.is_file():
        path = directory / module / "__init__.py"
        locations = [str(path.parent)]
    name = f"_provenance_checker_dep_{module}"
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=locations)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = previous
    return mod


def _frontmatter(repo_root, slug):
    path = repo_root / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    fm = []
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            fm.append(line)
    return fm


def _field(fm, key):
    for line in fm:
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return None


def _is_sealed(repo_root, slug):
    fm = _frontmatter(repo_root, slug)
    return fm is not None and any(line.strip() == "sealed: true" for line in fm)


def _current_env(component_id, repo_root):
    """Return (ok, failure_message, assets, drivers) per R-PROVCHECK-009."""
    if _is_sealed(repo_root, _slug(component_id)):
        return True, None, [], []
    run_environment = _load_dep("run-environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    ok = _get(env, "ok")
    message = _get(env, "failure_message")
    assets = list(_get(env, "assets") or [])
    drivers = list(_get(env, "drivers") or [])
    close = _get(env, "close")
    if callable(close):
        close()
    return ok, message, assets, drivers


# ------------------------------------------------------- provenance key


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load_dep("spec-bundle-assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts") or {})
    compiler = _load_dep("criterion-compiler", repo_root).GATE_VERSION
    generated_test = _load_dep("test-author", repo_root).GATE_VERSION
    verifier = _load_dep("verifier-orchestrator", repo_root).GATE_VERSION
    license_scanner = _load_dep("license-scanner", repo_root).gate_version(repo_root)
    secret_scanner = _load_dep("secret-scanner", repo_root).gate_version(repo_root)
    generator = _load_dep("generator", repo_root)
    gate_versions = {
        "compiler": compiler,
        "generated_test": generated_test,
        "verifier": verifier,
        "license_scanner": license_scanner,
        "secret_scanner": secret_scanner,
        "generator": f"{generator.GATE_VERSION}+{generator.PROMPT_VERSION}",
    }
    _ok, _message, assets, drivers = _current_env(component_id, repo_root)
    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions=gate_versions,
        assets=assets,
        drivers=drivers,
    )


# ------------------------------------------------------ provenance check


def _miss(reason, environment_changes=None, environment_error=None):
    return ProvenanceCheckResult(
        hit=False,
        reason=reason,
        verification_report=None,
        license_scan=None,
        secret_scan=None,
        environment_changes=environment_changes or [],
        environment_error=environment_error,
    )


def _env_only(manifest_list, current_list):
    if len(manifest_list) != len(current_list):
        return False
    for m, c in zip(manifest_list, current_list):
        if not isinstance(m, dict) or set(m) != set(c):
            return False
        for key in c:
            if key not in _ENV_KEYS and m[key] != c[key]:
                return False
    return True


def _env_reason(manifest, assets, drivers):
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    env_only = _env_only(m_assets, assets) and _env_only(m_drivers, drivers)
    if m_assets != assets:
        return "environment differs" if env_only else "assets differ"
    if m_drivers != drivers:
        return "environment differs" if env_only else "drivers differ"
    return None


def _show(value):
    return value if isinstance(value, str) else json.dumps(value)


def _pair_changes(label, m, c):
    lines = []
    if m.get("adapter_sha256") != c.get("adapter_sha256"):
        lines.append(f"{label}: adapter changed")
    if m.get("lockfile_sha256") != c.get("lockfile_sha256"):
        lines.append(f"{label}: lockfile changed")
    mv = m.get("versions")
    cv = c.get("versions")
    mv = mv if isinstance(mv, dict) else {}
    cv = cv if isinstance(cv, dict) else {}
    for key in sorted(set(mv) | set(cv)):
        old = mv.get(key, _MISSING)
        new = cv.get(key, _MISSING)
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                if name not in old:
                    lines.append(f"{label}: {name} added ({_show(new[name])})")
                elif name not in new:
                    lines.append(f"{label}: {name} removed ({_show(old[name])})")
                elif old[name] != new[name]:
                    lines.append(f"{label}: {name} {_show(old[name])} -> {_show(new[name])}")
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {key} {old} -> {new}")
        else:
            lines.append(f"{label}: {key} changed")
    return lines


def _environment_changes(manifest, assets, drivers):
    lines = []
    for m, c in zip(manifest.get("assets") or [], assets):
        label = c["kind"] if c["path"] == "." else c["path"]
        lines.extend(_pair_changes(label, m, c))
    for m, c in zip(manifest.get("drivers") or [], drivers):
        lines.extend(_pair_changes(c["name"], m, c))
    return lines


def _parts_apply(manifest, spec_bundle_parts):
    if spec_bundle_parts is None:
        return False
    parts = manifest.get("spec_bundle_parts")
    return (
        isinstance(parts, dict)
        and parts.get("spec") == spec_bundle_parts.get("spec")
        and parts.get("dependency_code") != spec_bundle_parts.get("dependency_code")
    )


def _git(repo_root, *args):
    """Run git at repo_root; return the completed process on exit 0, else None."""
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            capture_output=True,
            text=True,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        )
    except OSError:
        return None
    return proc if proc.returncode == 0 else None


def _spec_inputs_unchanged(slug, repo_root):
    rel = f"gen/{slug}/.provenance.json"
    if _git(repo_root, "ls-files", "--error-unmatch", "--", rel) is None:
        return False
    if _git(repo_root, "diff", "--quiet", "HEAD", "--", rel) is None:
        return False
    log = _git(repo_root, "log", "-1", "--format=%H", "--", rel)
    if log is None:
        return False
    commit = log.stdout.strip()
    fm = _frontmatter(repo_root, slug) or []
    deps_text = _field(fm, "depends_on") or "[]"
    deps = [d.strip() for d in deps_text.strip("[]").split(",") if d.strip()]
    paths = [
        f"specs/components/{slug}/",
        "specs/architecture/",
        "specs/asset-kinds/",
        "specs/glossary.md",
    ] + [f"specs/components/{_slug(dep)}/interface/" for dep in deps]
    return _git(repo_root, "diff", "--quiet", commit, "--", *paths) is not None


def _trust_judge():
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    path = repo_root / "gen" / slug / ".provenance.json"
    if not path.is_file():
        return _miss("no manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))

    m_gates = manifest.get("gate_versions") or {}
    differing = {
        key for key in set(m_gates) | set(gate_versions)
        if m_gates.get(key) != gate_versions.get(key)
    }
    producer_same = "generator" not in differing

    cache = []

    def env():
        if not cache:
            ok, message, assets, drivers = _current_env(component_id, repo_root)
            reason = _env_reason(manifest, assets, drivers) if ok else None
            cache.append((ok, message, assets, drivers, reason))
        return cache[0]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        if producer_same and _parts_apply(manifest, spec_bundle_parts):
            ok, _message, _assets, _drivers, reason = env()
            if ok and reason is None:
                return _miss("dependency code differs")
        if producer_same and _spec_inputs_unchanged(slug, repo_root):
            ok, _message, _assets, _drivers, reason = env()
            if ok and reason in (None, "environment differs"):
                return _miss("hash formula differs")
        return _miss("spec_bundle_hash differs")

    if differing:
        return _miss("gates differ" if producer_same else "gate_versions differ")

    ok, message, assets, drivers, reason = env()
    if not ok:
        return _miss("environment unavailable", environment_error=message)
    if reason == "environment differs":
        return _miss(reason, environment_changes=_environment_changes(manifest, assets, drivers))
    if reason is not None:
        return _miss(reason)

    report = manifest.get("verification_report") or {}
    criteria = report.get("criteria") or []
    if any(c.get("kind") == "llm-judge" for c in criteria) and not _trust_judge():
        return _miss("llm-judge results not trusted")

    return ProvenanceCheckResult(
        hit=True,
        reason=None,
        verification_report=manifest.get("verification_report"),
        license_scan=manifest.get("license_scan"),
        secret_scan=manifest.get("secret_scan"),
        environment_changes=[],
        environment_error=None,
    )


# ------------------------------------------------------------ sealed


def _valid_owners(owners):
    return (
        isinstance(owners, list)
        and len(owners) > 0
        and all(isinstance(o, str) and _OWNER_RE.fullmatch(o) for o in owners)
    )


def _valid_source_path(source_path):
    return (
        isinstance(source_path, str)
        and _SOURCE_PATH_RE.fullmatch(source_path) is not None
        and source_path.split("/")[0] != "gen"
    )


def _is_int(value):
    return type(value) is int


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
    if overall == "pass" and (total < 1 or passed != total):
        return False
    return (
        doc["kind"] == "sealed-provenance"
        and _is_int(doc["version"]) and doc["version"] == 1
        and isinstance(doc["component_id"], str)
        and _COMPONENT_ID_RE.fullmatch(doc["component_id"]) is not None
        and _valid_owners(doc["owners"])
        and _valid_source_path(doc["source_path"])
        and isinstance(doc["source_hash"], str)
        and _SOURCE_HASH_RE.fullmatch(doc["source_hash"]) is not None
        and isinstance(doc["verifier_version"], str)
        and _VERIFIER_RE.fullmatch(doc["verifier_version"]) is not None
        and isinstance(doc["written_at"], str)
        and _WRITTEN_AT_RE.fullmatch(doc["written_at"]) is not None
    )


def _source_hash(base):
    digest = hashlib.sha256()
    if base.is_dir():
        files = []
        for path in base.rglob("*"):
            rel = path.relative_to(base)
            if (
                path.is_file()
                and "__pycache__" not in rel.parts[:-1]
                and path.name != ".sealed-provenance.json"
            ):
                files.append((rel.as_posix(), path))
        for rel, path in sorted(files):
            digest.update(rel.encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    if not _is_sealed(repo_root, slug):
        return None
    fm = _frontmatter(repo_root, slug)
    owners_text = _field(fm, "owners")
    if owners_text is None or not (owners_text.startswith("[") and owners_text.endswith("]")):
        raise ValueError(f"{component_id}: component.md has no valid owners line")
    owners = [o.strip() for o in owners_text[1:-1].split(",")]
    if not _valid_owners(owners):
        raise ValueError(f"{component_id}: component.md owners are invalid")
    source_path = _field(fm, "source_path")
    if source_path is None or not _valid_source_path(source_path):
        raise ValueError(f"{component_id}: component.md has no valid source_path line")
    verifier_version = _load_dep("verifier-orchestrator", repo_root).GATE_VERSION
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=_source_hash(repo_root / source_path),
        verifier_version=verifier_version,
    )


def _sealed_miss(reason):
    return {
        "hit": False,
        "sealed": reason != "not_sealed",
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }


def check_sealed_provenance(component_id, repo_root):
    repo_root = Path(repo_root)
    key = current_sealed_key(component_id, repo_root)
    if key is None:
        return _sealed_miss("not_sealed")
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_miss("manifest_missing")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_miss("manifest_invalid")
    if not _valid_sealed(doc):
        return _sealed_miss("manifest_invalid")
    if doc["component_id"] != "comp-" + _slug(component_id) or doc["source_path"] != key.source_path:
        return _sealed_miss("component_mismatch")
    if doc["source_hash"] != key.source_hash:
        return _sealed_miss("source_changed")
    if doc["owners"] != key.owners:
        return _sealed_miss("owners_changed")
    if doc["verifier_version"] != key.verifier_version:
        return _sealed_miss("verifier_changed")
    if doc["characterization"]["overall"] != "pass":
        return _sealed_miss("characterization_failed")
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": doc["characterization"]["overall"]},
        "license_scan": None,
        "secret_scan": None,
        "owners": doc["owners"],
        "source_hash": doc["source_hash"],
        "written_at": doc["written_at"],
    }


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] != "check":
        return _usage_error("expected subcommand 'check'")
    values = {}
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
    component_id = positional[0]
    if _ID_RE.fullmatch(component_id) is None:
        return _usage_error(f"invalid component id: {component_id}")
    spec_bundle_hash = values.get("--spec-bundle-hash")
    if spec_bundle_hash is None:
        return _usage_error("missing --spec-bundle-hash")
    if _HASH_RE.fullmatch(spec_bundle_hash) is None:
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    gate_text = values.get("--gate-versions")
    if gate_text is None:
        return _usage_error("missing --gate-versions")
    try:
        gate_versions = json.loads(gate_text)
    except ValueError:
        gate_versions = None
    if not isinstance(gate_versions, dict) or not all(isinstance(v, str) for v in gate_versions.values()):
        return _usage_error("--gate-versions must be a JSON object of strings")
    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    repo_root = Path(values.get("--repo-root", "."))

    result = check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root)
    if fmt == "json":
        print(json.dumps(result.to_dict()))
    else:
        print(f"{'hit' if result.hit else 'miss'} {component_id}")
    return 0
