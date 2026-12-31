"""Generation loop: bounded generate / surface-check / verify attempts."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import re
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")

_JSON_REQUEST = ('Reply with only a JSON object: '
                 '{"result": "pass" | "fail", "rationale": "..."}')
_SCREENSHOT_LINE = ("Judge only what these screenshots show; "
                    "they are the pages the named criteria left open.")
_FENCE = re.compile(r"```[^\n]*\n(.*?)\n?```", re.S)


def _get(obj, name, default=None):
    """Dual dict-or-attribute access; an absent or None value reads as default."""
    if isinstance(obj, dict):
        value = obj.get(name)
    else:
        value = getattr(obj, name, None)
    return default if value is None else value


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_dep(repo_root: Path, slug: str):
    module = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module}.py"
    name = f"_generation_loop_dep_{module}_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(name, None)
    return mod


def _loader(repo_root: Path):
    cache = {}

    def load(slug):
        if slug not in cache:
            cache[slug] = _load_dep(repo_root, slug)
        return cache[slug]

    return load


def _plain(value):
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    return value


@dataclass
class AttemptLoopResult:
    passed: bool
    stop_reason: str
    attempts: list = field(default_factory=list)
    generation_result: object = None
    verification_report: object = None
    surface_report: object = None

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "stop_reason": self.stop_reason,
            "attempts": [dict(a) for a in self.attempts],
            "generation_result": _plain(self.generation_result),
            "verification_report": _plain(self.verification_report),
            "surface_report": _plain(self.surface_report),
        }


def _test_path(repo_root: Path, slug: str, criterion_id: str) -> Path:
    name = "test_" + criterion_id.lower().replace("-", "_") + ".py"
    return repo_root / "verification" / slug / "generated-test" / name


def _file_sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def run_attempts(component_id: str, bundle, repo_root: Path, model: str, *,
                 mode: str = "single", max_attempts: int = 3,
                 retry_feedback=None, seed: int = 0,
                 llm_backend=None, allow_unisolated_exec: bool = False,
                 on_attempt=None) -> AttemptLoopResult:
    if mode not in ("single", "agentic"):
        raise ValueError(f"unknown mode: {mode!r}")
    if max_attempts < 1:
        raise ValueError(f"max_attempts must be at least 1, got {max_attempts!r}")
    repo_root = Path(repo_root)
    slug = component_id.removeprefix("comp-")
    load = _loader(repo_root)
    test_author_fn, judge_fn = make_closures(model, seed, repo_root, llm_backend)

    feedback_ids = sorted(set(retry_feedback or []))
    drift_lines: list = []
    attempts: list = []
    generation_result = verification_report = surface_report = None
    passed = False
    stop_reason = "max_attempts"
    prev = None  # (signature, findings, impl hashes) of a verification_failed previous attempt
    reauthored_ever: set = set()

    for number in range(1, max_attempts + 1):
        feedback = feedback_ids + drift_lines
        if mode == "single":
            generation_result = load("generator").generate(
                bundle, model, feedback or None,
                repo_root=repo_root, llm_backend=llm_backend)
        else:
            generation_result = load("agentic-generator").generate_agentic(
                bundle, model, feedback or None,
                repo_root=repo_root, allow_unisolated_exec=allow_unisolated_exec)
        surface_report = None
        verification_report = None
        entry = {
            "number": number,
            "outcome": None,
            "retry_feedback": list(feedback),
            "error_category": None,
            "surface_ok": None,
            "overall": None,
            "failed_requirements": [],
            "transcript_sha256": _get(generation_result, "transcript_sha256"),
            "reauthored_tests": [],
        }
        attempts.append(entry)
        drift_lines = []
        current = None
        stop = None

        refused = _get(generation_result, "refused")
        error = _get(generation_result, "model_call_error")
        if refused:
            entry["outcome"] = "refused"
            stop = "refused"
        elif error:
            category = _get(error, "category")
            entry["outcome"] = "generation_failed"
            entry["error_category"] = category
            if category == "environment":
                stop = "environment"
            elif category not in RETRIED_CATEGORIES:
                stop = "not_retried"
        else:
            surface_report = load("surface-checker").check_surface(component_id, repo_root)
            entry["surface_ok"] = bool(_get(surface_report, "ok"))
            if not entry["surface_ok"]:
                entry["outcome"] = "surface_failed"
            else:
                verification_report = load("verifier-orchestrator").verify(
                    component_id, repo_root, judge=judge_fn, test_author=test_author_fn)
                overall = _get(verification_report, "overall")
                entry["overall"] = overall
                if overall == "pass":
                    entry["outcome"] = "passed"
                    passed = True
                    stop = "passed"
                    if mode == "single":
                        load("generator").commit_cache(generation_result, repo_root=repo_root)
                else:
                    entry["outcome"] = "verification_failed"
                    criteria = _get(verification_report, "criteria") or []
                    findings = list(_get(verification_report, "interface_drift_findings") or [])
                    failed = [c for c in criteria if _get(c, "result") == "fail"]
                    entry["failed_requirements"] = sorted({
                        _get(c, "covers") for c in failed
                        if _get(c, "failure_origin") not in ("test", "environment")})
                    signature = [[_get(c, "id"), _get(c, "failure_detail")] for c in failed]
                    impl = {}
                    for c in failed:
                        if (_get(c, "kind") == "generated-test"
                                and _get(c, "failure_origin") == "implementation"):
                            cid = _get(c, "id")
                            impl[cid] = _file_sha(_test_path(repo_root, slug, cid))
                    score = _get(verification_report, "mutation_score")
                    threshold = _get(verification_report, "mutation_threshold")
                    if any(_get(c, "failure_origin") == "environment" for c in criteria):
                        stop = "environment"
                    elif (not failed and not findings
                          and _get(verification_report, "mutation_error") is None
                          and isinstance(score, (int, float))
                          and isinstance(threshold, (int, float))
                          and score < threshold):
                        stop = "mutation"
                    else:
                        deleted = []
                        if prev is not None and number < max_attempts:
                            for cid, digest in impl.items():
                                if (cid not in reauthored_ever and digest is not None
                                        and prev[2].get(cid) == digest):
                                    _test_path(repo_root, slug, cid).unlink()
                                    deleted.append(cid)
                        reauthored_ever.update(deleted)
                        entry["reauthored_tests"] = sorted(deleted)
                        repeat = (prev is not None
                                  and signature == prev[0]
                                  and findings == prev[1]
                                  and bool(signature or findings)
                                  and all(detail is not None for _, detail in signature))
                        if repeat and not deleted:
                            stop = "repeated_failure"
                    drift_lines = [f"interface drift: {f}" for f in findings]
                    current = (signature, findings, impl)

        feedback_ids = sorted(set(feedback_ids) | set(entry["failed_requirements"]))
        prev = current
        if on_attempt is not None:
            on_attempt(entry, generation_result, verification_report)
        if stop is not None:
            stop_reason = stop
            break

    return AttemptLoopResult(
        passed=passed,
        stop_reason=stop_reason,
        attempts=attempts,
        generation_result=generation_result,
        verification_report=verification_report,
        surface_report=surface_report,
    )


def _unavailable(reason: str) -> dict:
    return {"result": "fail", "rationale": f"judge unavailable: {reason}"}


def _read_verdict(response) -> dict:
    error = _get(response, "model_call_error")
    if error:
        return _unavailable(f"model call error: {_get(error, 'category')}")
    text = (_get(response, "text") or "").strip()
    match = _FENCE.fullmatch(text)
    if match:
        text = match.group(1)
    try:
        data = json.loads(text)
        result = data.get("result")
    except (ValueError, AttributeError):
        return _unavailable("unparseable reply")
    if result not in ("pass", "fail"):
        return _unavailable(f"invalid result {result!r}")
    return {"result": result, "rationale": data.get("rationale")}


def make_closures(model: str, seed: int, repo_root: Path, llm_backend=None) -> tuple:
    repo_root = Path(repo_root)
    load = _loader(repo_root)

    def test_author(bundle):
        return load("test-author").author_test(
            bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)

    def judge(bundle):
        slug = bundle["component_id"].removeprefix("comp-")
        criterion_text = bundle["criterion_text"]
        requirement_text = bundle["requirement_text"]
        ids = None
        for line in criterion_text.splitlines():
            if line.startswith("Screenshots:"):
                ids = [part.strip() for part in line[len("Screenshots:"):].split(",")]
                break
        if ids is not None:
            images = []
            for cid in ids:
                shot_dir = (repo_root / ".hotdocs" / "screenshots" / slug
                            / ("test_" + cid.lower().replace("-", "_")))
                images.extend(sorted(shot_dir.glob("*.png")))
            if not images:
                return _unavailable("no screenshots for " + ", ".join(ids))
            prompt = "\n\n".join([
                "You are judging whether a component satisfies one acceptance criterion.",
                "## Criterion\n\n" + criterion_text,
                "## Requirement\n\n" + requirement_text,
                _SCREENSHOT_LINE,
                _JSON_REQUEST,
            ])
            response = load("llm-vision").complete_with_images(
                prompt, images, model, repo_root=repo_root)
            return _read_verdict(response)

        code_dir = repo_root / "gen" / slug
        code_parts = []
        for path in sorted(code_dir.rglob("*")):
            rel = path.relative_to(code_dir)
            if "__pycache__" in rel.parts or not path.is_file():
                continue
            code_parts.append(f"### {rel.as_posix()}\n\n"
                              + path.read_text(encoding="utf-8", errors="replace"))
        prompt = "\n\n".join([
            "You are judging whether a generated component satisfies one acceptance criterion.",
            "## Criterion\n\n" + criterion_text,
            "## Requirement\n\n" + requirement_text,
            "## Interface\n\n" + bundle["interface"],
            "## Code\n\n" + "\n\n".join(code_parts),
            _JSON_REQUEST,
        ])
        response = load("llm-endpoint").complete(prompt, model, backend=llm_backend)
        return _read_verdict(response)

    return (test_author, judge)
