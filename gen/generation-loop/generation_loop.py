"""Generation loop: generate, check the surface, verify, retry with failed ids."""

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

_SCREENSHOT_LINE = ("Judge only what these screenshots show; they are the pages "
                    "the named criteria left open.")
_JSON_REQUEST = ('Reply with JSON only, exactly of the form '
                 '{"result": "pass" | "fail", "rationale": "..."}.')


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


def _jsonable(value):
    if value is None or isinstance(value, dict):
        return value
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return to_dict()
    return dataclasses.asdict(value)


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root():
    here = Path(__file__).resolve()
    return next(d.parent for d in here.parents if d.name == "gen")


def _load(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    name = f"_generation_loop_dep_{module}_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(name, directory / f"{module}.py")
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    try:
        spec.loader.exec_module(loaded)
    finally:
        sys.modules.pop(name, None)
    return loaded


def _loader(repo_root):
    cache = {}

    def dep(slug):
        if slug not in cache:
            cache[slug] = _load(slug, repo_root)
        return cache[slug]

    return dep


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _test_file(repo_root, slug, criterion_id):
    name = "test_" + criterion_id.lower().replace("-", "_") + ".py"
    return Path(repo_root) / "verification" / slug / "generated-test" / name


def _sha256(path):
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_number(value):
    return isinstance(value, (int, float))


def _unavailable(reason):
    return {"result": "fail", "rationale": f"judge unavailable: {reason}"}


def _unfence(text):
    text = text.strip()
    match = re.match(r"^```[^\n]*\n(.*?)\n?```$", text, re.S)
    if match:
        text = match.group(1)
    return text.strip()


def _read_verdict(response):
    error = _get(response, "model_call_error")
    if error is not None:
        return _unavailable(f"model call error: {_get(error, 'category')}")
    text = _unfence(_get(response, "text") or "")
    try:
        data = json.loads(text)
    except ValueError:
        return _unavailable("unparseable reply")
    result = data.get("result") if isinstance(data, dict) else None
    if result not in ("pass", "fail"):
        return _unavailable(f"invalid result {result!r}")
    return {"result": result, "rationale": data.get("rationale")}


def make_closures(model, seed, repo_root, llm_backend=None):
    root = Path(repo_root)
    dep = _loader(root)

    def test_author(bundle):
        return dep("test-author").author_test(
            bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)

    def judge(bundle):
        criterion_text = bundle["criterion_text"]
        requirement_text = bundle["requirement_text"]
        slug = _slug(bundle["component_id"])
        ids = None
        for line in criterion_text.splitlines():
            if line.startswith("Screenshots:"):
                ids = [part.strip() for part in line[len("Screenshots:"):].split(",")]
                break
        if ids is not None:
            images = []
            for cid in ids:
                directory = (root / ".hotdocs" / "screenshots" / slug
                             / ("test_" + cid.lower().replace("-", "_")))
                images.extend(sorted(p for p in directory.glob("*.png") if p.is_file()))
            if not images:
                return _unavailable("no screenshots for " + ", ".join(ids))
            prompt = (
                "You are judging whether a component satisfies one acceptance criterion.\n\n"
                f"## Criterion\n\n{criterion_text}\n\n"
                f"## Requirement\n\n{requirement_text}\n\n"
                f"{_SCREENSHOT_LINE}\n\n"
                f"{_JSON_REQUEST}\n"
            )
            response = dep("llm-vision").complete_with_images(
                prompt, images, model, repo_root=repo_root)
            return _read_verdict(response)
        code_dir = root / "gen" / slug
        sections = []
        for path in sorted(code_dir.rglob("*")):
            rel = path.relative_to(code_dir)
            if "__pycache__" in rel.parts or not path.is_file():
                continue
            content = path.read_text(encoding="utf-8", errors="replace")
            sections.append(f"### {rel.as_posix()}\n\n{content}")
        prompt = (
            "You are judging whether a component's implementation satisfies one "
            "acceptance criterion.\n\n"
            f"## Criterion\n\n{criterion_text}\n\n"
            f"## Requirement\n\n{requirement_text}\n\n"
            f"## Interface\n\n{bundle['interface']}\n\n"
            "## Implementation\n\n" + "\n\n".join(sections) + "\n\n"
            f"{_JSON_REQUEST}\n"
        )
        response = dep("llm-endpoint").complete(prompt, model, backend=llm_backend)
        return _read_verdict(response)

    return test_author, judge


def run_attempts(component_id, bundle, repo_root, model, *, mode="single",
                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    if mode not in ("single", "agentic"):
        raise ValueError(f"unknown mode: {mode!r}")
    if max_attempts < 1:
        raise ValueError(f"max_attempts must be at least 1, got {max_attempts}")

    dep = _loader(repo_root)
    test_author, judge = make_closures(model, seed, repo_root, llm_backend)
    slug = _slug(component_id)

    feedback = sorted(set(retry_feedback or []))
    attempts = []
    passed = False
    stop_reason = "max_attempts"
    generation_result = surface_report = verification_report = None
    prev_signature = None
    prev_hashes = {}
    reauthored = set()

    for number in range(1, max_attempts + 1):
        if mode == "single":
            result = dep("generator").generate(
                bundle, model, feedback or None,
                repo_root=repo_root, llm_backend=llm_backend)
        else:
            result = dep("agentic-generator").generate_agentic(
                bundle, model, feedback or None,
                repo_root=repo_root, allow_unisolated_exec=allow_unisolated_exec)
        generation_result = result
        surface_report = None
        verification_report = None
        error_category = None
        surface_ok = None
        overall = None
        failed = []
        signature = None

        error = _get(result, "model_call_error")
        if _get(result, "refused") is not None:
            outcome = "refused"
        elif error is not None or not (_get(result, "files") or {}):
            outcome = "generation_failed"
            error_category = _get(error, "category")
        else:
            surface_report = dep("surface-checker").check_surface(component_id, repo_root)
            if not _get(surface_report, "ok"):
                outcome = "surface_failed"
                surface_ok = False
            else:
                surface_ok = True
                verification_report = dep("verifier-orchestrator").verify(
                    component_id, repo_root, judge=judge, test_author=test_author)
                overall = _get(verification_report, "overall")
                outcome = "passed" if overall == "pass" else "verification_failed"
                criteria = _get(verification_report, "criteria") or []
                failing = [c for c in criteria if _get(c, "result") == "fail"]
                failed = sorted({
                    _get(c, "covers") for c in failing
                    if _get(c, "failure_origin") not in ("test", "environment")
                })
                signature = [[_get(c, "id"), _get(c, "failure_detail")] for c in failing]

        stop = None
        if outcome == "passed":
            stop = "passed"
        elif outcome == "refused":
            stop = "refused"
        elif outcome == "generation_failed":
            if error_category == "environment":
                stop = "environment"
            elif error_category not in RETRIED_CATEGORIES:
                stop = "not_retried"
        elif outcome == "verification_failed":
            criteria = _get(verification_report, "criteria") or []
            score = _get(verification_report, "mutation_score")
            threshold = _get(verification_report, "mutation_threshold")
            if any(_get(c, "failure_origin") == "environment" for c in criteria):
                stop = "environment"
            elif (not signature
                  and _get(verification_report, "mutation_error") is None
                  and _is_number(score) and _is_number(threshold)
                  and score < threshold):
                stop = "mutation"
            elif (signature and signature == prev_signature
                  and all(detail is not None for _, detail in signature)):
                stop = "repeated_failure"
        if stop is None and number == max_attempts:
            stop = "max_attempts"

        reauthored_now = []
        hashes = {}
        if outcome == "verification_failed":
            for c in _get(verification_report, "criteria") or []:
                if (_get(c, "kind") == "generated-test" and _get(c, "result") == "fail"
                        and _get(c, "failure_origin") == "implementation"):
                    cid = _get(c, "id")
                    hashes[cid] = _sha256(_test_file(repo_root, slug, cid))
            if stop is None:
                reauthored_now = sorted(
                    cid for cid, digest in hashes.items()
                    if digest is not None and prev_hashes.get(cid) == digest
                    and cid not in reauthored)
                for cid in reauthored_now:
                    _test_file(repo_root, slug, cid).unlink()
                    reauthored.add(cid)

        entry = {
            "number": number,
            "outcome": outcome,
            "retry_feedback": list(feedback),
            "error_category": error_category,
            "surface_ok": surface_ok,
            "overall": overall,
            "failed_requirements": failed,
            "transcript_sha256": _get(result, "transcript_sha256"),
            "reauthored_tests": reauthored_now,
        }
        attempts.append(entry)

        if outcome == "passed" and mode == "single":
            dep("generator").commit_cache(result, repo_root=repo_root)

        if on_attempt is not None:
            on_attempt(entry, result, verification_report)

        if stop is not None:
            stop_reason = stop
            passed = stop == "passed"
            break

        feedback = sorted(set(feedback) | set(failed))
        prev_signature = signature if outcome == "verification_failed" else None
        prev_hashes = hashes

    return AttemptLoopResult(
        passed=passed,
        stop_reason=stop_reason,
        attempts=attempts,
        generation_result=generation_result,
        verification_report=verification_report,
        surface_report=surface_report,
    )
