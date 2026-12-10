"""License scanner: k-gram fingerprint comparison of gen/<component>/ against a
reference corpus of precomputed window hashes (R-LICENSE-001..012)."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GATE_TYPE = "license_scanner"
WINDOW_SIZE = 9
DEFAULT_BLOCK_THRESHOLD = 0.70
DEFAULT_CORPUS_VERSION = 0
REPORTING_FLOOR = 0.0
MODEL_PIN = "none"
WEBHOOK_TIMEOUT_SECONDS = 10
CORPUS_ENV = "VAR_LICENSE_CORPUS_PATH"
WEBHOOK_ENV = "VAR_COMPLIANCE_WEBHOOK_URL"
RISK_TIERS = ("high", "medium", "low")
NO_CORPUS = "no-reference-corpus"
CORPUS_UNREADABLE = "corpus-unreadable"
CORPUS_INVALID = "corpus-invalid"
USAGE = "usage: hotdocs license-scan <component-id> [--repo-root=<dir>] [--format=json|text]"

_COMMENT_RE = re.compile(
    r'/\*.*?\*/|""".*?"""|\'\'\'.*?\'\'\'|//[^\n]*|#[^\n]*', re.DOTALL
)
_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


@dataclasses.dataclass
class LicenseScanResult:
    component_id: str
    gate_version: str
    evaluated: bool
    reason: str | None
    similarity_score: float | None
    block_threshold: float | None
    blocked: bool
    matches: list
    notified: bool
    notification_delivery_error: dict | None
    cache_hit: bool

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def _field(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _slug(component_id: str) -> str:
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


# --- reference corpus -------------------------------------------------------


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _corpus_is_valid(data) -> bool:
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        return False
    if "corpus_version" in data:
        version = data["corpus_version"]
        if not isinstance(version, int) or isinstance(version, bool) or version < 0:
            return False
    if "block_threshold" in data:
        threshold = data["block_threshold"]
        if not _is_number(threshold) or not 0 < threshold <= 1:
            return False
    if not data["entries"]:
        return False
    for entry in data["entries"]:
        if not isinstance(entry, dict):
            return False
        hashes = entry.get("hashes")
        if not isinstance(hashes, list) or not all(isinstance(h, str) for h in hashes):
            return False
        if entry.get("risk_tier") not in RISK_TIERS:
            return False
    return True


def _load_corpus(repo_root: Path):
    """Return (reason, corpus, raw_bytes); reason is None for a usable corpus."""
    value = os.environ.get(CORPUS_ENV, "")
    if not value:
        return NO_CORPUS, None, None
    path = Path(value)
    if not path.is_absolute():
        path = Path(repo_root) / path
    try:
        raw = path.read_bytes()
    except OSError:
        return CORPUS_UNREADABLE, None, None
    try:
        data = json.loads(raw)
    except ValueError:
        return CORPUS_INVALID, None, None
    if not _corpus_is_valid(data):
        return CORPUS_INVALID, None, None
    return None, data, raw


def _gate_version_for(reason, corpus, raw) -> str:
    if reason is not None:
        return f"{GATE_TYPE}@4.0.0-{reason}"
    version = corpus.get("corpus_version", DEFAULT_CORPUS_VERSION)
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return f"{GATE_TYPE}@4.0.{version}+{digest}"


def gate_version(repo_root: Path) -> str:
    return _gate_version_for(*_load_corpus(Path(repo_root)))


# --- component content -------------------------------------------------------


def _read_content(repo_root: Path, slug: str) -> list:
    base = Path(repo_root) / "gen" / slug
    files = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__" and not d.startswith(".")]
        for name in filenames:
            if name.startswith(".") or name.endswith(".pyc"):
                continue
            path = Path(dirpath) / name
            files.append((path.relative_to(base).as_posix(), path.read_bytes()))
    return sorted(files)


def _gate_inputs_hash(component_id: str, files: list) -> str:
    digest = hashlib.sha256()
    digest.update(component_id.encode("utf-8") + b"\0")
    for rel, data in files:
        digest.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0")
        digest.update(data)
    return "sha256:" + digest.hexdigest()


def _window_hashes(text: str) -> set:
    tokens = [t.lower() for t in _TOKEN_RE.findall(_COMMENT_RE.sub(" ", text))]
    return {
        hashlib.sha256("\x1f".join(tokens[i:i + WINDOW_SIZE]).encode("utf-8")).hexdigest()
        for i in range(len(tokens) - WINDOW_SIZE + 1)
    }


# --- cache-manager -------------------------------------------------------------


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load_cache_manager(repo_root: Path):
    directory = Path(repo_root) / "gen" / "cache-manager"
    if not directory.is_dir():
        tool_root = _tool_root()
        if tool_root is None:
            return None
        directory = tool_root / "gen" / "cache-manager"
    package_init = directory / "cache_manager" / "__init__.py"
    flat = directory / "cache_manager.py"
    if package_init.is_file():
        spec = importlib.util.spec_from_file_location(
            "cache_manager", package_init,
            submodule_search_locations=[str(package_init.parent)],
        )
    elif flat.is_file():
        spec = importlib.util.spec_from_file_location("cache_manager", flat)
    else:
        return None
    try:
        module = importlib.util.module_from_spec(spec)
        sys.modules["cache_manager"] = module
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop("cache_manager", None)
        return None
    return module


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- notification ----------------------------------------------------------------


def _post_webhook(url: str, payload: dict):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=WEBHOOK_TIMEOUT_SECONDS) as response:
            response.read()
    except urllib.error.HTTPError as exc:
        category = "auth" if exc.code in (401, 403) else "network"
        return {"category": category, "message": f"HTTP {exc.code}"}
    except urllib.error.URLError as exc:
        category = "timeout" if isinstance(exc.reason, TimeoutError) else "network"
        return {"category": category, "message": str(exc.reason)}
    except TimeoutError as exc:
        return {"category": "timeout", "message": str(exc) or "timed out"}
    except Exception as exc:
        return {"category": "network", "message": str(exc)}
    return None


def _notify_if_due(result: LicenseScanResult) -> None:
    url = os.environ.get(WEBHOOK_ENV, "")
    result.notified = bool(url) and (
        result.blocked or any(m["risk_tier"] == "high" for m in result.matches)
    )
    if result.notified:
        result.notification_delivery_error = _post_webhook(url, result.to_dict())


# --- scan --------------------------------------------------------------------------


def _evaluate(component_id, version, reason, corpus, files) -> LicenseScanResult:
    if reason is not None:
        return LicenseScanResult(
            component_id=component_id,
            gate_version=version,
            evaluated=False,
            reason=reason,
            similarity_score=None,
            block_threshold=None,
            blocked=reason != NO_CORPUS,
            matches=[],
            notified=False,
            notification_delivery_error=None,
            cache_hit=False,
        )
    windows = set()
    for _, data in files:
        windows |= _window_hashes(data.decode("utf-8", errors="replace"))
    threshold = float(corpus.get("block_threshold", DEFAULT_BLOCK_THRESHOLD))
    best = 0.0
    matches = []
    for entry in corpus["entries"]:
        score = len(windows & set(entry["hashes"])) / len(windows) if windows else 0.0
        best = max(best, score)
        if score > REPORTING_FLOOR:
            matches.append({
                "reference_id": entry.get("reference_id"),
                "license_family": entry.get("license_family"),
                "risk_tier": entry["risk_tier"],
                "score": score,
            })
    matches.sort(key=lambda m: (-m["score"], str(m["reference_id"])))
    return LicenseScanResult(
        component_id=component_id,
        gate_version=version,
        evaluated=True,
        reason=None,
        similarity_score=best,
        block_threshold=threshold,
        blocked=best >= threshold,
        matches=matches,
        notified=False,
        notification_delivery_error=None,
        cache_hit=False,
    )


def scan(component_id: str, repo_root: Path) -> LicenseScanResult:
    repo_root = Path(repo_root)
    reason, corpus, raw = _load_corpus(repo_root)
    version = _gate_version_for(reason, corpus, raw)
    files = _read_content(repo_root, _slug(component_id))
    inputs_hash = _gate_inputs_hash(component_id, files)

    cache = _load_cache_manager(repo_root)
    cache_key = None
    if cache is not None:
        cache_key = cache.CacheKey(
            spec_bundle_hash=inputs_hash,
            gate_inputs_hash=inputs_hash,
            gate_version=version,
            model_pin=MODEL_PIN,
        )
        cached = cache.get(cache_key, repo_root=repo_root)
        payload = _field(cached, "payload")
        if payload is not None:
            values = {f.name: _field(payload, f.name) for f in dataclasses.fields(LicenseScanResult)}
            values["cache_hit"] = True
            return LicenseScanResult(**values)

    result = _evaluate(component_id, version, reason, corpus, files)
    _notify_if_due(result)
    if cache is not None:
        cache.put(
            cache_key,
            cache.CachedResult(gate_type=GATE_TYPE, payload=result.to_dict(), stored_at=_now_iso()),
            repo_root=repo_root,
        )
    return result


# --- CLI -----------------------------------------------------------------------------


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _format_text(result: LicenseScanResult) -> str:
    lines = [
        f"license scan: {result.component_id}",
        f"gate_version: {result.gate_version}",
        f"evaluated: {json.dumps(result.evaluated)}",
        f"similarity_score: {json.dumps(result.similarity_score)}",
        f"block_threshold: {json.dumps(result.block_threshold)}",
        f"blocked: {json.dumps(result.blocked)}",
    ]
    for match in result.matches:
        lines.append(
            f"match: {match['reference_id']} ({match['license_family']}, "
            f"risk_tier={match['risk_tier']}) score={match['score']}"
        )
    lines.append(f"notified: {json.dumps(result.notified)}")
    if not result.evaluated:
        lines.append(f"NOT EVALUATED: {result.reason}")
        if result.reason == NO_CORPUS:
            lines.append(f"hint: set {CORPUS_ENV} to a reference corpus file to enable the scan")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    component_id = None
    repo_root = None
    fmt = "text"
    i = 0
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in ("--repo-root", "--format"):
            if not eq:
                if i + 1 >= len(argv):
                    return _usage_error(f"{name} requires a value")
                i += 1
                value = argv[i]
            if name == "--repo-root":
                repo_root = value
            else:
                fmt = value
        elif token.startswith("-") or component_id is not None:
            return _usage_error(f"unknown argument: {token}")
        else:
            component_id = token
        i += 1
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    if component_id is None:
        return _usage_error("missing <component-id>")

    result = scan(component_id, Path(repo_root) if repo_root is not None else Path.cwd())
    if fmt == "json":
        print(json.dumps(result.to_dict()))
    else:
        print(_format_text(result))
    return 1 if result.blocked else 0
