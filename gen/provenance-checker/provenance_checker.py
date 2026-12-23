"""Provenance checker: decide whether a committed provenance manifest still proves
a component verified against the current spec state (and the sealed counterpart)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)

_FLAGS = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")
_SLUG_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_HASH_RE = re.compile(r"sha256:[0-9a-f]+")
_ENV_KEYS = ("versions", "lockfile_sha256", "adapter_sha256")
_MISSING = object()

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


class ProvenanceCheckResult(dict):
    """The check result: a dict that also exposes its keys as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


# ---------------------------------------------------------------- helpers


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _tool_root():
    return next(d.parent for d in Path(__file__).resolve().parents if d.name == "gen")


def _load(rel_dir, module_name, repo_root):
    directory = Path(repo_root) / rel_dir
    if not directory.is_dir():
        directory = _tool_root() / rel_dir
    module_file = directory / f"{module_name}.py"
    if module_file.is_file():
        spec = importlib.util.spec_from_file_location(module_name, module_file)
    else:
        init = directory / module_name / "__init__.py"
        spec = importlib.util.spec_from_file_location(
            module_name, init, submodule_search_locations=[str(init.parent)]
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _frontmatter(repo_root, slug):
    path = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    out = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        out.append(line.strip())
    return out


def _is_sealed(repo_root, slug):
    fm = _frontmatter(repo_root, slug)
    return fm is not None and "sealed: true" in fm


def _line_value(frontmatter, key):
    for line in frontmatter:
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return None


def _list_items(value):
    inner = value[value.index("[") + 1:value.index("]")]
    return [item.strip() for item in inner.split(",")]


def _environment(component_id, repo_root):
    if _is_sealed(repo_root, _slug(component_id)):
        return True, None, [], []
    run_environment = _load("gen/run-environment", "run_environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    ok = bool(_get(env, "ok"))
    failure_message = _get(env, "failure_message")
    assets = list(_get(env, "assets") or [])
    drivers = list(_get(env, "drivers") or [])
    close = _get(env, "close")
    if close is not None:
        close()
    return ok, failure_message, assets, drivers


def _only_environment(manifest_list, current_list):
    return len(manifest_list) == len(current_list) and all(
        isinstance(m, dict)
        and set(m) == set(c)
        and all(m[k] == c[k] for k in c if k not in _ENV_KEYS)
        for m, c in zip(manifest_list, current_list)
    )


def _environment_reason(manifest, assets, drivers):
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    if m_assets != assets:
        reason = "assets differ"
    elif m_drivers != drivers:
        reason = "drivers differ"
    else:
        return None
    if _only_environment(m_assets, assets) and _only_environment(m_drivers, drivers):
        return "environment differs"
    return reason


def _fmt(value):
    return value if isinstance(value, str) else json.dumps(value)


def _entry_changes(m, c, label):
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
                a = old.get(name, _MISSING)
                b = new.get(name, _MISSING)
                if a == b:
                    continue
                if a is _MISSING:
                    lines.append(f"{label}: {name} added ({_fmt(b)})")
                elif b is _MISSING:
                    lines.append(f"{label}: {name} removed ({_fmt(a)})")
                else:
                    lines.append(f"{label}: {name} {_fmt(a)} -> {_fmt(b)}")
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {key} {old} -> {new}")
        else:
            lines.append(f"{label}: {key} changed")
    return lines


def _environment_changes(manifest, assets, drivers):
    lines = []
    for m, c in zip(manifest.get("assets") or [], assets):
        label = c.get("kind") if c.get("path") == "." else c.get("path")
        lines.extend(_entry_changes(m, c, label))
    for m, c in zip(manifest.get("drivers") or [], drivers):
        lines.extend(_entry_changes(m, c, c.get("name")))
    return lines


def _git(repo_root, *args):
    return subprocess.run(
        ["git", *args], cwd=str(repo_root), capture_output=True, text=True
    )


def _spec_unchanged(slug, repo_root):
    rel = f"gen/{slug}/.provenance.json"
    try:
        if _git(repo_root, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
            return False
        status = _git(repo_root, "status", "--porcelain", "--", rel)
        if status.returncode != 0 or status.stdout.strip():
            return False
        log = _git(repo_root, "log", "-1", "--format=%H", "--", rel)
        commit = log.stdout.strip()
        if log.returncode != 0 or not commit:
            return False
        frontmatter = _frontmatter(repo_root, slug) or []
        depends_on = _line_value(frontmatter, "depends_on")
        deps = []
        if depends_on is not None:
            deps = [_slug(d) for d in _list_items(depends_on) if d]
        paths = [
            f"specs/components/{slug}/",
            "specs/architecture/",
            "specs/asset-kinds/",
            "specs/glossary.md",
        ]
        for dep in deps:
            paths += [f"specs/components/{dep}/interface/", f"gen/{dep}/"]
        excludes = [f":(exclude)gen/{dep}/.provenance.json" for dep in deps]
        diff = _git(repo_root, "diff", "--quiet", commit, "--", *paths, *excludes)
        return diff.returncode == 0
    except OSError:
        return False


def _result(hit, reason, manifest=None, environment_changes=None,
            environment_error=None, code_changes=None):
    return ProvenanceCheckResult(
        hit=hit,
        reason=reason,
        verification_report=manifest.get("verification_report") if hit else None,
        license_scan=manifest.get("license_scan") if hit else None,
        secret_scan=manifest.get("secret_scan") if hit else None,
        environment_changes=list(environment_changes or []),
        environment_error=environment_error,
        code_changes=list(code_changes or []),
    )


# ---------------------------------------------------------------- library


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load("gen/spec-bundle-assembler", "spec_bundle_assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts") or {})
    compiler = _load("pipeline/criterion-compiler", "criterion_compiler", repo_root)
    compiler_version = compiler.GATE_VERSION
    test_author = _load("gen/test-author", "test_author", repo_root)
    test_version = test_author.GATE_VERSION
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    verifier_version = verifier.GATE_VERSION
    license_scanner = _load("gen/license-scanner", "license_scanner", repo_root)
    license_version = license_scanner.gate_version(repo_root)
    secret_scanner = _load("gen/secret-scanner", "secret_scanner", repo_root)
    secret_version = secret_scanner.gate_version(repo_root)
    generator = _load("gen/generator", "generator", repo_root)
    generator_version = f"{generator.GATE_VERSION}+{generator.PROMPT_VERSION}"
    _ok, _message, assets, drivers = _environment(component_id, repo_root)
    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions={
            "compiler": compiler_version,
            "generated_test": test_version,
            "verifier": verifier_version,
            "license_scanner": license_version,
            "secret_scanner": secret_version,
            "generator": generator_version,
        },
        assets=assets,
        drivers=drivers,
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,
                     spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    manifest_path = repo_root / "gen" / slug / ".provenance.json"
    if not manifest_path.exists():
        return _result(False, "no manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    recorded = manifest.get("code_files")
    code_changes = []
    if isinstance(recorded, dict):
        writer = _load("gen/provenance-writer", "provenance_writer", repo_root)
        current = dict(writer.code_files(component_id, repo_root))
        code_changes = sorted(
            p for p in set(recorded) | set(current)
            if recorded.get(p, _MISSING) != current.get(p, _MISSING)
        )

    cache = {}

    def environment():
        if "env" not in cache:
            cache["env"] = _environment(component_id, repo_root)
        return cache["env"]

    m_gates = manifest.get("gate_versions") or {}
    gate_diff = [
        k for k in set(m_gates) | set(gate_versions)
        if m_gates.get(k, _MISSING) != gate_versions.get(k, _MISSING)
    ]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        reason = "spec_bundle_hash differs"
        if "generator" not in gate_diff:
            m_parts = manifest.get("spec_bundle_parts")
            if (
                spec_bundle_parts is not None
                and isinstance(m_parts, dict)
                and m_parts.get("spec") == spec_bundle_parts.get("spec")
                and m_parts.get("dependency_code") != spec_bundle_parts.get("dependency_code")
            ):
                ok, _message, assets, drivers = environment()
                if ok and _environment_reason(manifest, assets, drivers) is None:
                    reason = "dependency code differs"
            if reason == "spec_bundle_hash differs" and _spec_unchanged(slug, repo_root):
                ok, _message, assets, drivers = environment()
                if ok and _environment_reason(manifest, assets, drivers) in (
                    None, "environment differs"
                ):
                    reason = "hash formula differs"
        return _result(False, reason, code_changes=code_changes)

    if gate_diff:
        reason = "gate_versions differ" if "generator" in gate_diff else "gates differ"
        return _result(False, reason, code_changes=code_changes)

    ok, failure_message, assets, drivers = environment()
    if not ok:
        return _result(False, "environment unavailable",
                       environment_error=failure_message, code_changes=code_changes)
    reason = _environment_reason(manifest, assets, drivers)
    if reason is not None:
        changes = []
        if reason == "environment differs":
            changes = _environment_changes(manifest, assets, drivers)
        return _result(False, reason, environment_changes=changes,
                       code_changes=code_changes)

    if not isinstance(recorded, dict):
        return _result(False, "hash formula differs", code_changes=code_changes)
    if any(p.startswith("gen/") for p in code_changes):
        return _result(False, "code differs", code_changes=code_changes)
    if code_changes:
        return _result(False, "tests differ", code_changes=code_changes)
    records_path = repo_root / "verification" / slug / ".provenance.json"
    if not records_path.exists() or records_path.read_bytes() != manifest_path.read_bytes():
        return _result(False, "records differ", code_changes=code_changes)

    report = manifest.get("verification_report")
    criteria = (report.get("criteria") if isinstance(report, dict) else None) or []
    has_judge = any(c.get("kind") == "llm-judge" for c in criteria)
    trust = os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"
    if has_judge and not trust:
        return _result(False, "llm-judge results not trusted", code_changes=code_changes)

    return _result(True, None, manifest=manifest, code_changes=code_changes)


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    frontmatter = _frontmatter(repo_root, _slug(component_id))
    if frontmatter is None or "sealed: true" not in frontmatter:
        return None
    owners_value = _line_value(frontmatter, "owners")
    if owners_value is None or not (owners_value.startswith("[") and owners_value.endswith("]")):
        raise ValueError("component.md frontmatter needs a valid owners: [..] line")
    owners = _list_items(owners_value)
    if not all(_OWNER_RE.fullmatch(o) for o in owners):
        raise ValueError(f"invalid owners: {owners_value}")
    source_path = _line_value(frontmatter, "source_path")
    if (
        source_path is None
        or not _SOURCE_PATH_RE.fullmatch(source_path)
        or source_path.split("/")[0] == "gen"
    ):
        raise ValueError(f"invalid source_path: {source_path}")

    base = repo_root / source_path
    files = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name != ".sealed-provenance.json":
                full = Path(dirpath) / name
                files.append((full.relative_to(base).as_posix(), full))
    digest = hashlib.sha256()
    for rel, full in sorted(files):
        digest.update(rel.encode("utf-8") + b"\0" + full.read_bytes() + b"\0")

    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash="sha256:" + digest.hexdigest(),
        verifier_version=verifier.GATE_VERSION,
    )


def _is_int(value):
    return type(value) is int


def _valid_sealed(data):
    if not isinstance(data, dict) or set(data) != _SEALED_KEYS:
        return False
    ch = data["characterization"]
    if not isinstance(ch, dict) or set(ch) != _CHARACTERIZATION_KEYS:
        return False
    owners = data["owners"]
    strings = ("component_id", "source_path", "source_hash", "verifier_version", "written_at")
    if not all(isinstance(data[k], str) for k in strings):
        return False
    passed = ch["criteria_passed"]
    total = ch["criteria_total"]
    return (
        data["kind"] == "sealed-provenance"
        and _is_int(data["version"]) and data["version"] == 1
        and bool(_COMPONENT_ID_RE.fullmatch(data["component_id"]))
        and isinstance(owners, list) and len(owners) > 0
        and all(isinstance(o, str) and _OWNER_RE.fullmatch(o) for o in owners)
        and bool(_SOURCE_PATH_RE.fullmatch(data["source_path"]))
        and data["source_path"].split("/")[0] != "gen"
        and bool(_SOURCE_HASH_RE.fullmatch(data["source_hash"]))
        and bool(_VERIFIER_RE.fullmatch(data["verifier_version"]))
        and ch["overall"] in ("pass", "fail")
        and _is_int(passed) and _is_int(total)
        and 0 <= passed <= total
        and (ch["overall"] != "pass" or (total >= 1 and passed == total))
        and bool(_WRITTEN_AT_RE.fullmatch(data["written_at"]))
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
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_result("manifest_invalid")
    if not _valid_sealed(data):
        return _sealed_result("manifest_invalid")
    if (
        data["component_id"] != "comp-" + _slug(component_id)
        or data["source_path"] != key.source_path
    ):
        return _sealed_result("component_mismatch")
    if data["source_hash"] != key.source_hash:
        return _sealed_result("source_changed")
    if data["owners"] != key.owners:
        return _sealed_result("owners_changed")
    if data["verifier_version"] != key.verifier_version:
        return _sealed_result("verifier_changed")
    if data["characterization"]["overall"] != "pass":
        return _sealed_result("characterization_failed")
    return _sealed_result(None, data)


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv or argv[0] != "check":
        return _usage_error("expected the subcommand 'check'")
    values = {}
    positional = []
    i = 1
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in _FLAGS:
            if not eq:
                if i + 1 >= len(argv):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = argv[i]
            values[name] = value
        elif token.startswith("-") or positional:
            return _usage_error(f"unknown argument: {token}")
        else:
            positional.append(token)
        i += 1

    if not positional:
        return _usage_error("missing <component-id>")
    if "--spec-bundle-hash" not in values:
        return _usage_error("missing --spec-bundle-hash")
    if "--gate-versions" not in values:
        return _usage_error("missing --gate-versions")
    component_id = positional[0]
    if not _SLUG_RE.fullmatch(component_id):
        return _usage_error(f"invalid component id: {component_id}")
    spec_bundle_hash = values["--spec-bundle-hash"]
    if not _HASH_RE.fullmatch(spec_bundle_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    try:
        gate_versions = json.loads(values["--gate-versions"])
    except ValueError:
        gate_versions = None
    if not (
        isinstance(gate_versions, dict)
        and all(isinstance(v, str) for v in gate_versions.values())
    ):
        return _usage_error("--gate-versions must be a JSON object of strings")
    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    repo_root = Path(values.get("--repo-root", "."))

    result = check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root)
    if fmt == "json":
        print(json.dumps(dict(result)))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
