"""License scanner: k-gram fingerprint comparison of gen/<component>/ against a reference corpus."""

from __future__ import annotations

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
MODEL_PIN = "none"
WEBHOOK_TIMEOUT_SECONDS = 10
RISK_TIERS = ("high", "medium", "low")

USAGE = "usage: hotdocs license-scan <component-id> [--repo-root=<dir>] [--format=json|text]"

_COMMENT_RE = re.compile(
    r'/\*.*?\*/|""".*?"""|\'\'\'.*?\'\'\'|//[^\n]*|#[^\n]*',
    re.DOTALL,
)
_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


class LicenseScanResult(dict):
    """A LicenseScanResult: its fields readable as keys or as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


class _UsageError(Exception):
    pass


def _field(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- corpus


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _entry_is_valid(entry) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("hashes"), list)
        and all(isinstance(h, str) for h in entry["hashes"])
        and entry.get("risk_tier") in RISK_TIERS
    )


def _corpus_is_usable(corpus) -> bool:
    if not isinstance(corpus, dict) or not isinstance(corpus.get("entries"), list):
        return False
    version = corpus.get("corpus_version", 0)
    threshold = corpus.get("block_threshold", DEFAULT_BLOCK_THRESHOLD)
    return (
        isinstance(version, int)
        and not isinstance(version, bool)
        and version >= 0
        and _is_number(threshold)
        and 0 < threshold <= 1
        and len(corpus["entries"]) > 0
        and all(_entry_is_valid(e) for e in corpus["entries"])
    )


def _not_evaluated(reason: str):
    return f"{GATE_TYPE}@4.0.0-{reason}", reason, None


def _load_corpus(root: Path):
    """Return (gate_version, reason, corpus); corpus is None when not evaluated."""
    configured = os.environ.get("VAR_LICENSE_CORPUS_PATH", "")
    if not configured:
        return _not_evaluated("no-reference-corpus")
    try:
        raw = (root / configured).read_bytes()
    except OSError:
        return _not_evaluated("corpus-unreadable")
    try:
        corpus = json.loads(raw)
    except ValueError:
        return _not_evaluated("corpus-invalid")
    if not _corpus_is_usable(corpus):
        return _not_evaluated("corpus-invalid")
    digest = hashlib.sha256(raw).hexdigest()[:12]
    version = corpus.get("corpus_version", 0)
    return f"{GATE_TYPE}@4.0.{version}+{digest}", None, corpus


# ---------------------------------------------------------------- content


def _kept(parts) -> bool:
    *dirs, name = parts
    return not (
        name.startswith(".")
        or name.endswith(".pyc")
        or any(d == "__pycache__" or d.startswith(".") for d in dirs)
    )


def _component_files(slug: str, root: Path):
    gen_dir = root / "gen" / slug
    files = [
        p for p in gen_dir.rglob("*")
        if p.is_file() and _kept(p.relative_to(gen_dir).parts)
    ]
    fixtures_dir = root / "specs" / "components" / slug / "acceptance" / "fixtures"
    files += [p for p in fixtures_dir.glob("*.py") if p.is_file()]
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def _component_content(component_id: str, root: Path) -> str:
    slug = component_id.removeprefix("comp-")
    return "".join(
        p.read_bytes().decode("utf-8", errors="replace") + "\n"
        for p in _component_files(slug, root)
    )


def _window_hashes(text: str) -> set:
    stripped = _COMMENT_RE.sub(" ", text)
    tokens = [t.lower() for t in _TOKEN_RE.findall(stripped)]
    return {
        _sha256_hex("\x1f".join(tokens[i:i + WINDOW_SIZE]))
        for i in range(len(tokens) - WINDOW_SIZE + 1)
    }


def _entry_score(windows: set, entry) -> float:
    return len(windows & set(entry["hashes"])) / len(windows) if windows else 0.0


# ---------------------------------------------------------------- evaluation


def _evaluate(component_id, version, reason, corpus, content) -> LicenseScanResult:
    if corpus is None:
        return LicenseScanResult(
            component_id=component_id,
            gate_version=version,
            evaluated=False,
            reason=reason,
            similarity_score=None,
            block_threshold=None,
            blocked=reason != "no-reference-corpus",
            matches=[],
        )
    windows = _window_hashes(content)
    scored = [(_entry_score(windows, e), e) for e in corpus["entries"]]
    score = max(s for s, _ in scored)
    threshold = corpus.get("block_threshold", DEFAULT_BLOCK_THRESHOLD)
    matches = [
        {
            "reference_id": e.get("reference_id"),
            "license_family": e.get("license_family"),
            "risk_tier": e["risk_tier"],
            "score": s,
        }
        for s, e in sorted(scored, key=lambda pair: -pair[0])
        if s > 0
    ]
    return LicenseScanResult(
        component_id=component_id,
        gate_version=version,
        evaluated=True,
        reason=None,
        similarity_score=score,
        block_threshold=threshold,
        blocked=score >= threshold,
        matches=matches,
    )


def _notify(url: str, payload: dict):
    """Attempt the webhook exactly once; return a delivery error or None."""
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=WEBHOOK_TIMEOUT_SECONDS):
            pass
    except urllib.error.HTTPError as exc:
        category = "auth" if exc.code in (401, 403) else "network"
        return {"category": category, "message": str(exc)}
    except Exception as exc:
        timed_out = isinstance(exc, TimeoutError) or isinstance(
            getattr(exc, "reason", None), TimeoutError
        )
        return {"category": "timeout" if timed_out else "network", "message": str(exc)}
    return None


def _apply_notification(result: LicenseScanResult) -> None:
    url = os.environ.get("VAR_COMPLIANCE_WEBHOOK_URL", "")
    result["notified"] = bool(url) and (
        result["blocked"] or any(m["risk_tier"] == "high" for m in result["matches"])
    )
    result["notification_delivery_error"] = None
    result["cache_hit"] = False
    if result["notified"]:
        result["notification_delivery_error"] = _notify(url, dict(result))


# ---------------------------------------------------------------- cache-manager


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_cache_manager(root: Path):
    try:
        base = root / "gen" / "cache-manager"
        if not base.is_dir():
            base = _tool_root() / "gen" / "cache-manager"
        package_init = base / "cache_manager" / "__init__.py"
        if package_init.is_file():
            spec = importlib.util.spec_from_file_location(
                "cache_manager",
                package_init,
                submodule_search_locations=[str(package_init.parent)],
            )
        else:
            spec = importlib.util.spec_from_file_location(
                "cache_manager", base / "cache_manager.py"
            )
        module = importlib.util.module_from_spec(spec)
        sys.modules["cache_manager"] = module
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- library


def gate_version(repo_root: Path) -> str:
    version, _reason, _corpus = _load_corpus(Path(repo_root))
    return version


def scan(component_id: str, repo_root: Path) -> LicenseScanResult:
    root = Path(repo_root)
    version, reason, corpus = _load_corpus(root)
    content = _component_content(component_id, root)
    cache = _load_cache_manager(root)
    key = None
    if cache is not None:
        key = cache.CacheKey(
            spec_bundle_hash="sha256:" + _sha256_hex(component_id),
            gate_inputs_hash="sha256:" + _sha256_hex(content),
            gate_version=version,
            model_pin=MODEL_PIN,
        )
        payload = _field(cache.get(key, repo_root=root), "payload")
        if payload is not None:
            return LicenseScanResult(dict(payload), cache_hit=True)
    result = _evaluate(component_id, version, reason, corpus, content)
    _apply_notification(result)
    if cache is not None:
        cache.put(
            key,
            cache.CachedResult(gate_type=GATE_TYPE, payload=dict(result), stored_at=_now_iso()),
            repo_root=root,
        )
    return result


# ---------------------------------------------------------------- CLI


def _parse(argv):
    opts = {"--repo-root": ".", "--format": "text"}
    component_id = None
    i = 0
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in opts:
            if not eq:
                if i + 1 >= len(argv):
                    raise _UsageError(f"{name} requires a value")
                i += 1
                value = argv[i]
            opts[name] = value
        elif token.startswith("-") or component_id is not None:
            raise _UsageError(f"unknown argument: {token}")
        else:
            component_id = token
        i += 1
    if component_id is None:
        raise _UsageError("missing <component-id>")
    if opts["--format"] not in ("json", "text"):
        raise _UsageError(f"invalid --format: {opts['--format']}")
    return component_id, opts["--repo-root"], opts["--format"]


def _print_text(result) -> None:
    print(f"component_id: {result['component_id']}")
    print(f"gate_version: {result['gate_version']}")
    print(f"similarity_score: {json.dumps(result['similarity_score'])}")
    print(f"block_threshold: {json.dumps(result['block_threshold'])}")
    print(f"blocked: {json.dumps(result['blocked'])}")
    print(f"notified: {json.dumps(result['notified'])}")
    for match in result["matches"]:
        print(
            f"match: {match['reference_id']} {match['license_family']} "
            f"risk_tier={match['risk_tier']} score={match['score']}"
        )
    if not result["evaluated"]:
        print(f"NOT EVALUATED: {result['reason']}")
        if result["reason"] == "no-reference-corpus":
            print("hint: set VAR_LICENSE_CORPUS_PATH to a reference corpus file to enable the scan")


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        component_id, repo_root, fmt = _parse(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    result = scan(component_id, Path(repo_root))
    if fmt == "json":
        print(json.dumps(result))
    else:
        _print_text(result)
    return 1 if result["blocked"] else 0
