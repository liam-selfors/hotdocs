"""Secret scanner (comp-secret-scanner).

Unconditional whole-repository scan for committed secrets using the
``detect-secrets`` library, with a sealed allowlist, cache-aware full
scans, a pre-commit form, and an allowlist ``propose`` helper.
"""
from __future__ import annotations

import dataclasses
import datetime
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

_VERSION = "4.0.0"
_SKIP_DIRS = frozenset(
    {".git", "__pycache__", ".pytest_cache", ".venv", ".hotdocs", "node_modules"}
)
_EXCLUDED_PLUGINS = frozenset({"KeywordDetector", "IPPublicDetector"})
_HEX_TYPE = "Hex High Entropy String"
_LOW_TYPES = frozenset({"Base64 High Entropy String", _HEX_TYPE})
_ALLOWLIST_NAME = ".secret-allowlist.json"
_ENTRY_KEYS = ("file", "type", "hashed_secret", "reason")
_FIXTURE_DIRS = ("verification/", "specs/")
_FILE_RE = re.compile(r"(?!/)(?!(.*/)?\.\.(/|$))[A-Za-z0-9_./-]+")
_HASH_RE = re.compile(r"sha1:[0-9a-f]{40}")
_HEX_RUN_RE = re.compile(r"[0-9a-fA-F]+")
_DECISION_RE = re.compile(r"D(\d+)\.md")
_WEBHOOK_ENV = "VAR_COMPLIANCE_WEBHOOK_URL"
_NO_ALLOWLIST = ("absent", [], "")

_USAGE = {
    "scan": "usage: hotdocs secret-scan [--repo-root=<dir>] [--format=json|text]",
    "precommit": (
        "usage: hotdocs secret-scan precommit [--files=<path>]... "
        "[--repo-root=<dir>] [--format=json|text]"
    ),
    "propose": "usage: hotdocs secret-scan propose [--repo-root=<dir>]",
}
_FLAGS = {
    "scan": frozenset({"--repo-root", "--format"}),
    "precommit": frozenset({"--repo-root", "--format", "--files"}),
    "propose": frozenset({"--repo-root"}),
}


class AllowlistInvalidError(Exception):
    """The allowlist is invalid (R-SECRET-012); raised by ``propose``."""


@dataclass
class SecretScanResult:
    scope: str
    gate_version: str
    flagged: bool
    matches: list
    allowed: list
    digests: list
    unused_allowlist_entries: list
    notified: bool = False
    notification_delivery_error: dict | None = None
    cache_hit: bool = False

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


@dataclass
class _File:
    rel: str
    path: Path
    data: bytes
    text: str


@dataclass
class _Finding:
    file: str
    line: int
    rule_id: str
    secret_hash: str
    text: str


def _field(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


# --------------------------------------------------------------------------
# File set
# --------------------------------------------------------------------------

def _git(repo_root: Path, args: list) -> bytes | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), *args], capture_output=True, check=False
        )
    except OSError:
        return None
    return proc.stdout if proc.returncode == 0 else None


def _skipped(base: Path, parts: tuple) -> bool:
    if any(part in _SKIP_DIRS for part in parts[:-1]):
        return True
    return any(
        (base.joinpath(*parts[:i]) / "pyvenv.cfg").is_file()
        for i in range(1, len(parts))
    )


def _scannable(base: Path, rel: str, path: Path) -> _File | None:
    if not path.is_file() or _skipped(base, PurePosixPath(rel).parts):
        return None
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return _File(rel, path, data, text)


def _collect(candidates) -> list:
    files = {}
    for base, rel, path in candidates:
        scanned = _scannable(base, rel, path)
        if scanned is not None:
            files[rel] = scanned
    return [files[rel] for rel in sorted(files)]


def _repo_files(repo_root: Path) -> list:
    out = _git(
        repo_root, ["ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    if out is None:
        rels = [
            os.path.relpath(os.path.join(dirpath, name), repo_root).replace(os.sep, "/")
            for dirpath, _dirs, names in os.walk(repo_root)
            for name in names
        ]
    else:
        rels = [rel for rel in os.fsdecode(out).split("\0") if rel]
    return _collect((repo_root, rel, repo_root / rel) for rel in sorted(set(rels)))


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------

def _detect(files: list) -> list:
    import detect_secrets
    import detect_secrets.core.plugins.util
    import detect_secrets.settings

    mapping = detect_secrets.core.plugins.util.get_mapping_from_secret_type_to_class()
    names = sorted({cls.__name__ for cls in mapping.values()} - _EXCLUDED_PLUGINS)
    config = {"plugins_used": [{"name": name} for name in names], "filters_used": []}
    by_name = {str(f.path): f for f in files}
    findings = []
    with detect_secrets.settings.transient_settings(config):
        collection = detect_secrets.SecretsCollection()
        for f in files:
            collection.scan_file(str(f.path))
        for filename, secret in collection:
            source = by_name[filename]
            findings.append(
                _Finding(
                    source.rel,
                    secret.line_number,
                    secret.type,
                    secret.secret_hash,
                    source.text,
                )
            )
    return findings


def _is_digest(finding: _Finding) -> bool:
    if finding.rule_id != _HEX_TYPE or not finding.file.startswith("verification/"):
        return False
    lines = finding.text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    line = "".join(lines[finding.line - 1 : finding.line])
    return any(
        len(run) in (40, 64)
        and hashlib.sha1(run.encode("utf-8")).hexdigest() == finding.secret_hash
        for run in _HEX_RUN_RE.findall(line)
    )


# --------------------------------------------------------------------------
# Allowlist
# --------------------------------------------------------------------------

def _frontmatter(text: str) -> dict:
    lines = text.splitlines()
    if [line.strip() for line in lines[:1]] != ["---"]:
        return {}
    fm = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            fm[key.strip()] = value.strip().strip("'\"")
    return fm


def _sealed_hash(repo_root: Path) -> str | None:
    candidates = []
    for path in (repo_root / "specs" / "decisions").glob("D*.md"):
        match = _DECISION_RE.fullmatch(path.name)
        if not match:
            continue
        fm = _frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        if fm.get("status") == "ratified" and "allowlist_sha256" in fm:
            candidates.append((int(match.group(1)), fm["allowlist_sha256"]))
    return max(candidates)[1] if candidates else None


def _entry_problem(entry) -> str:
    if not isinstance(entry, dict) or set(entry) != set(_ENTRY_KEYS):
        return "keys must be exactly file, type, hashed_secret, reason"
    if not all(isinstance(entry[key], str) for key in _ENTRY_KEYS):
        return "every value must be a string"
    if not _FILE_RE.fullmatch(entry["file"]):
        return f"invalid file {entry['file']!r}"
    if not _HASH_RE.fullmatch(entry["hashed_secret"]):
        return "hashed_secret must be sha1: plus 40 lowercase hex digits"
    valid_reason = {
        "planted-fixture": entry["file"].startswith(_FIXTURE_DIRS),
        "public-constant": entry["type"] == _HEX_TYPE,
    }
    if not valid_reason.get(entry["reason"], False):
        return f"reason {entry['reason']!r} not valid for this entry"
    return ""


def _allowlist_problem(raw: bytes, repo_root: Path) -> str:
    try:
        doc = json.loads(raw.decode("utf-8"))
    except ValueError:
        return "not valid JSON"
    if not isinstance(doc, dict) or set(doc) != {"version", "entries"}:
        return "top-level keys must be exactly version and entries"
    if doc["version"] != 1 or type(doc["version"]) is not int:
        return "version must be the integer 1"
    if not isinstance(doc["entries"], list):
        return "entries must be a list"
    for index, entry in enumerate(doc["entries"]):
        problem = _entry_problem(entry)
        if problem:
            return f"entry {index}: {problem}"
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    if doc["entries"] and _sealed_hash(repo_root) != digest:
        return "unsealed: no ratified decision records this allowlist's hash"
    return ""


def _load_allowlist(repo_root: Path) -> tuple:
    """Return ``(state, entries, cause)``; state is absent, valid, or invalid."""
    path = repo_root / _ALLOWLIST_NAME
    if not path.is_file():
        return _NO_ALLOWLIST
    raw = path.read_bytes()
    cause = _allowlist_problem(raw, repo_root)
    if cause:
        return ("invalid", [], cause)
    return ("valid", json.loads(raw.decode("utf-8"))["entries"], "")


def _sort_key(item: dict):
    return (item["file"], item["line"], item["rule_id"])


def _classify(findings: list, allow: tuple) -> tuple:
    state, entries, _cause = allow
    matches, allowed, digests = [], [], []
    used = set()
    for f in findings:
        hashed = "sha1:" + f.secret_hash
        hits = [
            i
            for i, e in enumerate(entries)
            if e["file"] == f.file and e["type"] == f.rule_id and e["hashed_secret"] == hashed
        ]
        used.update(hits)
        if hits:
            allowed.append({"rule_id": f.rule_id, "file": f.file, "line": f.line})
        elif _is_digest(f):
            digests.append({"rule_id": f.rule_id, "file": f.file, "line": f.line})
        else:
            matches.append(
                {
                    "rule_id": f.rule_id,
                    "risk_tier": "low" if f.rule_id in _LOW_TYPES else "high",
                    "file": f.file,
                    "line": f.line,
                }
            )
    if state == "invalid":
        matches.append(
            {
                "rule_id": "allowlist-invalid",
                "risk_tier": "high",
                "file": _ALLOWLIST_NAME,
                "line": 1,
            }
        )
    unused = [
        {"file": e["file"], "type": e["type"]}
        for i, e in enumerate(entries)
        if i not in used
    ]
    return (
        sorted(matches, key=_sort_key),
        sorted(allowed, key=_sort_key),
        sorted(digests, key=_sort_key),
        unused,
    )


# --------------------------------------------------------------------------
# Notification
# --------------------------------------------------------------------------

def _category(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403):
        return "auth"
    if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
        return "timeout"
    return "network"


def _post(url: str, result: SecretScanResult) -> dict | None:
    body = json.dumps(
        {
            "source": "secret_scanner",
            "scope": result.scope,
            "gate_version": result.gate_version,
            "flagged": result.flagged,
            "matches": result.matches,
        }
    ).encode("utf-8")
    try:
        request = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"}, method="POST"
        )
        urllib.request.urlopen(request, timeout=10)
    except Exception as exc:  # noqa: BLE001 - R-SECRET-004: never raised
        return {"category": _category(exc), "message": str(exc)}
    return None


def _build(scope: str, version: str, findings: list, allow: tuple) -> SecretScanResult:
    matches, allowed, digests, unused = _classify(findings, allow)
    result = SecretScanResult(
        scope=scope,
        gate_version=version,
        flagged=bool(matches),
        matches=matches,
        allowed=allowed,
        digests=digests,
        unused_allowlist_entries=unused,
    )
    url = os.environ.get(_WEBHOOK_ENV, "")
    result.notified = bool(result.flagged and url)
    if result.notified:
        result.notification_delivery_error = _post(url, result)
    return result


# --------------------------------------------------------------------------
# cache-manager
# --------------------------------------------------------------------------

def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_cache_manager(repo_root: Path):
    base = repo_root / "gen" / "cache-manager"
    if not base.is_dir():
        base = _tool_root() / "gen" / "cache-manager"
    flat = base / "cache_manager.py"
    if flat.is_file():
        spec = importlib.util.spec_from_file_location("cache_manager", flat)
    else:
        package = base / "cache_manager"
        spec = importlib.util.spec_from_file_location(
            "cache_manager",
            package / "__init__.py",
            submodule_search_locations=[str(package)],
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules["cache_manager"] = module
    spec.loader.exec_module(module)
    return module


def _files_hash(files: list) -> str:
    h = hashlib.sha256()
    for f in files:
        rel = f.rel.encode("utf-8", "surrogateescape")
        h.update(len(rel).to_bytes(8, "big"))
        h.update(rel)
        h.update(len(f.data).to_bytes(8, "big"))
        h.update(f.data)
    return "sha256:" + h.hexdigest()


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def gate_version(repo_root: Path) -> str:
    return f"secret_scanner@{_VERSION}+detect-secrets.{importlib.metadata.version('detect-secrets')}"


def scan(repo_root: Path) -> SecretScanResult:
    repo_root = Path(repo_root)
    version = gate_version(repo_root)
    files = _repo_files(repo_root)
    key_fields = {
        "spec_bundle_hash": _files_hash([f for f in files if f.rel.startswith("specs/")]),
        "gate_inputs_hash": _files_hash([f for f in files if not f.rel.startswith("specs/")]),
        "gate_version": version,
        "model_pin": "none",
    }
    cm = key = payload = None
    try:
        cm = _load_cache_manager(repo_root)
        key = cm.CacheKey(**key_fields)
        payload = _field(cm.get(key, repo_root=repo_root), "payload")
    except Exception:  # noqa: BLE001 - a cache failure never fails a scan
        pass
    if payload is not None:
        cached = {f.name: _field(payload, f.name) for f in dataclasses.fields(SecretScanResult)}
        cached["cache_hit"] = True
        return SecretScanResult(**cached)
    result = _build("full", version, _detect(files), _load_allowlist(repo_root))
    try:
        stored_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        cm.put(
            key,
            cm.CachedResult(gate_type="secret_scanner", payload=result.to_dict(), stored_at=stored_at),
            repo_root=repo_root,
        )
    except Exception:  # noqa: BLE001 - a cache failure never fails a scan
        pass
    return result


def scan_files(paths: list, repo_root: Path | None = None) -> SecretScanResult:
    if repo_root is None:
        candidates = [
            (Path(), Path(p).as_posix(), Path(p)) for p in paths
        ]
        allow = _NO_ALLOWLIST
    else:
        root = Path(repo_root)
        candidates = [
            (root, os.path.relpath(root / p, root).replace(os.sep, "/"), root / p)
            for p in paths
        ]
        allow = _load_allowlist(root)
    files = _collect(candidates)
    return _build("precommit", gate_version(repo_root), _detect(files), allow)


def propose(repo_root: Path) -> dict:
    repo_root = Path(repo_root)
    state, entries, cause = _load_allowlist(repo_root)
    if state == "invalid":
        raise AllowlistInvalidError(cause)
    covered = {(e["file"], e["type"], e["hashed_secret"]) for e in entries}
    new = {}
    ineligible = []
    for f in _detect(_repo_files(repo_root)):
        hashed = "sha1:" + f.secret_hash
        if (f.file, f.rule_id, hashed) in covered or _is_digest(f):
            continue
        entry = {
            "file": f.file,
            "type": f.rule_id,
            "hashed_secret": hashed,
            "reason": "planted-fixture" if f.file.startswith(_FIXTURE_DIRS) else "public-constant",
        }
        if _entry_problem(entry):
            ineligible.append({"file": f.file, "line": f.line, "rule_id": f.rule_id})
        else:
            new[(f.file, f.rule_id, hashed)] = entry
    all_entries = sorted(
        [dict(e) for e in entries] + list(new.values()),
        key=lambda e: (e["file"], e["type"], e["hashed_secret"]),
    )
    return {
        "allowlist": {"version": 1, "entries": all_entries},
        "ineligible": sorted(ineligible, key=_sort_key),
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

class _UsageError(Exception):
    pass


def _parse(args: list, allowed: frozenset) -> tuple:
    opts, files = {}, []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name not in allowed:
            raise _UsageError(f"unknown argument: {token}")
        if not eq:
            if i + 1 >= len(args):
                raise _UsageError(f"{name} requires a value")
            i += 1
            value = args[i]
        if name == "--format" and value not in ("json", "text"):
            raise _UsageError(f"invalid --format: {value}")
        if name == "--files":
            files.append(value)
        else:
            opts[name] = value
        i += 1
    return opts, files


def _default_precommit_files(repo_root: Path) -> list:
    unstaged = _git(repo_root, ["diff", "--name-only", "--diff-filter=ACMR", "HEAD"])
    staged = _git(repo_root, ["diff", "--cached", "--name-only", "--diff-filter=ACMR"])
    if unstaged is None or staged is None:
        return []
    return sorted(set(os.fsdecode(unstaged).splitlines()) | set(os.fsdecode(staged).splitlines()))


def _print_result(result: SecretScanResult, fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(result.to_dict(), indent=2))
        return
    print("FLAGGED" if result.flagged else "CLEAN")
    for m in result.matches:
        print(f"{m['file']}:{m['line']}: {m['rule_id']} ({m['risk_tier']})")


def main(argv: list | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["secret-scan"]:
        args = args[1:]
    command = args[0] if args[:1] in (["precommit"], ["propose"]) else "scan"
    if command != "scan":
        args = args[1:]
    try:
        opts, files = _parse(args, _FLAGS[command])
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(_USAGE[command], file=sys.stderr)
        return 2
    repo_root = Path(opts.get("--repo-root", "."))
    if command == "propose":
        try:
            proposal = propose(repo_root)
        except AllowlistInvalidError as exc:
            print(f"error: invalid allowlist: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(proposal, indent=2))
        return 1 if proposal["ineligible"] else 0
    if command == "precommit":
        paths = files or _default_precommit_files(repo_root)
        result = scan_files([Path(p) for p in paths], repo_root)
    else:
        result = scan(repo_root)
    _print_result(result, opts.get("--format", "text"))
    return 1 if result.flagged else 0


if __name__ == "__main__":
    sys.exit(main())
