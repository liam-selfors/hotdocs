"""Decide whether a component's committed provenance manifest still proves it verified."""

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

_MISSING = object()
_ENVIRONMENT_KEYS = frozenset({"versions", "lockfile_sha256", "adapter_sha256"})

_CLI_COMPONENT_ID = re.compile(r"(comp-)?[a-z0-9]+(-[a-z0-9]+)*")
_CLI_HASH = re.compile(r"sha256:[0-9a-f]+")

_SEALED_KEYS = frozenset({
    "kind", "version", "component_id", "owners", "source_path", "source_hash",
    "verifier_version", "characterization", "written_at",
})
_CHARACTERIZATION_KEYS = frozenset({"overall", "criteria_passed", "criteria_total"})
_COMPONENT_ID = re.compile(r"^comp-[a-z0-9]+(-[a-z0-9]+)*$")
_OWNER = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_SOURCE_PATH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?$")
_SOURCE_HASH = re.compile(r"^sha256:[0-9a-f]{64}$")
_VERIFIER_VERSION = re.compile(r"^verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+$")
_WRITTEN_AT = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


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
    """The check's result: a dict whose keys also read as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


# ---------------------------------------------------------------- helpers


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(rel_dir, module_name, repo_root):
    directory = Path(repo_root) / rel_dir
    if not directory.exists():
        directory = _tool_root() / rel_dir
    path = directory / f"{module_name}.py"
    search = None
    if not path.is_file():
        path = directory / module_name / "__init__.py"
        search = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module_name, path, submodule_search_locations=search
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


def _frontmatter(slug, repo_root):
    path = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    fields = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


def _parse_list(text):
    if text is None or not (text.startswith("[") and text.endswith("]")):
        return None
    return [item.strip() for item in text[1:-1].split(",") if item.strip()]


def _is_sealed(slug, repo_root):
    return _frontmatter(slug, repo_root).get("sealed") == "true"


def _current_environment(component_id, slug, repo_root):
    """Return (ok, failure_message, assets, drivers) for the component (R-PROVCHECK-009)."""
    if _is_sealed(slug, repo_root):
        return True, None, [], []
    module = _load("gen/run-environment", "run_environment", repo_root)
    env = module.prepare(component_id, repo_root)
    close = _get(env, "close")
    if close:
        close()
    return (
        _get(env, "ok"),
        _get(env, "failure_message"),
        list(_get(env, "assets") or []),
        list(_get(env, "drivers") or []),
    )


# ------------------------------------------------------- current key


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load("gen/spec-bundle-assembler", "spec_bundle_assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts"))

    compiler = _load("pipeline/criterion-compiler", "criterion_compiler", repo_root)
    compiler_version = _get(compiler, "GATE_VERSION")
    author = _load("gen/test-author", "test_author", repo_root)
    author_version = _get(author, "GATE_VERSION")
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    verifier_version = _get(verifier, "GATE_VERSION")
    license_scanner = _load("gen/license-scanner", "license_scanner", repo_root)
    license_version = license_scanner.gate_version(repo_root)
    secret_scanner = _load("gen/secret-scanner", "secret_scanner", repo_root)
    secret_version = secret_scanner.gate_version(repo_root)
    generator = _load("gen/generator", "generator", repo_root)
    generator_version = f"{_get(generator, 'GATE_VERSION')}+{_get(generator, 'PROMPT_VERSION')}"

    _, _, assets, drivers = _current_environment(component_id, _slug(component_id), repo_root)
    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions={
            "compiler": compiler_version,
            "generated_test": author_version,
            "verifier": verifier_version,
            "license_scanner": license_version,
            "secret_scanner": secret_version,
            "generator": generator_version,
        },
        assets=assets,
        drivers=drivers,
    )


# ------------------------------------------------------- check


def _miss(reason, code_changes, environment_changes=(), environment_error=None):
    return ProvenanceCheckResult(
        hit=False,
        reason=reason,
        verification_report=None,
        license_scan=None,
        secret_scan=None,
        environment_changes=list(environment_changes),
        environment_error=environment_error,
        code_changes=code_changes,
    )


def _environment_only(recorded, current):
    return len(recorded) == len(current) and all(
        isinstance(m, dict)
        and set(m) == set(c)
        and all(m[k] == c[k] for k in c if k not in _ENVIRONMENT_KEYS)
        for m, c in zip(recorded, current)
    )


def _show(value):
    return value if isinstance(value, str) else json.dumps(value)


def _entry_changes(label, recorded, current):
    lines = []
    if recorded.get("adapter_sha256") != current.get("adapter_sha256"):
        lines.append(f"{label}: adapter changed")
    if recorded.get("lockfile_sha256") != current.get("lockfile_sha256"):
        lines.append(f"{label}: lockfile changed")
    old_versions = recorded.get("versions")
    new_versions = current.get("versions")
    old_versions = old_versions if isinstance(old_versions, dict) else {}
    new_versions = new_versions if isinstance(new_versions, dict) else {}
    for key in sorted(set(old_versions) | set(new_versions)):
        old = old_versions.get(key, _MISSING)
        new = new_versions.get(key, _MISSING)
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                o = old.get(name, _MISSING)
                n = new.get(name, _MISSING)
                if o == n:
                    continue
                if o is _MISSING:
                    lines.append(f"{label}: {name} added ({_show(n)})")
                elif n is _MISSING:
                    lines.append(f"{label}: {name} removed ({_show(o)})")
                else:
                    lines.append(f"{label}: {name} {_show(o)} -> {_show(n)}")
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {key} {old} -> {new}")
        else:
            lines.append(f"{label}: {key} changed")
    return lines


def _environment_changes(recorded_assets, assets, recorded_drivers, drivers):
    lines = []
    for m, c in zip(recorded_assets, assets):
        label = c["kind"] if c["path"] == "." else c["path"]
        lines += _entry_changes(label, m, c)
    for m, c in zip(recorded_drivers, drivers):
        lines += _entry_changes(c["name"], m, c)
    return lines


def _environment_check(component_id, slug, repo_root, manifest):
    """Return (reason, environment_error, environment_changes); reason None on a match."""
    ok, failure_message, assets, drivers = _current_environment(component_id, slug, repo_root)
    if not ok:
        return "environment unavailable", failure_message, []
    recorded_assets = manifest.get("assets") or []
    recorded_drivers = manifest.get("drivers") or []
    if recorded_assets != assets:
        reason = "assets differ"
    elif recorded_drivers != drivers:
        reason = "drivers differ"
    else:
        return None, None, []
    if _environment_only(recorded_assets, assets) and _environment_only(recorded_drivers, drivers):
        return (
            "environment differs",
            None,
            _environment_changes(recorded_assets, assets, recorded_drivers, drivers),
        )
    return reason, None, []


def _git(repo_root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(
        ["git", *args], cwd=repo_root, capture_output=True, text=True, env=env
    )


def _spec_inputs_unchanged(slug, repo_root):
    rel = f"gen/{slug}/.provenance.json"
    if _git(repo_root, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
        return False
    if _git(repo_root, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        return False
    commit = _git(repo_root, "log", "-1", "--format=%H", "--", rel).stdout.strip()
    dependencies = _parse_list(_frontmatter(slug, repo_root).get("depends_on")) or []
    paths = [
        f"specs/components/{slug}/",
        "specs/architecture/",
        "specs/asset-kinds/",
        "specs/glossary.md",
        *(f"specs/components/{_slug(dep)}/interface/" for dep in dependencies),
    ]
    return _git(repo_root, "diff", "--quiet", commit, "--", *paths).returncode == 0


def _spec_miss_reason(component_id, slug, repo_root, manifest, spec_bundle_parts, producer_same):
    if not producer_same:
        return "spec_bundle_hash differs"
    recorded_parts = manifest.get("spec_bundle_parts")
    parts_test = (
        spec_bundle_parts is not None
        and isinstance(recorded_parts, dict)
        and recorded_parts.get("spec") == spec_bundle_parts.get("spec")
        and recorded_parts.get("dependency_code") != spec_bundle_parts.get("dependency_code")
    )
    unchanged = None if parts_test else _spec_inputs_unchanged(slug, repo_root)
    if not (parts_test or unchanged):
        return "spec_bundle_hash differs"
    environment_reason = _environment_check(component_id, slug, repo_root, manifest)[0]
    if parts_test and environment_reason is None:
        return "dependency code differs"
    if environment_reason in (None, "environment differs") and (
        unchanged or _spec_inputs_unchanged(slug, repo_root)
    ):
        return "hash formula differs"
    return "spec_bundle_hash differs"


def _record_reason(slug, repo_root, recorded_code, code_changes, manifest_bytes):
    if not isinstance(recorded_code, dict):
        return "hash formula differs"
    if any(path.startswith("gen/") for path in code_changes):
        return "code differs"
    if code_changes:
        return "tests differ"
    copy = repo_root / "verification" / slug / ".provenance.json"
    if not copy.exists() or copy.read_bytes() != manifest_bytes:
        return "records differ"
    return None


def _has_judge_criterion(manifest):
    report = manifest.get("verification_report") or {}
    return any(_get(c, "kind") == "llm-judge" for c in report.get("criteria") or [])


def _trust_judge():
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    manifest_path = repo_root / "gen" / slug / ".provenance.json"
    if not manifest_path.exists():
        return _miss("no manifest", [])
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)

    recorded_code = manifest.get("code_files")
    code_changes = []
    if isinstance(recorded_code, dict):
        writer = _load("gen/provenance-writer", "provenance_writer", repo_root)
        current_code = writer.code_files(component_id, repo_root)
        code_changes = sorted(
            path
            for path in set(recorded_code) | set(current_code)
            if recorded_code.get(path, _MISSING) != current_code.get(path, _MISSING)
        )

    recorded_gates = manifest.get("gate_versions") or {}
    differing = {
        key
        for key in set(recorded_gates) | set(gate_versions)
        if recorded_gates.get(key, _MISSING) != gate_versions.get(key, _MISSING)
    }
    producer_same = "generator" not in differing

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        reason = _spec_miss_reason(
            component_id, slug, repo_root, manifest, spec_bundle_parts, producer_same
        )
        return _miss(reason, code_changes)
    if differing:
        return _miss("gates differ" if producer_same else "gate_versions differ", code_changes)

    reason, environment_error, environment_changes = _environment_check(
        component_id, slug, repo_root, manifest
    )
    if reason is not None:
        return _miss(reason, code_changes, environment_changes, environment_error)

    reason = _record_reason(slug, repo_root, recorded_code, code_changes, manifest_bytes)
    if reason is not None:
        return _miss(reason, code_changes)

    if _has_judge_criterion(manifest) and not _trust_judge():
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
    )


# ------------------------------------------------------- sealed


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _is_int(value):
    return type(value) is int


def _valid_owners(owners):
    return (
        isinstance(owners, list)
        and bool(owners)
        and all(_matches(_OWNER, owner) for owner in owners)
    )


def _valid_source_path(source_path):
    return _matches(_SOURCE_PATH, source_path) and source_path.split("/")[0] != "gen"


def _valid_sealed_manifest(doc):
    if not isinstance(doc, dict) or set(doc) != _SEALED_KEYS:
        return False
    characterization = doc["characterization"]
    if not isinstance(characterization, dict) or set(characterization) != _CHARACTERIZATION_KEYS:
        return False
    overall = characterization["overall"]
    passed = characterization["criteria_passed"]
    total = characterization["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        return False
    return (
        overall in ("pass", "fail")
        and (overall != "pass" or (total >= 1 and passed == total))
        and doc["kind"] == "sealed-provenance"
        and _is_int(doc["version"])
        and doc["version"] == 1
        and _matches(_COMPONENT_ID, doc["component_id"])
        and _valid_owners(doc["owners"])
        and _valid_source_path(doc["source_path"])
        and _matches(_SOURCE_HASH, doc["source_hash"])
        and _matches(_VERIFIER_VERSION, doc["verifier_version"])
        and _matches(_WRITTEN_AT, doc["written_at"])
    )


def _source_hash(root):
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name != ".sealed-provenance.json":
                path = Path(dirpath) / name
                entries.append((path.relative_to(root).as_posix(), path))
    digest = hashlib.sha256()
    for rel, path in sorted(entries):
        digest.update(rel.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    fields = _frontmatter(_slug(component_id), repo_root)
    if fields.get("sealed") != "true":
        return None
    owners = _parse_list(fields.get("owners"))
    if not _valid_owners(owners):
        raise ValueError(f"{component_id}: component.md owners missing or invalid")
    source_path = fields.get("source_path")
    if not _valid_source_path(source_path):
        raise ValueError(f"{component_id}: component.md source_path missing or invalid")
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=_source_hash(repo_root / source_path),
        verifier_version=_get(verifier, "GATE_VERSION"),
    )


def _sealed_result(reason, sealed=True):
    return {
        "hit": reason is None,
        "sealed": sealed,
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
        return _sealed_result("not_sealed", sealed=False)
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_result("manifest_missing")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        doc = None
    if not _valid_sealed_manifest(doc):
        return _sealed_result("manifest_invalid")
    checks = [
        ("component_mismatch",
         doc["component_id"] != "comp-" + _slug(component_id)
         or doc["source_path"] != key.source_path),
        ("source_changed", doc["source_hash"] != key.source_hash),
        ("owners_changed", doc["owners"] != key.owners),
        ("verifier_changed", doc["verifier_version"] != key.verifier_version),
        ("characterization_failed", doc["characterization"]["overall"] != "pass"),
    ]
    reason = next((name for name, differs in checks if differs), None)
    result = _sealed_result(reason)
    if reason is None:
        result["verification_report"] = {"overall": doc["characterization"]["overall"]}
        result["owners"] = doc["owners"]
        result["source_hash"] = doc["source_hash"]
        result["written_at"] = doc["written_at"]
    return result


# ------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] != ["check"]:
        return _usage_error("expected the subcommand 'check'")
    values = {
        "--spec-bundle-hash": None,
        "--gate-versions": None,
        "--repo-root": ".",
        "--format": "text",
    }
    positional = []
    i = 1
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in values:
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
    if not _CLI_COMPONENT_ID.fullmatch(component_id):
        return _usage_error(f"invalid component id: {component_id}")
    spec_bundle_hash = values["--spec-bundle-hash"]
    if spec_bundle_hash is None:
        return _usage_error("missing --spec-bundle-hash")
    if not _CLI_HASH.fullmatch(spec_bundle_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    gate_text = values["--gate-versions"]
    if gate_text is None:
        return _usage_error("missing --gate-versions")
    try:
        gate_versions = json.loads(gate_text)
    except ValueError:
        gate_versions = None
    if not (
        isinstance(gate_versions, dict)
        and all(isinstance(v, str) for v in gate_versions.values())
    ):
        return _usage_error("--gate-versions must be a JSON object of strings")
    output_format = values["--format"]
    if output_format not in ("json", "text"):
        return _usage_error(f"invalid --format: {output_format}")

    result = check_provenance(
        component_id, spec_bundle_hash, gate_versions, Path(values["--repo-root"])
    )
    if output_format == "json":
        print(json.dumps(result))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
