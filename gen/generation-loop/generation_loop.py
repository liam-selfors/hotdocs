"""Generation loop: bounded generate / surface-check / verify attempts."""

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

_JSON_REQUEST = ('Reply with JSON only, exactly '
                 '{"result": "pass" | "fail", "rationale": "..."}.')
_SCREENSHOT_LINE = ("Judge only what these screenshots show; they are the pages "
                    "the named criteria left open.")


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load(slug, repo_root):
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


def _test_file(repo_root, slug, criterion_id):
    name = "test_" + criterion_id.lower().replace("-", "_") + ".py"
    return Path(repo_root) / "verification" / slug / "generated-test" / name


def _unwrap_fence(text):
    m = re.match(r"^```[^\n]*\n(.*?)\n?```\s*$", text, re.S)
    if m:
        return m.group(1)
    return text


def _read_judgment(response):
    err = _get(response, "model_call_error")
    if err is not None:
        return {"result": "fail",
                "rationale": "judge unavailable: model_call_error "
                             f"{_get(err, 'category')}: {_get(err, 'message')}"}
    text = _unwrap_fence((_get(response, "text") or "").strip())
    try:
        data = json.loads(text)
    except ValueError:
        return {"result": "fail", "rationale": "judge unavailable: unparseable reply"}
    result = data.get("result") if isinstance(data, dict) else None
    if result not in ("pass", "fail"):
        return {"result": "fail",
                "rationale": f"judge unavailable: invalid result {result!r}"}
    return {"result": result, "rationale": data.get("rationale")}


def make_closures(model, seed, repo_root, llm_backend=None):
    repo_root = Path(repo_root)
    loaded = {}

    def _dep(slug):
        if slug not in loaded:
            loaded[slug] = _load(slug, repo_root)
        return loaded[slug]

    def test_author(bundle):
        return _dep("test-author").author_test(
            bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)

    def judge(bundle):
        slug = bundle["component_id"][len("comp-"):] \
            if bundle["component_id"].startswith("comp-") else bundle["component_id"]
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
                return {"result": "fail",
                        "rationale": "judge unavailable: no screenshots for "
                                     + ", ".join(ids)}
            prompt = (
                "You are judging whether a component meets one acceptance criterion.\n\n"
                f"## Criterion\n\n{criterion_text}\n\n"
                f"## Requirement\n\n{requirement_text}\n\n"
                f"{_SCREENSHOT_LINE}\n\n"
                f"{_JSON_REQUEST}\n"
            )
            response = _dep("llm-vision").complete_with_images(
                prompt, images, model, repo_root=repo_root)
            return _read_judgment(response)

        code_dir = repo_root / "gen" / slug
        parts = []
        for path in sorted(code_dir.rglob("*")):
            if "__pycache__" in path.relative_to(code_dir).parts or not path.is_file():
                continue
            rel = path.relative_to(code_dir).as_posix()
            content = path.read_text(encoding="utf-8", errors="replace")
            parts.append(f"### {rel}\n\n{content}\n")
        prompt = (
            "You are judging whether a component's code meets one acceptance criterion.\n\n"
            f"## Criterion\n\n{criterion_text}\n\n"
            f"## Requirement\n\n{requirement_text}\n\n"
            f"## Interface\n\n{bundle['interface']}\n\n"
            "## Code\n\n" + "\n".join(parts) + "\n"
            f"{_JSON_REQUEST}\n"
        )
        response = _dep("llm-endpoint").complete(prompt, model, backend=llm_backend)
        return _read_judgment(response)

    return (test_author, judge)


def _jsonable(obj):
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    return obj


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


def run_attempts(component_id, bundle, repo_root, model, *, mode="single",
                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    if mode not in ("single", "agentic") or max_attempts < 1:
        raise ValueError(f"invalid mode {mode!r} or max_attempts {max_attempts!r}")

    repo_root = Path(repo_root)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    modules = {}

    def _dep(dep_slug):
        if dep_slug not in modules:
            modules[dep_slug] = _load(dep_slug, repo_root)
        return modules[dep_slug]

    test_author, judge = make_closures(model, seed, repo_root, llm_backend)

    feedback = sorted(set(retry_feedback or []))
    attempts = []
    gen_result = None
    ver_report = None
    surf_report = None
    passed = False
    stop_reason = None
    prev_hashes = {}
    reauthored = set()

    for number in range(1, max_attempts + 1):
        feedback_arg = list(feedback) or None
        if mode == "single":
            gen_result = _dep("generator").generate(
                bundle, model, feedback_arg, repo_root=repo_root, llm_backend=llm_backend)
        else:
            gen_result = _dep("agentic-generator").generate_agentic(
                bundle, model, feedback_arg, repo_root=repo_root,
                allow_unisolated_exec=allow_unisolated_exec)
        ver_report = None
        surf_report = None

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
        hashes = {}

        if _get(gen_result, "refused") is not None:
            entry["outcome"] = "refused"
            stop_reason = "refused"
        elif not (_get(gen_result, "files") or {}):
            category = _get(_get(gen_result, "model_call_error"), "category")
            entry["outcome"] = "generation_failed"
            entry["error_category"] = category
            if category == "environment":
                stop_reason = "environment"
            elif category not in RETRIED_CATEGORIES:
                stop_reason = "not_retried"
        else:
            surf_report = _dep("surface-checker").check_surface(component_id, repo_root)
            if not _get(surf_report, "ok"):
                entry["outcome"] = "surface_failed"
                entry["surface_ok"] = False
            else:
                entry["surface_ok"] = True
                ver_report = _dep("verifier-orchestrator").verify(
                    component_id, repo_root, judge=judge, test_author=test_author)
                overall = _get(ver_report, "overall")
                entry["overall"] = overall
                criteria = _get(ver_report, "criteria") or []
                entry["failed_requirements"] = sorted({
                    _get(c, "covers") for c in criteria
                    if _get(c, "result") == "fail"
                    and _get(c, "failure_origin") not in ("test", "environment")
                })
                if overall == "pass":
                    entry["outcome"] = "passed"
                    passed = True
                    stop_reason = "passed"
                else:
                    entry["outcome"] = "verification_failed"
                    if any(_get(c, "failure_origin") == "environment" for c in criteria):
                        stop_reason = "environment"
                    for c in criteria:
                        if (_get(c, "kind") == "generated-test"
                                and _get(c, "result") == "fail"
                                and _get(c, "failure_origin") == "implementation"):
                            path = _test_file(repo_root, slug, _get(c, "id"))
                            if path.is_file():
                                hashes[_get(c, "id")] = hashlib.sha256(
                                    path.read_bytes()).hexdigest()
                    if stop_reason is None and number < max_attempts:
                        deleted = []
                        for cid, digest in hashes.items():
                            if prev_hashes.get(cid) == digest and cid not in reauthored:
                                _test_file(repo_root, slug, cid).unlink()
                                reauthored.add(cid)
                                deleted.append(cid)
                        entry["reauthored_tests"] = sorted(deleted)

        prev_hashes = hashes
        feedback = sorted(set(feedback) | set(entry["failed_requirements"]))
        attempts.append(entry)

        if on_attempt is not None:
            on_attempt(entry, gen_result, ver_report)

        if passed and mode == "single":
            _dep("generator").commit_cache(gen_result, repo_root=repo_root)

        if stop_reason is not None:
            break

    if stop_reason is None:
        stop_reason = "max_attempts"

    return AttemptLoopResult(
        passed=passed,
        stop_reason=stop_reason,
        attempts=attempts,
        generation_result=gen_result,
        verification_report=ver_report,
        surface_report=surf_report,
    )
