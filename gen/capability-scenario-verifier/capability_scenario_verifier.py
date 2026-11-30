"""Capability Scenario Verifier.

Runs the capability scenarios of every product capability whose realizing
set intersects a blast radius, against the real assembled ``gen/`` output,
and checks/writes per-capability provenance records.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path, PurePosixPath

GATE_VERSION = "capability_scenario_verifier@4.0.0"

_TIMEOUT_SECONDS = 120


class UnknownCapabilityError(ValueError):
    """No specs/product/*.md has the given capability id."""


class ModelRequiredError(ValueError):
    """A provenance miss needs a model to run the scenarios."""


class _ScenarioFail(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


# --------------------------------------------------------------------------
# Generic helpers
# --------------------------------------------------------------------------

def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_path(name, file, search=None):
    spec = importlib.util.spec_from_file_location(
        name, str(file), submodule_search_locations=search
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class _Deps:
    def __init__(self, repo_root):
        self.repo_root = repo_root
        self._cache = {}

    def get(self, rel_dir, name):
        if name not in self._cache:
            base = self.repo_root / rel_dir
            if not base.is_dir():
                base = _tool_root() / rel_dir
            flat = base / f"{name}.py"
            if flat.is_file():
                self._cache[name] = _load_path(name, flat)
            else:
                pkg = base / name
                self._cache[name] = _load_path(name, pkg / "__init__.py", [str(pkg)])
        return self._cache[name]


def _frontmatter(text):
    out = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            out.setdefault(key.strip(), value.strip())
    return out


def _list(value):
    inner = value[value.find("[") + 1:value.find("]")]
    return [item.strip() for item in inner.split(",") if item.strip()]


def _test_name(scenario_id):
    return "test_" + scenario_id.lower().replace("-", "_") + ".py"


def _mce_text(mce):
    return f"{_get(mce, 'category')}: {_get(mce, 'message')}"


def _fail(reason, environment=False):
    entry = {"result": "fail", "reason": reason}
    if environment:
        entry["environment"] = True
    return entry


def _write(repo_root, rel, content):
    target = repo_root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _code_files(code_dir, skip_names=()):
    files = []
    for path in code_dir.rglob("*"):
        rel = path.relative_to(code_dir)
        if path.is_file() and "__pycache__" not in rel.parts and path.name not in skip_names:
            files.append((rel.as_posix(), path))
    return sorted(files)


# --------------------------------------------------------------------------
# Corpus reading
# --------------------------------------------------------------------------

def _components(repo_root):
    comps = []
    for md in sorted((repo_root / "specs" / "components").glob("*/component.md")):
        fm = _frontmatter(md.read_text(encoding="utf-8"))
        slug = md.parent.name
        if fm.get("sealed") == "true":
            code_dir = repo_root / fm.get("source_path", "")
        else:
            code_dir = repo_root / "gen" / slug
        comps.append({
            "id": fm.get("id", ""),
            "slug": slug,
            "realizes": _list(fm.get("realizes", "")),
            "code_dir": code_dir,
        })
    return sorted(comps, key=lambda c: c["id"])


def _realizing(comps, capability_id):
    return [c for c in comps if capability_id in c["realizes"]]


def _find_capability(repo_root, capability_id):
    for md in sorted((repo_root / "specs" / "product").glob("*.md")):
        if _frontmatter(md.read_text(encoding="utf-8")).get("id") == capability_id:
            return md
    return None


def _scenarios(text):
    scenarios = []
    current = None
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if in_fence:
            if stripped.startswith("```"):
                in_fence = False
            else:
                current["gherkin"].append(line)
        elif stripped.startswith("### CS-"):
            current = {"id": stripped[4:].strip(), "covers": "", "kind": "", "gherkin": []}
            scenarios.append(current)
        elif current is not None:
            if stripped.startswith("```"):
                in_fence = True
            elif stripped.startswith("Covers:"):
                current["covers"] = stripped[len("Covers:"):].strip()
            elif stripped.startswith("Kind:"):
                current["kind"] = stripped[len("Kind:"):].strip()
    for sc in scenarios:
        sc["gherkin"] = "\n".join(sc["gherkin"])
    return scenarios


# --------------------------------------------------------------------------
# Test running
# --------------------------------------------------------------------------

def _kill_tree(pid):
    listing = subprocess.run(
        ["ps", "-eo", "pid=,ppid="], capture_output=True, text=True
    ).stdout
    children = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) == 2:
            children.setdefault(int(fields[1]), []).append(int(fields[0]))
    found = []
    stack = [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    for proc_id in found:
        try:
            os.kill(proc_id, signal.SIGKILL)
        except OSError:
            pass


def _run_pytest(cmd, cwd, env):
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(cwd), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
    except OSError as exc:
        return _fail(f"failed to start: {exc}")
    try:
        stdout, _ = proc.communicate(timeout=_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
        proc.kill()
        proc.communicate()
        return _fail("timed out", environment=True)
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    if proc.returncode == 0 and re.search(r"\b\d+ passed", last):
        return {"result": "pass"}
    return _fail(last or f"pytest exited with code {proc.returncode}")


def _run_capability(capability_id, repo_root, realizing, product_path, judge, test_author, deps):
    if product_path is None:
        scenarios = []
        rel_file = ""
    else:
        scenarios = _scenarios(product_path.read_text(encoding="utf-8"))
        rel_file = product_path.relative_to(repo_root).as_posix()

    state = {}

    def run_test(rel_path):
        if "env" not in state:
            run_env = deps.get("gen/run-environment", "run_environment")
            state["env"] = run_env.prepare_capability(capability_id, repo_root)
        env = state["env"]
        if not _get(env, "ok"):
            return _fail(str(_get(env, "failure_message")), environment=True)
        cmd = [
            str(_get(env, "interpreter")), "-m", "pytest", "-q", "-p", "no:cacheprovider",
            *_get(env, "pytest_args")(), str(rel_path),
        ]
        proc_env = dict(os.environ)
        proc_env.update(_get(env, "env_for")(repo_root))
        proc_env["PYTHONPATH"] = os.pathsep.join(
            [str(c["code_dir"]) for c in realizing] + [str(_get(env, "plugin_dir"))]
        )
        return _run_pytest(cmd, repo_root, proc_env)

    def bundle(sc):
        return {
            "capability_id": capability_id,
            "scenario_id": sc["id"],
            "covers": sc["covers"],
            "kind": sc["kind"],
            "gherkin": sc["gherkin"],
            "file": rel_file,
        }

    def compiled(sc):
        cc = deps.get("pipeline/criterion-compiler", "criterion_compiler")
        parsed = cc.ParsedCriterion(
            criterion_id=sc["id"], covers=sc["covers"], kind=sc["kind"],
            gherkin=sc["gherkin"], file=rel_file,
        )
        res = cc.compile_criterion(parsed, surface=None)
        if _get(res, "status") == "error":
            return _fail(_get(res, "message"))
        rel = f"verification/capabilities/{capability_id}/compiled/{_test_name(sc['id'])}"
        _write(repo_root, rel, _get(res, "source"))
        return run_test(rel)

    def generated(sc):
        if test_author is None:
            return _fail("no test_author supplied")
        try:
            outcome = test_author(bundle(sc))
        except _ScenarioFail as exc:
            return _fail(exc.reason)
        mce = _get(outcome, "model_call_error")
        if mce:
            return _fail(_mce_text(mce), environment=True)
        file = _get(outcome, "file")
        if not file:
            return _fail("test_author returned no file")
        path = str(_get(file, "path"))
        parts = PurePosixPath(path).parts
        if parts[:1] != ("verification",) or ".." in parts:
            return _fail(path)
        _write(repo_root, path, _get(file, "content"))
        return run_test(path)

    def llm(sc):
        if judge is None:
            return {"result": "skipped"}
        outcome = judge(bundle(sc))
        if not isinstance(outcome, dict):
            return {"result": outcome, "rationale": None}
        entry = {
            "result": outcome.get("result", outcome.get("verdict")),
            "rationale": outcome.get("rationale"),
        }
        if outcome.get("environment"):
            entry["environment"] = True
        return entry

    dispatch = {"compiled": compiled, "generated-test": generated, "llm-judge": llm}
    entries = []
    try:
        for sc in scenarios:
            partial = dispatch[sc["kind"]](sc)
            entries.append({"id": sc["id"], "kind": sc["kind"], **partial})
    finally:
        if "env" in state:
            _get(state["env"], "close")()

    results = [e["result"] for e in entries]
    if "fail" in results or not results:
        overall = "fail"
    elif all(r == "skipped" for r in results):
        overall = "skipped"
    else:
        overall = "pass"
    return {"overall": overall, "scenarios": entries}


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root)
    deps = _Deps(repo_root)
    comps = _components(repo_root)
    wanted = set(blast_radius)
    caps = sorted({cap for c in comps if c["id"] in wanted for cap in c["realizes"]})
    return {
        cap: _run_capability(
            cap, repo_root, _realizing(comps, cap), _find_capability(repo_root, cap),
            judge, test_author, deps,
        )
        for cap in caps
    }


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------

def _record_path(repo_root, capability_id):
    return repo_root / "verification" / "capabilities" / capability_id / ".provenance.json"


def _content_hash(capability_id, repo_root, product_path, realizing, deps):
    digest = hashlib.sha256()

    def field(data):
        digest.update(data)
        digest.update(b"\0")

    field(product_path.read_bytes())
    for comp in realizing:
        field(comp["id"].encode("utf-8"))
        for rel, path in _code_files(comp["code_dir"], (".provenance.json",)):
            field(rel.encode("utf-8"))
            field(path.read_bytes())
    lock = repo_root / "environments" / "python" / "requirements.lock"
    if lock.is_file():
        field(lock.read_bytes())
    run_env = deps.get("gen/run-environment", "run_environment")
    env = run_env.prepare_capability(capability_id, repo_root)
    try:
        versions = {}
        for asset in _get(env, "assets"):
            if _get(asset, "kind") == "python":
                versions["python"] = _get(asset, "versions") or {}
        for driver in _get(env, "drivers"):
            versions[_get(driver, "name")] = _get(driver, "versions") or {}
    finally:
        _get(env, "close")()
    field(json.dumps(versions, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return "sha256:" + digest.hexdigest()


def _has_environment(report):
    return any(
        s.get("environment")
        for entry in report.values()
        for s in entry.get("scenarios", [])
    )


def _check(capability_id, repo_root, deps):
    product = _find_capability(repo_root, capability_id)
    if product is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    realizing = _realizing(_components(repo_root), capability_id)
    try:
        record = json.loads(_record_path(repo_root, capability_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        record = None
    current = None
    hit = False
    if (
        isinstance(record, dict)
        and record.get("gate_version") == GATE_VERSION
        and not _has_environment(record.get("capability_scenario_report", {}))
    ):
        current = _content_hash(capability_id, repo_root, product, realizing, deps)
        hit = record.get("content_hash") == current
    report = record.get("capability_scenario_report") if hit else None
    return {"hit": hit, "capability_scenario_report": report}, product, realizing, current


def check_capability_provenance(capability_id, repo_root):
    repo_root = Path(repo_root)
    return _check(capability_id, repo_root, _Deps(repo_root))[0]


# --------------------------------------------------------------------------
# Built-in callables
# --------------------------------------------------------------------------

def _interface_text(repo_root, realizing):
    parts = []
    for comp in realizing:
        parts.append(f"## {comp['id']}")
        idir = repo_root / "specs" / "components" / comp["slug"] / "interface"
        for md in sorted(idir.rglob("*.md"), key=lambda p: p.relative_to(idir).as_posix()):
            parts.append(md.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _testing_text(repo_root, product_text):
    pieces = []
    for name in sorted(_list(_frontmatter(product_text).get("drivers", ""))):
        module_name = "driver_" + name.replace("-", "_")
        rel = Path("gen") / f"driver-{name}" / f"{module_name}.py"
        adapter = repo_root / rel
        if not adapter.is_file():
            adapter = _tool_root() / rel
            if not adapter.is_file():
                raise _ScenarioFail(f"unknown test driver: {name}")
        module = _load_path(module_name, adapter)
        guidance = _get(module.guidance(), "test_author")
        pieces.append("\n## Test driver: " + name + "\n\n" + guidance.strip())
    return "".join(pieces)


def _make_test_author(capability_id, repo_root, product_text, realizing, model, seed, llm_backend, deps):
    def author(bundle):
        scenario_id = bundle["scenario_id"]
        glossary_path = repo_root / "specs" / "glossary.md"
        criterion_bundle = {
            "component_id": f"capabilities/{capability_id}",
            "criterion_id": scenario_id,
            "covers": bundle["covers"],
            "criterion_text": bundle["gherkin"],
            "requirement_text": product_text,
            "interface": _interface_text(repo_root, realizing),
            "glossary": glossary_path.read_text(encoding="utf-8") if glossary_path.is_file() else "",
            "dependency_interfaces": {},
            "module_names": [c["slug"].replace("-", "_") for c in realizing],
            "testing": _testing_text(repo_root, product_text),
        }
        key = json.dumps(
            {k: criterion_bundle[k] for k in
             ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
            sort_keys=True, ensure_ascii=False, separators=(",", ":"),
        )
        header = "# hotdocs-criterion: sha256:" + hashlib.sha256(key.encode("utf-8")).hexdigest()
        rel = f"verification/capabilities/{capability_id}/generated-test/{_test_name(scenario_id)}"
        committed = repo_root / rel
        if committed.is_file():
            content = committed.read_text(encoding="utf-8")
            if content.partition("\n")[0] == header:
                return {"model_call_error": None, "file": {"path": rel, "content": content}}
        module = deps.get("gen/test-author", "test_author")
        return module.author_test(
            criterion_bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend
        )

    return author


def _reply_json(text):
    text = text.strip()
    lines = text.splitlines()
    fences = [i for i, line in enumerate(lines) if line.startswith("```")]
    if fences:
        end = (fences[1:] + [len(lines)])[0]
        return "\n".join(lines[fences[0] + 1:end])
    return text


def _judge_prompt(bundle, realizing):
    parts = [
        "You are judging whether a software system satisfies a capability scenario.",
        "",
        f"Capability: {bundle['capability_id']}",
        f"Scenario: {bundle['scenario_id']}",
        f"Covers: {bundle['covers']}",
        "",
        "Scenario (Gherkin):",
        bundle["gherkin"],
        "",
        "Code of the components realizing this capability:",
    ]
    for comp in realizing:
        for rel, path in _code_files(comp["code_dir"]):
            parts.append(f"### {comp['id']}: {rel}")
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    parts.append("")
    parts.append(
        'Reply with JSON only: {"result": "pass" | "fail", "rationale": "..."}'
    )
    return "\n".join(parts)


def _judge_unavailable(reason):
    return {"result": "fail", "rationale": f"judge unavailable: {reason}"}


def _make_judge(realizing, model, llm_backend, deps):
    def judge(bundle):
        prompt = _judge_prompt(bundle, realizing)
        endpoint = deps.get("gen/llm-endpoint", "llm_endpoint")
        response = endpoint.complete(prompt, model, backend=llm_backend)
        mce = _get(response, "model_call_error")
        if mce:
            outcome = _judge_unavailable(_mce_text(mce))
            outcome["environment"] = True
            return outcome
        try:
            parsed = json.loads(_reply_json(_get(response, "text")))
        except ValueError:
            return _judge_unavailable("unparseable reply")
        result = parsed.get("result") if isinstance(parsed, dict) else None
        if result not in ("pass", "fail"):
            return _judge_unavailable(f"invalid result {result!r}")
        return {"result": result, "rationale": parsed.get("rationale")}

    return judge


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):
    repo_root = Path(repo_root)
    deps = _Deps(repo_root)
    result, product, realizing, current = _check(capability_id, repo_root, deps)
    if result["hit"]:
        return result
    if model is None:
        raise ModelRequiredError(
            f"capability {capability_id} needs a fresh run, which requires a model"
        )
    if current is None:
        current = _content_hash(capability_id, repo_root, product, realizing, deps)
    product_text = product.read_text(encoding="utf-8")
    author = _make_test_author(
        capability_id, repo_root, product_text, realizing, model, seed, llm_backend, deps
    )
    judge = _make_judge(realizing, model, llm_backend, deps)
    entry = _run_capability(capability_id, repo_root, realizing, product, judge, author, deps)
    report = {capability_id: entry}
    record = {
        "capability_id": capability_id,
        "gate_version": GATE_VERSION,
        "content_hash": current,
        "realizing_components": sorted(c["id"] for c in realizing),
        "capability_scenario_report": report,
        "model": model,
        "seed": seed,
    }
    path = _record_path(repo_root, capability_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return {"hit": False, "capability_scenario_report": report}
