"""Generation loop: bounded generate / surface-check / verify attempts."""

import dataclasses
import hashlib
import importlib.util
import json
import re
import sys
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")

_SCREENSHOT_LINE = ("Judge only what these screenshots show; they are the pages "
                    "the named criteria left open.")
_JSON_REQUEST = ('Reply with JSON only: {"result": "pass" | "fail", "rationale": "..."}')


def _get(obj, name):
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_dependency(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module}.py"
    name = f"_generation_loop_dep_{module}_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(name, None)
    return mod


def _jsonable(value):
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return to_dict()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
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

    def to_dict(self):
        return {
            "passed": self.passed,
            "stop_reason": self.stop_reason,
            "attempts": [dict(a) for a in self.attempts],
            "generation_result": _jsonable(self.generation_result),
            "verification_report": _jsonable(self.verification_report),
            "surface_report": _jsonable(self.surface_report),
        }


# --- judge / test_author closures -------------------------------------------

def _judge_fail(reason):
    return {"result": "fail", "rationale": f"judge unavailable: {reason}"}


def _read_verdict(response):
    error = _get(response, "model_call_error")
    if error:
        return _judge_fail(f"model call error: {_get(error, 'category')}")
    text = (_get(response, "text") or "").strip()
    fenced = re.match(r"^```[^\n]*\n(.*?)\n?```\s*$", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    try:
        data = json.loads(text)
    except ValueError:
        return _judge_fail("unparseable reply")
    result = data.get("result") if isinstance(data, dict) else None
    if result not in ("pass", "fail"):
        return _judge_fail(f"invalid result: {result!r}")
    return {"result": result, "rationale": data.get("rationale")}


def _screenshot_ids(criterion_text):
    for line in str(criterion_text).splitlines():
        stripped = line.strip()
        if stripped.startswith("Screenshots:"):
            return [s.strip() for s in stripped[len("Screenshots:"):].split(",")]
    return None


def _candidate_files(repo_root, slug):
    root = Path(repo_root) / "gen" / slug
    sections = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if "__pycache__" in rel.parts or not path.is_file():
            continue
        content = path.read_text(encoding="utf-8", errors="replace")
        sections.append(f"### {rel.as_posix()}\n\n{content}")
    return "\n\n".join(sections)


def make_closures(model, seed, repo_root, llm_backend=None):
    repo_root = Path(repo_root)

    def test_author(bundle):
        mod = _load_dependency("test-author", repo_root)
        return mod.author_test(bundle, model, seed=seed, repo_root=repo_root,
                               llm_backend=llm_backend)

    def judge(bundle):
        slug = _slug(bundle["component_id"])
        criterion_text = bundle["criterion_text"]
        requirement_text = bundle["requirement_text"]
        ids = _screenshot_ids(criterion_text)
        if ids is not None:
            shots_root = repo_root / ".hotdocs" / "screenshots" / slug
            images = []
            for cid in ids:
                folder = shots_root / f"test_{cid.lower().replace('-', '_')}"
                images.extend(sorted(folder.glob("*.png")))
            if not images:
                return _judge_fail(f"no screenshots for {', '.join(ids)}")
            prompt = (
                "You are judging whether an acceptance criterion is met.\n\n"
                f"## Criterion\n\n{criterion_text}\n\n"
                f"## Requirement\n\n{requirement_text}\n\n"
                f"{_SCREENSHOT_LINE}\n\n"
                f"{_JSON_REQUEST}\n"
            )
            vision = _load_dependency("llm-vision", repo_root)
            response = vision.complete_with_images(prompt, images, model,
                                                   repo_root=repo_root)
            return _read_verdict(response)
        prompt = (
            "You are judging whether a component's code meets an acceptance criterion.\n\n"
            f"## Criterion\n\n{criterion_text}\n\n"
            f"## Requirement\n\n{requirement_text}\n\n"
            f"## Interface\n\n{bundle['interface']}\n\n"
            f"## Code\n\n{_candidate_files(repo_root, slug)}\n\n"
            f"{_JSON_REQUEST}\n"
        )
        endpoint = _load_dependency("llm-endpoint", repo_root)
        response = endpoint.complete(prompt, model, backend=llm_backend)
        return _read_verdict(response)

    return (test_author, judge)


# --- loop helpers ------------------------------------------------------------

def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _test_path(repo_root, slug, criterion_id):
    name = f"test_{str(criterion_id).lower().replace('-', '_')}.py"
    return Path(repo_root) / "verification" / slug / "generated-test" / name


def _test_hashes(repo_root, slug, criteria):
    hashes = {}
    for c in criteria:
        if (_get(c, "kind") == "generated-test" and _get(c, "result") == "fail"
                and _get(c, "failure_origin") == "implementation"):
            path = _test_path(repo_root, slug, _get(c, "id"))
            if path.is_file():
                hashes[_get(c, "id")] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _failure_signature(report):
    criteria = list(_get(report, "criteria") or [])
    fails = [[_get(c, "id"), _get(c, "failure_detail")]
             for c in criteria if _get(c, "result") == "fail"]
    drift = list(_get(report, "interface_drift_findings") or [])
    return fails, drift


def _verification_stop(report, criteria, prev_report):
    if any(_get(c, "failure_origin") == "environment" for c in criteria):
        return "environment"
    fails, drift = _failure_signature(report)
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if (not fails and not drift and _get(report, "mutation_error") is None
            and _is_number(score) and _is_number(threshold) and score < threshold):
        return "mutation"
    if prev_report is not None:
        prev_fails, prev_drift = _failure_signature(prev_report)
        if (fails == prev_fails and drift == prev_drift and (fails or drift)
                and all(detail is not None for _, detail in fails)):
            return "repeated_failure"
    return None


def run_attempts(component_id, bundle, repo_root, model, *, mode="single",
                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    if mode not in ("single", "agentic"):
        raise ValueError(f"unknown mode: {mode!r}")
    if max_attempts < 1:
        raise ValueError(f"max_attempts must be at least 1, got {max_attempts!r}")
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    modules = {}

    def dep(dep_slug):
        if dep_slug not in modules:
            modules[dep_slug] = _load_dependency(dep_slug, repo_root)
        return modules[dep_slug]

    test_author, judge = make_closures(model, seed, repo_root, llm_backend)

    ids = sorted(set(retry_feedback or []))
    drift_lines = []
    prev_report = None
    prev_hashes = {}
    reauthored = set()
    attempts = []
    gen_result = ver_report = surf_report = None
    stop_reason = "max_attempts"

    for number in range(1, max_attempts + 1):
        feedback = ids + drift_lines
        if mode == "single":
            gen_result = dep("generator").generate(
                bundle, model, feedback or None,
                repo_root=repo_root, llm_backend=llm_backend)
        else:
            gen_result = dep("agentic-generator").generate_agentic(
                bundle, model, feedback or None,
                repo_root=repo_root, allow_unisolated_exec=allow_unisolated_exec)
        ver_report = surf_report = None
        entry = {
            "number": number,
            "outcome": None,
            "retry_feedback": list(feedback),
            "error_category": None,
            "surface_ok": None,
            "overall": None,
            "failed_requirements": [],
            "transcript_sha256": _get(gen_result, "transcript_sha256"),
            "reauthored_tests": [],
        }
        attempts.append(entry)
        more = number < max_attempts
        stop = None
        next_ids, next_drift = ids, []
        hashes = {}
        failed_report = None

        if _get(gen_result, "refused"):
            entry["outcome"] = "refused"
            stop = "refused"
        elif _get(gen_result, "model_call_error") or not (_get(gen_result, "files") or {}):
            entry["outcome"] = "generation_failed"
            category = _get(_get(gen_result, "model_call_error"), "category")
            entry["error_category"] = category
            if category == "environment":
                stop = "environment"
            elif category not in RETRIED_CATEGORIES:
                stop = "not_retried"
        else:
            surf_report = dep("surface-checker").check_surface(component_id, repo_root)
            if not _get(surf_report, "ok"):
                entry["outcome"] = "surface_failed"
                entry["surface_ok"] = False
            else:
                entry["surface_ok"] = True
                ver_report = dep("verifier-orchestrator").verify(
                    component_id, repo_root, judge=judge, test_author=test_author)
                overall = _get(ver_report, "overall")
                entry["overall"] = overall
                criteria = list(_get(ver_report, "criteria") or [])
                if overall == "pass":
                    entry["outcome"] = "passed"
                    stop = "passed"
                else:
                    entry["outcome"] = "verification_failed"
                    failed = sorted({
                        _get(c, "covers") for c in criteria
                        if _get(c, "result") == "fail"
                        and _get(c, "failure_origin") not in ("test", "environment")
                    })
                    entry["failed_requirements"] = failed
                    drift = list(_get(ver_report, "interface_drift_findings") or [])
                    next_ids = sorted(set(ids) | set(failed))
                    next_drift = [f"interface drift: {finding}" for finding in drift]
                    hashes = _test_hashes(repo_root, slug, criteria)
                    failed_report = ver_report
                    stop = _verification_stop(ver_report, criteria, prev_report)
                    if stop is None and more:
                        stale = sorted(
                            cid for cid, digest in hashes.items()
                            if prev_hashes.get(cid) == digest and cid not in reauthored)
                        for cid in stale:
                            _test_path(repo_root, slug, cid).unlink()
                        reauthored.update(stale)
                        entry["reauthored_tests"] = stale

        if on_attempt is not None:
            on_attempt(entry, gen_result, ver_report)

        if stop is None and not more:
            stop = "max_attempts"
        if stop is not None:
            stop_reason = stop
            if stop == "passed" and mode == "single":
                dep("generator").commit_cache(gen_result, repo_root=repo_root)
            break
        ids, drift_lines = next_ids, next_drift
        prev_report, prev_hashes = failed_report, hashes

    return AttemptLoopResult(
        passed=stop_reason == "passed",
        stop_reason=stop_reason,
        attempts=attempts,
        generation_result=gen_result,
        verification_report=ver_report,
        surface_report=surf_report,
    )
