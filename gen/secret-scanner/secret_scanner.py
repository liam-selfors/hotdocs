"""Secret scanner: whole-repository committed-secret detection via detect-secrets.

Implements R-SECRET-001 .. R-SECRET-014 and the CLI in interface/cli.md.
"""
from __future__ import annotations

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
from datetime import datetime, timezone
from pathlib import Path

SCANNER_VERSION = "3.1.0"
GATE_TYPE = "secret_scanner"
SKIP_DIRS = frozenset(
    {".git", "__pycache__", ".pytest_cache", ".venv", ".hotdocs", "node_modules"}
)
EXCLUDED_PLUGINS = frozenset({"KeywordDetector", "IPPublicDetector"})
LOW_RISK_TYPES = frozenset({"Base64 High Entropy String", "Hex High Entropy String"})
HEX_TYPE = "Hex High Entropy String"
ALLOWLIST_NAME = ".secret-allowlist.json"
ALLOWLIST_KEYS = {"version", "entries"}
ENTRY_KEYS = ("file", "type", "hashed_secret", "reason")
FILE_RE = re.compile(r"(?!/)(?!(.*/)?\.\.(/|$))[A-Za-z0-9_./-]+")
HASH_RE = re.compile(r"sha1:[0-9a-f]{40}")
DECISION_RE = re.compile(r"D(\d+)\.md")
WEBHOOK_ENV = "VAR_COMPLIANCE_WEBHOOK_URL"

USAGE = {
    "full": "usage: hotdocs secret-scan [--repo-root=<dir>] [--format=json|text]",
    "precommit": (
        "usage: hotdocs secret-scan precommit [--files=<path>]... "
        "[--repo-root=<dir>] [--format=json|text]"
    ),
    "propose": "usage: hotdocs secret-scan propose [--repo-root=<dir>]",
}
FLAGS = {
    "full": ("--repo-root", "--format"),
    "precommit": ("--files", "--repo-root", "--format"),
    "propose": ("--repo-root",),
}


class AllowlistInvalidError(Exception):
    """The allowlist at <repo_root>/.secret-allowlist.json is invalid."""


@dataclass
class SecretScanResult:
    scope: str
    gate_version: str
    flagged: bool
    matches: list
    allowed: list
    unused_allowlist_entries: list
    notified: bool
    notification_delivery_error: dict | None
    cache_hit: bool

    def to_dict(self) -> dict:
        return {
            "scope": self.scope,
            "gate_version": self.gate_version,
            "flagged": self.flagged,
            "matches": [dict(m) for m in self.matches],
            "allowed": [dict(a) for a in self.allowed],
            "unused_allowlist_entries": [dict(u) for u in self.unused_allowlist_entries],
            "notified": self.notified,
            "notification_delivery_error": (
                None
                if self.notification_delivery_error is None
                else dict(self.notification_delivery_error)
            ),
            "cache_hit": self.cache_hit,
        }


# --------------------------------------------------------------------------
# helpers


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _risk(rule_id: str) -> str:
    return "low" if rule_id in LOW_RISK_TYPES else "high"


def _read_text_bytes(path) -> bytes | None:
    """The file's bytes if it is a regular file decoding as UTF-8, else None."""
    if not os.path.isfile(path):
        return None
    data = Path(path).read_bytes()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return data


def _collect(root: Path) -> list:
    """Every scanned file under root: (rel, abs_path, bytes), sorted by rel."""
    items = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            data = _read_text_bytes(full)
            if data is None:
                continue
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            items.append((rel, os.path.abspath(full), data))
    items.sort(key=lambda item: item[0])
    return items


def _detect(items: list) -> list:
    """Run detect-secrets over items; returns (rel, line, rule_id, sha1_hex)."""
    import detect_secrets
    import detect_secrets.core.plugins.util
    import detect_secrets.settings

    mapping = detect_secrets.core.plugins.util.get_mapping_from_secret_type_to_class()
    names = sorted({cls.__name__ for cls in mapping.values()} - EXCLUDED_PLUGINS)
    config = {"plugins_used": [{"name": n} for n in names], "filters_used": []}
    by_path = {abs_path: rel for rel, abs_path, _ in items}
    findings = []
    with detect_secrets.settings.transient_settings(config):
        collection = detect_secrets.SecretsCollection()
        for abs_path in by_path:
            collection.scan_file(abs_path)
        for filename, secret in collection:
            findings.append(
                (by_path[filename], secret.line_number, secret.type, secret.secret_hash)
            )
    findings.sort(key=lambda f: (f[0], f[1], f[2], f[3]))
    return findings


# --------------------------------------------------------------------------
# allowlist (one shared loader, R-SECRET-012)


def _entry_error(entry) -> str | None:
    if not isinstance(entry, dict) or set(entry) != set(ENTRY_KEYS):
        return "an entry must have exactly the keys file, type, hashed_secret, reason"
    if not all(isinstance(entry[k], str) for k in ENTRY_KEYS):
        return "every entry field must be a string"
    if not FILE_RE.fullmatch(entry["file"]):
        return f"invalid file {entry['file']!r}"
    if not HASH_RE.fullmatch(entry["hashed_secret"]):
        return f"invalid hashed_secret for {entry['file']!r}"
    reason = entry["reason"]
    if reason == "planted-fixture":
        ok = entry["file"].startswith(("verification/", "specs/"))
    elif reason == "public-constant":
        ok = entry["type"] == HEX_TYPE
    else:
        ok = False
    if not ok:
        return f"reason {reason!r} not valid for {entry['file']!r} / {entry['type']!r}"
    return None


def _frontmatter(text: str) -> dict:
    lines = text.splitlines()
    fields = {}
    if not lines or lines[0].strip() != "---":
        return fields
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip().strip("\"'")
    return fields


def _seal_value(root: Path) -> str | None:
    best = None
    decisions = root / "specs" / "decisions"
    if not decisions.is_dir():
        return None
    for path in decisions.iterdir():
        m = DECISION_RE.fullmatch(path.name)
        if not m or not path.is_file():
            continue
        fm = _frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        if fm.get("status") == "ratified" and "allowlist_sha256" in fm:
            number = int(m.group(1))
            if best is None or number > best[0]:
                best = (number, fm["allowlist_sha256"])
    return None if best is None else best[1]


def _load_allowlist(root: Path):
    """Returns (entries, error): absent -> ([], None); invalid -> ([], cause)."""
    path = root / ALLOWLIST_NAME
    if not path.is_file():
        return [], None
    raw = path.read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except ValueError:
        return [], "allowlist is not valid JSON"
    if not isinstance(doc, dict) or set(doc) != ALLOWLIST_KEYS:
        return [], "allowlist must have exactly the keys version and entries"
    version = doc["version"]
    if type(version) is not int or version != 1:
        return [], "allowlist version must be the integer 1"
    entries = doc["entries"]
    if not isinstance(entries, list):
        return [], "allowlist entries must be a list"
    for entry in entries:
        error = _entry_error(entry)
        if error is not None:
            return [], error
    if entries:
        digest = "sha256:" + hashlib.sha256(raw).hexdigest()
        if _seal_value(root) != digest:
            return [], "allowlist is not sealed by a ratified decision"
    return entries, None


def _covering(entries: list, rel: str, rule_id: str, sha1: str) -> set:
    hashed = "sha1:" + sha1
    return {
        i
        for i, e in enumerate(entries)
        if e["file"] == rel and e["type"] == rule_id and e["hashed_secret"] == hashed
    }


def _build(scope: str, gv: str, findings: list, entries: list, error) -> SecretScanResult:
    matches, allowed, used = [], [], set()
    for rel, line, rule_id, sha1 in findings:
        hits = _covering(entries, rel, rule_id, sha1)
        if hits:
            used |= hits
            allowed.append({"rule_id": rule_id, "file": rel, "line": line})
        else:
            matches.append(
                {"rule_id": rule_id, "risk_tier": _risk(rule_id), "file": rel, "line": line}
            )
    if error is not None:
        matches.append(
            {
                "rule_id": "allowlist-invalid",
                "risk_tier": "high",
                "file": ALLOWLIST_NAME,
                "line": 1,
            }
        )
    order = lambda m: (m["file"], m["line"], m["rule_id"])  # noqa: E731
    matches.sort(key=order)
    allowed.sort(key=order)
    unused = [
        {"file": e["file"], "type": e["type"]}
        for i, e in enumerate(entries)
        if i not in used
    ]
    return SecretScanResult(
        scope=scope,
        gate_version=gv,
        flagged=bool(matches),
        matches=matches,
        allowed=allowed,
        unused_allowlist_entries=unused,
        notified=False,
        notification_delivery_error=None,
        cache_hit=False,
    )


# --------------------------------------------------------------------------
# notification (R-SECRET-004)


def _category(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403):
        return "auth"
    if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
        return "timeout"
    return "network"


def _notify(result: SecretScanResult) -> None:
    url = os.environ.get(WEBHOOK_ENV, "")
    # Any match (high or low) flags the scan, so "flagged or a high match"
    # reduces to "flagged".
    result.notified = bool(result.flagged and url)
    result.notification_delivery_error = None
    if not result.notified:
        return
    body = json.dumps(result.to_dict()).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        urllib.request.urlopen(request, timeout=10)
    except Exception as exc:  # never raised (R-SECRET-004)
        result.notification_delivery_error = {
            "category": _category(exc),
            "message": str(exc),
        }


# --------------------------------------------------------------------------
# cache-manager loading


def _tool_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load_dependency(repo_root: Path, slug: str, name: str):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        tool = _tool_root()
        if tool is None:
            return None
        base = tool / "gen" / slug
    for candidate, is_pkg in ((base / f"{name}.py", False), (base / name / "__init__.py", True)):
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location(
                name,
                candidate,
                submodule_search_locations=[str(candidate.parent)] if is_pkg else None,
            )
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            return module
    return None


def _hash_files(pairs: list) -> str:
    h = hashlib.sha256()
    for rel, data in sorted(pairs):
        rel_bytes = rel.encode("utf-8")
        h.update(len(rel_bytes).to_bytes(8, "big"))
        h.update(rel_bytes)
        h.update(len(data).to_bytes(8, "big"))
        h.update(data)
    return "sha256:" + h.hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _from_payload(payload) -> SecretScanResult:
    return SecretScanResult(
        scope=_get(payload, "scope"),
        gate_version=_get(payload, "gate_version"),
        flagged=_get(payload, "flagged"),
        matches=[dict(m) for m in _get(payload, "matches")],
        allowed=[dict(a) for a in _get(payload, "allowed")],
        unused_allowlist_entries=[dict(u) for u in _get(payload, "unused_allowlist_entries")],
        notified=False,
        notification_delivery_error=None,
        cache_hit=True,
    )


# --------------------------------------------------------------------------
# public library


def gate_version(repo_root: Path) -> str:
    return (
        f"secret_scanner@{SCANNER_VERSION}"
        f"+detect-secrets.{importlib.metadata.version('detect-secrets')}"
    )


def scan(repo_root: Path) -> SecretScanResult:
    root = Path(repo_root)
    gv = gate_version(root)
    items = _collect(root)

    spec_pairs = [(rel, data) for rel, _, data in items if rel.startswith("specs/")]
    other_pairs = [(rel, data) for rel, _, data in items if not rel.startswith("specs/")]
    allowlist_path = root / ALLOWLIST_NAME
    if allowlist_path.is_file() and all(rel != ALLOWLIST_NAME for rel, _ in other_pairs):
        other_pairs.append((ALLOWLIST_NAME, allowlist_path.read_bytes()))

    cm = None
    key = None
    result = None
    try:
        cm = _load_dependency(root, "cache-manager", "cache_manager")
    except Exception:
        cm = None
    if cm is not None:
        try:
            key = cm.CacheKey(
                spec_bundle_hash=_hash_files(spec_pairs),
                gate_inputs_hash=_hash_files(other_pairs),
                gate_version=gv,
                model_pin="none",
            )
            payload = _get(cm.get(key, repo_root=root), "payload")
            if payload is not None:
                result = _from_payload(payload)
        except Exception:
            result = None

    if result is None:
        entries, error = _load_allowlist(root)
        result = _build("full", gv, _detect(items), entries, error)
        if key is not None:
            try:
                cm.put(
                    key,
                    cm.CachedResult(
                        gate_type=GATE_TYPE,
                        payload=result.to_dict(),
                        stored_at=_now_iso(),
                    ),
                    repo_root=root,
                )
            except Exception:
                pass

    _notify(result)
    return result


def scan_files(paths: list[Path], repo_root: Path | None = None) -> SecretScanResult:
    gv = gate_version(repo_root)
    items = []
    for given in paths:
        path = Path(given)
        if repo_root is not None:
            full = path if path.is_absolute() else Path(repo_root) / path
            rel = os.path.relpath(os.path.abspath(full), os.path.abspath(repo_root))
            rel = rel.replace(os.sep, "/")
        else:
            full = path
            rel = os.fspath(given)
        if any(part in SKIP_DIRS for part in Path(rel).parts[:-1]):
            continue
        data = _read_text_bytes(full)
        if data is None:
            continue
        items.append((rel, os.path.abspath(full), data))

    findings = _detect(items)
    if repo_root is not None:
        entries, error = _load_allowlist(Path(repo_root))
    else:
        entries, error = [], None
    result = _build("precommit", gv, findings, entries, error)
    _notify(result)
    return result


def propose(repo_root: Path) -> dict:
    root = Path(repo_root)
    entries, error = _load_allowlist(root)
    if error is not None:
        raise AllowlistInvalidError(error)
    proposed = [dict(e) for e in entries]
    ineligible = []
    for rel, line, rule_id, sha1 in _detect(_collect(root)):
        if _covering(entries, rel, rule_id, sha1):
            continue
        for reason in ("planted-fixture", "public-constant"):
            entry = {
                "file": rel,
                "type": rule_id,
                "hashed_secret": "sha1:" + sha1,
                "reason": reason,
            }
            if _entry_error(entry) is None:
                proposed.append(entry)
                break
        else:
            ineligible.append({"file": rel, "line": line, "rule_id": rule_id})
    proposed.sort(key=lambda e: (e["file"], e["type"], e["hashed_secret"]))
    ineligible.sort(key=lambda m: (m["file"], m["line"], m["rule_id"]))
    return {"allowlist": {"version": 1, "entries": proposed}, "ineligible": ineligible}


# --------------------------------------------------------------------------
# CLI


class _UsageError(Exception):
    pass


def _parse(args: list, flags: tuple) -> dict:
    opts = {"--files": []}
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name not in flags:
            raise _UsageError(f"unknown argument: {token}")
        if not eq:
            i += 1
            if i == len(args):
                raise _UsageError(f"{name} requires a value")
            value = args[i]
        if name == "--files":
            opts["--files"].append(value)
        else:
            opts[name] = value
        i += 1
    if opts.get("--format", "text") not in ("json", "text"):
        raise _UsageError(f"invalid --format: {opts['--format']}")
    return opts


def _git_changed(root: Path) -> list:
    names = set()
    commands = (
        ["git", "diff", "--name-only", "--diff-filter=ACMR", "HEAD"],
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
    )
    for command in commands:
        try:
            proc = subprocess.run(command, cwd=root, capture_output=True, text=True)
        except OSError:
            return []
        if proc.returncode != 0:
            return []
        names.update(line for line in proc.stdout.splitlines() if line)
    return sorted(names)


def _emit(result: SecretScanResult, fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(result.to_dict(), indent=2))
        return
    print("FLAGGED" if result.flagged else "CLEAN")
    for m in result.matches:
        print(f"{m['file']}:{m['line']}: {m['rule_id']} [{m['risk_tier']}]")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["secret-scan"]:
        args = args[1:]
    mode = "full"
    if args[:1] in (["precommit"], ["propose"]):
        mode = args.pop(0)
    try:
        opts = _parse(args, FLAGS[mode])
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE[mode], file=sys.stderr)
        return 2

    root = Path(opts.get("--repo-root", "."))
    if mode == "propose":
        try:
            proposal = propose(root)
        except AllowlistInvalidError as exc:
            print(f"error: invalid allowlist: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(proposal, indent=2))
        return 1 if proposal["ineligible"] else 0

    fmt = opts.get("--format", "text")
    if mode == "full":
        result = scan(root)
    else:
        files = opts["--files"] or _git_changed(root)
        result = scan_files([Path(f) for f in files], repo_root=root)
    _emit(result, fmt)
    return 1 if result.flagged else 0


if __name__ == "__main__":
    sys.exit(main())
