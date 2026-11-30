"""Capability Scenario Verifier.

Runs the capability scenarios of every product capability whose
``realizes``-set intersects a blast radius, against the real assembled
``gen/`` output, and checks/writes per-capability provenance.
"""

import hashlib
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path, PurePosixPath

GATE_VERSION = "capability_scenario_verifier@3.0.0"

_TIMEOUT_SECONDS = 120


class UnknownCapabilityError(ValueError):
    pass


class ModelRequiredError(ValueError):
    pass


class _ScenarioFail(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


# ---------------------------------------------------------------------------
# Generic helpers


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _call(obj, name, *args):
    return _get(obj, name)(*args)


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_path(path, name, search=None):
    spec = importlib.util.spec_from_file_location(
        name, str(path), submodule_search_locations=search
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dep(repo_root, rel_dir, module_name):
    base = Path(repo_root) / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    flat = base / f"{module_name}.py"
    if flat.is_file():
        return _load_path(flat, module_name)
    package = base / module_name
    return _load_path(package / "__init__.py", module_name, [str(package)])


def _frontmatter(text):
    lines = text.splitlines()
    fm = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                fm[key.strip()] = value.strip()
    return fm


def _list_value(value):
    inner = value.partition("[")[2].partition("]")[0]
    return [item.strip() for item in inner.split(",") if item.strip()]


def _fence_body(lines):
    fences = [i for i, line in enumerate(lines) if line.startswith("```")]
    if not fences:
        return None
    end = (fences[1:] + [len(lines)])[0]
    return lines[fences[0] + 1:end]


def _test_name(scenario_id):
    return "test_" + scenario_id.lower().replace("-", "_") + ".py"


def _code_files(code_dir, skip=(".provenance.json",)):
    files = []
    for dirpath, dirnames, filenames in os.walk(str(code_dir)):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            path = Path(dirpath) / name
            if name not in skip and path.is_file():
                files.append((path.relative_to(code_dir).as_posix(), path))
    return sorted(files)


# ---------------------------------------------------------------------------
# Corpus reading


def _products(repo_root):
    products = {}
    for path in sorted((repo_root / "specs" / "product").glob("*.md")):
        fm = _frontmatter(path.read_text(encoding="utf-8"))
        products[fm.get("id")] = path
    return products


def _components(repo_root):
    components = []
    for path in sorted((repo_root / "specs" / "components").glob("*/component.md")):
        fm = _frontmatter(path.read_text(encoding="utf-8"))
        slug = path.parent.name
        sealed = fm.get("sealed") == "true"
        code_dir = repo_root / fm.get("source_path", "") if sealed else repo_root / "gen" / slug
        components.append(
            {
                "id": fm.get("id"),
                "slug": slug,
                "realizes": _list_value(fm.get("realizes", "")),
                "code_dir": code_dir,
            }
        )
    return sorted(components, key=lambda c: c["id"])


def _realizing(capability_id, components):
    return [c for c in components if capability_id in c["realizes"]]


def _parse_scenarios(product, repo_root):
    lines = product.read_text(encoding="utf-8").splitlines()
    sections = []
    current = None
    in_fence = False
    for line in lines:
        if not in_fence and line.startswith("#"):
            current = [] if line.startswith("### CS-") else None
            if current is not None:
                sections.append((line[4:].split()[0], current))
            continue
        if line.startswith("```"):
            in_fence = not in_fence
        if current is not None:
            current.append(line)
    rel_file = product.relative_to(repo_root).as_posix()
    scenarios = []
    for scenario_id, body in sections:
        fields = {}
        for line in body:
            key, sep, value = line.strip().partition(":")
            if sep and key in ("Covers", "Kind") and key not in fields:
                fields[key] = value.strip()
        gherkin = _fence_body(body) or []
        scenarios.append(
            {
                "id": scenario_id,
                "covers": fields.get("Covers", ""),
                "kind": fields.get("Kind", ""),
                "gherkin": "\n".join(gherkin),
                "file": rel_file,
            }
        )
    return scenarios


# ---------------------------------------------------------------------------
# Test execution


def _kill_tree(pid):
    try:
        listing = subprocess.run(
            ["ps", "-eo", "pid=,ppid="], capture_output=True, text=True
        ).stdout
    except OSError:
        listing = ""
    children = {}
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) == 2:
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    stack = [pid]
    descendants = []
    while stack:
        for child in children.get(stack.pop(), []):
            descendants.append(child)
            stack.append(child)
    for proc_id in descendants:
        try:
            os.kill(proc_id, signal.SIGKILL)
        except OSError:
            pass


def _run_pytest(cmd, cwd, env):
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
        )
    except OSError as exc:
        return "fail", {"reason": f"failed to start: {exc}"}
    try:
        out, _ = proc.communicate(timeout=_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
        proc.kill()
        proc.communicate()
        return "fail", {"reason": "timed out"}
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    if proc.returncode == 0 and re.search(r"\b\d+ passed\b", last):
        return "pass", {}
    return "fail", {"reason": last or f"exit code {proc.returncode}"}


class _LazyEnv:
    def __init__(self, capability_id, repo_root):
        self.capability_id = capability_id
        self.repo_root = repo_root
        self.env = None
        self.loaded = False

    def get(self):
        if not self.loaded:
            run_environment = _load_dep(self.repo_root, "gen/run-environment", "run_environment")
            self.env = run_environment.prepare_capability(self.capability_id, self.repo_root)
            self.loaded = True
        return self.env

    def close(self):
        if self.loaded:
            _call(self.env, "close")


class _Ctx:
    def __init__(self, capability_id, repo_root, realizing, judge, test_author):
        self.capability_id = capability_id
        self.repo_root = repo_root
        self.code_dirs = [str(c["code_dir"]) for c in realizing]
        self.judge = judge
        self.test_author = test_author
        self.env = _LazyEnv(capability_id, repo_root)

    def execute(self, rel_path, content):
        env = self.env.get()
        if not _get(env, "ok"):
            return "fail", {"reason": str(_get(env, "failure_message"))}
        target = self.repo_root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        cmd = [
            str(_get(env, "interpreter")),
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            *_call(env, "pytest_args"),
            rel_path,
        ]
        environ = dict(os.environ)
        environ.update(_call(env, "env_for", self.repo_root))
        environ["PYTHONPATH"] = os.pathsep.join(
            self.code_dirs + [str(_get(env, "plugin_dir"))]
        )
        return _run_pytest(cmd, self.repo_root, environ)


# ---------------------------------------------------------------------------
# Dispatch


def _dispatch_compiled(scenario, bundle, ctx):
    compiler = _load_dep(ctx.repo_root, "pipeline/criterion-compiler", "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id=scenario["id"],
        covers=scenario["covers"],
        kind=scenario["kind"],
        gherkin=scenario["gherkin"],
        file=scenario["file"],
    )
    outcome = compiler.compile_criterion(parsed, surface=None)
    if _get(outcome, "status") == "error":
        return "fail", {"reason": str(_get(outcome, "message"))}
    rel_path = f"verification/capabilities/{ctx.capability_id}/compiled/{_test_name(scenario['id'])}"
    return ctx.execute(rel_path, _get(outcome, "source"))


def _dispatch_generated(scenario, bundle, ctx):
    if ctx.test_author is None:
        return "fail", {"reason": "no test_author"}
    try:
        outcome = ctx.test_author(bundle)
    except _ScenarioFail as exc:
        return "fail", {"reason": exc.reason}
    error = _get(outcome, "model_call_error")
    if error:
        return "fail", {"reason": f"{_get(error, 'category')}: {_get(error, 'message')}"}
    file_info = _get(outcome, "file")
    if not file_info:
        return "fail", {"reason": "no file"}
    path = str(_get(file_info, "path"))
    parts = PurePosixPath(path)
    if parts.is_absolute() or parts.parts[:1] != ("verification",) or ".." in parts.parts:
        return "fail", {"reason": f"rejected path: {path}"}
    return ctx.execute(path, _get(file_info, "content"))


def _dispatch_judge(scenario, bundle, ctx):
    if ctx.judge is None:
        return "skipped", {}
    outcome = ctx.judge(bundle)
    if isinstance(outcome, str):
        result, rationale = outcome, None
    else:
        result = _get(outcome, "result", _get(outcome, "verdict"))
        rationale = _get(outcome, "rationale")
    result = result if result in ("pass", "fail", "skipped") else "fail"
    return result, {"rationale": rationale}


_DISPATCH = {
    "compiled": _dispatch_compiled,
    "generated-test": _dispatch_generated,
    "llm-judge": _dispatch_judge,
}


def _overall(entries):
    results = [e["result"] for e in entries]
    if not results or "fail" in results:
        return "fail"
    if all(r == "skipped" for r in results):
        return "skipped"
    return "pass"


def _run_capability(capability_id, repo_root, product, realizing, judge, test_author):
    scenarios = _parse_scenarios(product, repo_root) if product else []
    ctx = _Ctx(capability_id, repo_root, realizing, judge, test_author)
    entries = []
    try:
        for scenario in scenarios:
            bundle = {
                "capability_id": capability_id,
                "scenario_id": scenario["id"],
                "covers": scenario["covers"],
                "kind": scenario["kind"],
                "gherkin": scenario["gherkin"],
                "file": scenario["file"],
            }
            result, extra = _DISPATCH[scenario["kind"]](scenario, bundle, ctx)
            entry = {"id": scenario["id"], "kind": scenario["kind"], "result": result}
            entry.update(extra)
            entries.append(entry)
    finally:
        ctx.env.close()
    return {"overall": _overall(entries), "scenarios": entries}


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root)
    components = _components(repo_root)
    products = _products(repo_root)
    blast = set(blast_radius)
    capability_ids = sorted(
        {cap for c in components if c["id"] in blast for cap in c["realizes"]}
    )
    report = {}
    for capability_id in capability_ids:
        report[capability_id] = _run_capability(
            capability_id,
            repo_root,
            products.get(capability_id),
            _realizing(capability_id, components),
            judge,
            test_author,
        )
    return report


# ---------------------------------------------------------------------------
# Provenance


def _versions(capability_id, repo_root):
    run_environment = _load_dep(repo_root, "gen/run-environment", "run_environment")
    env = run_environment.prepare_capability(capability_id, repo_root)
    versions = {
        "python": _get(a, "versions") or {}
        for a in _get(env, "assets")
        if _get(a, "kind") == "python"
    }
    for driver in _get(env, "drivers"):
        versions[_get(driver, "name")] = _get(driver, "versions") or {}
    _call(env, "close")
    return versions


def _content_hash(capability_id, repo_root, product, realizing):
    digest = hashlib.sha256()
    digest.update(product.read_bytes() + b"\0")
    for component in realizing:
        digest.update(component["id"].encode("utf-8") + b"\0")
        for rel_path, path in _code_files(component["code_dir"]):
            digest.update(rel_path.encode("utf-8") + b"\0")
            digest.update(path.read_bytes() + b"\0")
    lock = repo_root / "environments" / "python" / "requirements.lock"
    if lock.is_file():
        digest.update(lock.read_bytes() + b"\0")
    versions = _versions(capability_id, repo_root)
    digest.update(
        json.dumps(versions, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\0"
    )
    return "sha256:" + digest.hexdigest()


def _record_path(capability_id, repo_root):
    return repo_root / "verification" / "capabilities" / capability_id / ".provenance.json"


def _check(capability_id, repo_root):
    products = _products(repo_root)
    if capability_id not in products:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    product = products[capability_id]
    realizing = _realizing(capability_id, _components(repo_root))
    content_hash = _content_hash(capability_id, repo_root, product, realizing)
    try:
        record = json.loads(_record_path(capability_id, repo_root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        record = None
    hit = (
        isinstance(record, dict)
        and record.get("gate_version") == GATE_VERSION
        and record.get("content_hash") == content_hash
    )
    result = {
        "hit": hit,
        "capability_scenario_report": record.get("capability_scenario_report") if hit else None,
    }
    return result, content_hash, product, realizing


def check_capability_provenance(capability_id, repo_root):
    return _check(capability_id, Path(repo_root))[0]


# ---------------------------------------------------------------------------
# Built callables


def _interface_text(repo_root, realizing):
    parts = []
    for component in realizing:
        parts.append(f"## {component['id']}")
        interface_dir = repo_root / "specs" / "components" / component["slug"] / "interface"
        for path in sorted(interface_dir.rglob("*.md"), key=lambda p: p.relative_to(interface_dir).as_posix()):
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _testing_text(repo_root, product):
    fm = _frontmatter(product.read_text(encoding="utf-8"))
    pieces = []
    for name in sorted(_list_value(fm.get("drivers", ""))):
        module_name = "driver_" + name.replace("-", "_")
        rel = Path("gen") / f"driver-{name}" / f"{module_name}.py"
        candidates = [p for p in (repo_root / rel, _tool_root() / rel) if p.is_file()]
        if not candidates:
            raise _ScenarioFail(f"unknown test driver: {name}")
        adapter = _load_path(candidates[0], module_name)
        guidance = _get(adapter.guidance(), "test_author")
        pieces.append("\n## Test driver: " + name + "\n\n" + guidance.strip())
    return "".join(pieces)


def _make_test_author(capability_id, repo_root, product, realizing, model, seed, llm_backend):
    def author(bundle):
        glossary = repo_root / "specs" / "glossary.md"
        criterion_bundle = {
            "component_id": f"capabilities/{capability_id}",
            "criterion_id": bundle["scenario_id"],
            "covers": bundle["covers"],
            "criterion_text": bundle["gherkin"],
            "requirement_text": product.read_text(encoding="utf-8"),
            "interface": _interface_text(repo_root, realizing),
            "glossary": glossary.read_text(encoding="utf-8") if glossary.is_file() else "",
            "dependency_interfaces": {},
            "module_names": [c["slug"].replace("-", "_") for c in realizing],
            "testing": _testing_text(repo_root, product),
        }
        keyed = {
            k: criterion_bundle[k]
            for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
        }
        hex_digest = hashlib.sha256(
            json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        rel_path = (
            f"verification/capabilities/{capability_id}/generated-test/"
            f"{_test_name(bundle['scenario_id'])}"
        )
        committed = repo_root / rel_path
        header = f"# hotdocs-criterion: sha256:{hex_digest}"
        if committed.is_file() and committed.read_text(encoding="utf-8").split("\n", 1)[0] == header:
            return {
                "model_call_error": None,
                "file": {"path": rel_path, "content": committed.read_text(encoding="utf-8")},
            }
        test_author_module = _load_dep(repo_root, "gen/test-author", "test_author")
        return test_author_module.author_test(
            criterion_bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend
        )

    return author


def _judge_reply_body(text):
    lines = text.splitlines()
    fenced = _fence_body(lines)
    return text.strip() if fenced is None else "\n".join(fenced)


def _make_judge(capability_id, repo_root, realizing, model, llm_backend):
    def judge(bundle):
        sources = []
        for component in realizing:
            sources.append(f"## Component {component['id']}")
            for rel_path, path in _code_files(component["code_dir"], skip=()):
                sources.append(f"### File: {rel_path}")
                sources.append(path.read_bytes().decode("utf-8", errors="replace"))
        prompt = "\n".join(
            [
                "You are judging whether a product capability scenario holds for the "
                "implementation below.",
                "",
                f"Capability: {capability_id}",
                f"Scenario: {bundle['scenario_id']}",
                f"Covers: {bundle['covers']}",
                "",
                "Scenario (Gherkin):",
                bundle["gherkin"],
                "",
                "Implementation (full source of every realizing component):",
                *sources,
                "",
                'Reply with JSON only: {"result": "pass" | "fail", "rationale": "..."}',
            ]
        )
        llm_endpoint = _load_dep(repo_root, "gen/llm-endpoint", "llm_endpoint")
        response = llm_endpoint.complete(prompt, model, backend=llm_backend)
        error = _get(response, "model_call_error")
        if error:
            return {
                "result": "fail",
                "rationale": f"judge unavailable: {_get(error, 'category')}: {_get(error, 'message')}",
            }
        try:
            data = json.loads(_judge_reply_body(_get(response, "text") or ""))
            result = data["result"]
            rationale = data.get("rationale", "")
        except (ValueError, TypeError, KeyError, AttributeError):
            return {"result": "fail", "rationale": "judge unavailable: unparseable reply"}
        if result not in ("pass", "fail"):
            return {"result": "fail", "rationale": f"judge unavailable: invalid result {result!r}"}
        return {"result": result, "rationale": rationale}

    return judge


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):
    repo_root = Path(repo_root)
    result, content_hash, product, realizing = _check(capability_id, repo_root)
    if result["hit"]:
        return result
    if model is None:
        raise ModelRequiredError("a model is required to run capability scenarios on a miss")
    test_author = _make_test_author(
        capability_id, repo_root, product, realizing, model, seed, llm_backend
    )
    judge = _make_judge(capability_id, repo_root, realizing, model, llm_backend)
    report = {
        capability_id: _run_capability(
            capability_id, repo_root, product, realizing, judge, test_author
        )
    }
    record = {
        "capability_id": capability_id,
        "gate_version": GATE_VERSION,
        "content_hash": content_hash,
        "realizing_components": sorted(c["id"] for c in realizing),
        "capability_scenario_report": report,
        "model": model,
        "seed": seed,
    }
    record_path = _record_path(capability_id, repo_root)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return {"hit": False, "capability_scenario_report": report}
