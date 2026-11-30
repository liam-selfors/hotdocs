"""Generation loop: generate, check the surface, verify, retry with feedback."""

import dataclasses
import hashlib
import importlib.util
import json
import re
import sys
import uuid
from collections.abc import Mapping
from pathlib import Path

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")

_SCREENSHOT_LINE = ("Judge only what these screenshots show; they are the pages "
                    "the named criteria left open.")
_JSON_REQUEST = ('Reply with only a JSON object: '
                 '{"result": "pass" | "fail", "rationale": "..."}')


def _get(obj, name):
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(slug, repo_root):
    module = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / (module + ".py")
    name = "_generation_loop_%s_%s" % (module, uuid.uuid4().hex)
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(name, None)
    return mod


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _test_file(repo_root, slug, criterion_id):
    return (Path(repo_root) / "verification" / slug / "generated-test"
            / ("test_%s.py" % criterion_id.lower().replace("-", "_")))


def _sha256(path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _jsonable(value):
    if value is None or isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return dataclasses.asdict(value)


@dataclasses.dataclass
class AttemptLoopResult:
    passed: bool
    stop_reason: str
    attempts: list
    generation_result: object
    verification_report: object
    surface_report: object

    def to_dict(self):
        return {
            "passed": self.passed,
            "stop_reason": self.stop_reason,
            "attempts": [dict(a) for a in self.attempts],
            "generation_result": _jsonable(self.generation_result),
            "verification_report": _jsonable(self.verification_report),
            "surface_report": _jsonable(self.surface_report),
        }


def _parse_reply(response):
    error = _get(response, "model_call_error")
    if error:
        return {"result": "fail",
                "rationale": "judge unavailable: model call error: %s" % _get(error, "category")}
    text = _get(response, "text")
    try:
        stripped = text.strip()
        fenced = re.match(r"^```[^\n]*\n(.*?)\n?```\s*$", stripped, re.DOTALL)
        if fenced:
            stripped = fenced.group(1)
        data = json.loads(stripped)
    except (AttributeError, TypeError, ValueError):
        return {"result": "fail", "rationale": "judge unavailable: unparseable reply"}
    if not isinstance(data, dict) or data.get("result") not in ("pass", "fail"):
        return {"result": "fail", "rationale": "judge unavailable: invalid result"}
    return {"result": data["result"], "rationale": data.get("rationale", "")}


def make_closures(model, seed, repo_root, llm_backend=None):
    repo_root = Path(repo_root)
    loaded = {}

    def dep(slug):
        if slug not in loaded:
            loaded[slug] = _load(slug, repo_root)
        return loaded[slug]

    def test_author(bundle):
        return dep("test-author").author_test(
            bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)

    def judge(bundle):
        slug = _slug(bundle["component_id"])
        criterion_text = bundle["criterion_text"]
        requirement_text = bundle["requirement_text"]
        shot_lines = [line for line in criterion_text.splitlines()
                      if line.startswith("Screenshots:")]
        if shot_lines:
            ids = [part.strip() for part in shot_lines[0][len("Screenshots:"):].split(",")]
            images = []
            for cid in ids:
                directory = (repo_root / ".hotdocs" / "screenshots" / slug
                             / ("test_%s" % cid.lower().replace("-", "_")))
                images.extend(sorted(directory.glob("*.png")))
            if not images:
                return {"result": "fail",
                        "rationale": "judge unavailable: no screenshots for %s" % ", ".join(ids)}
            prompt = "\n\n".join([
                "## Criterion\n\n" + criterion_text,
                "## Requirement\n\n" + requirement_text,
                _SCREENSHOT_LINE,
                _JSON_REQUEST,
            ])
            response = dep("llm-vision").complete_with_images(
                prompt, images, model, repo_root=repo_root)
            return _parse_reply(response)
        parts = [
            "## Criterion\n\n" + criterion_text,
            "## Requirement\n\n" + requirement_text,
            "## Interface\n\n" + bundle["interface"],
        ]
        code_dir = repo_root / "gen" / slug
        for path in sorted(code_dir.rglob("*")):
            rel = path.relative_to(code_dir)
            if path.is_file() and "__pycache__" not in rel.parts:
                parts.append("## File: %s\n\n%s" % (rel.as_posix(),
                                                     path.read_text(encoding="utf-8",
                                                                    errors="replace")))
        parts.append(_JSON_REQUEST)
        response = dep("llm-endpoint").complete("\n\n".join(parts), model, backend=llm_backend)
        return _parse_reply(response)

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    if mode not in ("single", "agentic"):
        raise ValueError("mode must be 'single' or 'agentic', not %r" % (mode,))
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    loaded = {}

    def dep(dep_slug):
        if dep_slug not in loaded:
            loaded[dep_slug] = _load(dep_slug, repo_root)
        return loaded[dep_slug]

    test_author, judge = make_closures(model, seed, repo_root, llm_backend)
    feedback = sorted(set(retry_feedback or []))
    attempts = []
    generation_result = None
    surface_report = None
    verification_report = None
    previous_failing = {}
    reauthored_done = set()
    stop_reason = None

    for number in range(1, max_attempts + 1):
        surface_report = None
        verification_report = None
        if mode == "single":
            generation_result = dep("generator").generate(
                bundle, model, list(feedback) or None,
                repo_root=repo_root, llm_backend=llm_backend)
        else:
            generation_result = dep("agentic-generator").generate_agentic(
                bundle, model, list(feedback) or None,
                repo_root=repo_root, allow_unisolated_exec=allow_unisolated_exec)
        entry = {
            "number": number, "outcome": None, "retry_feedback": list(feedback),
            "error_category": None, "surface_ok": None, "overall": None,
            "failed_requirements": [],
            "transcript_sha256": _get(generation_result, "transcript_sha256"),
            "reauthored_tests": [],
        }
        current_failing = {}
        if _get(generation_result, "refused"):
            entry["outcome"] = "refused"
            stop_reason = "refused"
        elif _get(generation_result, "files"):
            surface_report = dep("surface-checker").check_surface(component_id, repo_root)
            if not _get(surface_report, "ok"):
                entry["outcome"] = "surface_failed"
                entry["surface_ok"] = False
            else:
                entry["surface_ok"] = True
                verification_report = dep("verifier-orchestrator").verify(
                    component_id, repo_root, judge=judge, test_author=test_author)
                overall = _get(verification_report, "overall")
                entry["overall"] = overall
                criteria = _get(verification_report, "criteria") or []
                entry["failed_requirements"] = sorted({
                    _get(c, "covers") for c in criteria
                    if _get(c, "result") == "fail"
                    and _get(c, "failure_origin") not in ("test", "environment")})
                for c in criteria:
                    if (_get(c, "kind") == "generated-test" and _get(c, "result") == "fail"
                            and _get(c, "failure_origin") == "implementation"):
                        cid = _get(c, "id")
                        current_failing[cid] = _sha256(_test_file(repo_root, slug, cid))
                if overall == "pass":
                    entry["outcome"] = "passed"
                    stop_reason = "passed"
                else:
                    entry["outcome"] = "verification_failed"
                    if any(_get(c, "failure_origin") == "environment" for c in criteria):
                        stop_reason = "environment"
        else:
            category = _get(_get(generation_result, "model_call_error"), "category")
            entry["outcome"] = "generation_failed"
            entry["error_category"] = category
            if category == "environment":
                stop_reason = "environment"
            elif category not in RETRIED_CATEGORIES:
                stop_reason = "not_retried"

        another_follows = stop_reason is None and number < max_attempts
        if entry["outcome"] == "verification_failed" and number > 1 and another_follows:
            stale = sorted(
                cid for cid, digest in current_failing.items()
                if cid not in reauthored_done and digest is not None
                and previous_failing.get(cid) == digest)
            for cid in stale:
                _test_file(repo_root, slug, cid).unlink()
                reauthored_done.add(cid)
            entry["reauthored_tests"] = stale
        previous_failing = current_failing

        feedback = sorted(set(feedback) | set(entry["failed_requirements"]))
        attempts.append(entry)
        if stop_reason == "passed" and mode == "single":
            dep("generator").commit_cache(generation_result, repo_root=repo_root)
        if on_attempt is not None:
            on_attempt(entry, generation_result, verification_report)
        if stop_reason is not None:
            break

    if stop_reason is None:
        stop_reason = "max_attempts"
    return AttemptLoopResult(
        passed=stop_reason == "passed",
        stop_reason=stop_reason,
        attempts=attempts,
        generation_result=generation_result,
        verification_report=verification_report,
        surface_report=surface_report,
    )
