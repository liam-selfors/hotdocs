"""Capability scenario verifier (comp-capability-scenario-verifier).

Runs the capability scenarios of every product capability whose
`realizes`-set intersects a blast radius, against the real assembled
`gen/` output, and keeps a per-capability provenance record.
"""

import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

GATE_VERSION = "capability_scenario_verifier@5.0.0"

_TIMEOUT_SECONDS = 120

_DEP_DIRS = {
    "criterion_compiler": "pipeline/criterion-compiler",
    "test_author": "gen/test-author",
    "llm_endpoint": "gen/llm-endpoint",
    "run_environment": "gen/run-environment",
}

_MISSING = object()


class UnknownCapabilityError(ValueError):
    """No specs/product/*.md has this capability id."""


class ModelRequiredError(ValueError):
    """A fresh run was needed but no model was given."""


class _ScenarioFail(Exception):
    """A scenario fails before its test is authored."""


# ---------------------------------------------------------------------------
# Small helpers


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root():
    return next(p.parent for p in Path(os.path.abspath(__file__)).parents if p.name == "gen")


def _load_module(name, target):
    if target.is_dir():
        spec = importlib.util.spec_from_file_location(
            name, target / "__init__.py", submodule_search_locations=[str(target)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, target)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dep(name, repo_root):
    directory = Path(repo_root) / _DEP_DIRS[name]
    if not directory.is_dir():
        directory = _tool_root() / _DEP_DIRS[name]
    flat = directory / f"{name}.py"
    return _load_module(name, flat if flat.is_file() else directory / name)


def _load_driver(repo_root, name):
    module_name = "driver_" + name.replace("-", "_")
    rel = Path("gen") / f"driver-{name}" / f"{module_name}.py"
    for base in (Path(repo_root), _tool_root()):
        if (base / rel).is_file():
            return _load_module(module_name, base / rel)
    raise _ScenarioFail(f"unknown test driver: {name}")


def _frontmatter(text):
    lines = text.splitlines()
    fields = {}
    if lines[:1] == ["---"]:
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


def _list(value):
    inner = value.partition("[")[2].partition("]")[0]
    return [item.strip() for item in inner.split(",") if item.strip()]


def _test_name(scenario_id):
    return "test_" + scenario_id.lower().replace("-", "_") + ".py"


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _fail(reason, environment=False):
    entry = {"result": "fail", "reason": reason}
    if environment:
        entry["environment"] = True
    return entry


def _overall(entries):
    results = [e["result"] for e in entries]
    if not results or "fail" in results:
        return "fail"
    if all(r == "skipped" for r in results):
        return "skipped"
    return "pass"


# ---------------------------------------------------------------------------
# Corpus reading


def _components(repo_root):
    root = Path(repo_root)
    comps = []
    for md in sorted((root / "specs" / "components").glob("*/component.md")):
        fm = _frontmatter(md.read_text(encoding="utf-8"))
        slug = md.parent.name
        if fm.get("sealed") == "true":
            code_dir = root / fm.get("source_path", "")
        else:
            code_dir = root / "gen" / slug
        comps.append({
            "id": fm.get("id", ""),
            "slug": slug,
            "realizes": _list(fm.get("realizes", "")),
            "code_dir": code_dir,
        })
    return comps


def _realizing(comps, capability_id):
    return sorted((c for c in comps if capability_id in c["realizes"]), key=lambda c: c["id"])


def _scenarios(text):
    found = []
    current = None
    capture = None
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if in_fence:
            if stripped.startswith("```"):
                in_fence = False
                capture = None
            elif capture is not None:
                capture.append(line)
            continue
        if stripped.startswith("```"):
            in_fence = True
            if current is not None and stripped[3:].strip() == "gherkin":
                capture = current["gherkin"]
            continue
        if re.match(r"#{1,6}\s", line):
            current = None
            if line.startswith("### CS-"):
                current = {"id": line[4:].split()[0], "covers": "", "kind": "", "gherkin": []}
                found.append(current)
            continue
        if current is not None:
            if stripped.startswith("Covers:"):
                current["covers"] = stripped[len("Covers:"):].strip()
            elif stripped.startswith("Kind:"):
                current["kind"] = stripped[len("Kind:"):].strip()
    return [dict(s, gherkin="\n".join(s["gherkin"])) for s in found]


def _capability(repo_root, capability_id):
    root = Path(repo_root)
    for md in sorted((root / "specs" / "product").glob("*.md")):
        text = md.read_text(encoding="utf-8")
        fm = _frontmatter(text)
        if fm.get("id") == capability_id:
            return {
                "id": capability_id,
                "path": md,
                "file": md.relative_to(root).as_posix(),
                "text": text,
                "drivers": sorted(_list(fm.get("drivers", ""))),
                "scenarios": _scenarios(text),
            }
    return None


def _code_files(code_dir):
    found = []
    for dirpath, dirnames, filenames in os.walk(code_dir):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            full = Path(dirpath) / name
            found.append((full.relative_to(code_dir).as_posix(), full))
    return sorted(found)


# ---------------------------------------------------------------------------
# Running tests


class _Env:
    def __init__(self, capability_id, repo_root):
        self.capability_id = capability_id
        self.repo_root = repo_root
        self.env = None

    def get(self):
        if self.env is None:
            run_environment = _load_dep("run_environment", self.repo_root)
            self.env = run_environment.prepare_capability(self.capability_id, self.repo_root)
        return self.env

    def close(self):
        if self.env is not None:
            _get(self.env, "close")()


def _kill_tree(pid):
    out = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in out.splitlines():
        child, parent = line.split()
        children.setdefault(int(parent), []).append(int(child))
    descendants = []
    stack = [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            descendants.append(child)
            stack.append(child)
    for target in descendants + [pid]:
        try:
            os.kill(target, signal.SIGKILL)
        except OSError:
            pass


def _marked_pids(token):
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-E", "-x", "-U", str(os.getuid()), "-o", "pid=,command="],
            capture_output=True, text=True, errors="replace",
        ).stdout
        for line in out.splitlines():
            pid, _, rest = line.strip().partition(" ")
            for match in re.finditer(r"(?:^|\s)HOTDOCS_RUNS=(\S*)", rest):
                if token in match.group(1).split(":"):
                    yield int(pid)
        return
    uid = os.getuid()
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != uid:
                continue
            data = (entry / "environ").read_bytes()
        except OSError:
            continue
        for var in data.split(b"\0"):
            if var.startswith(b"HOTDOCS_RUNS=") and token.encode() in var[len(b"HOTDOCS_RUNS="):].split(b":"):
                yield int(entry.name)


def _kill_marked(token, run_pid):
    spared = (os.getpid(), run_pid)
    for pid in _marked_pids(token):
        if pid not in spared:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass


def _spawn(cmd, cwd, env):
    token = secrets.token_hex(16)
    inherited = env.get("HOTDOCS_RUNS")
    env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
    proc = subprocess.Popen(
        cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace",
    )
    try:
        stdout, _ = proc.communicate(timeout=_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
        _kill_marked(token, proc.pid)
        proc.communicate()
        return None, ""
    _kill_marked(token, proc.pid)
    return proc.returncode, stdout


def _run_test(repo_root, envh, realizing, test_arg):
    env = envh.get()
    if not _get(env, "ok"):
        return _fail(_get(env, "failure_message"), True)
    run_env = dict(os.environ)
    run_env.update(_get(env, "env_for")(repo_root))
    run_env["PYTHONPATH"] = os.pathsep.join(
        [str(c["code_dir"]) for c in realizing] + [str(_get(env, "plugin_dir"))]
    )
    run_env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [str(_get(env, "interpreter")), "-m", "pytest", "-q", "-p", "no:cacheprovider",
           *_get(env, "pytest_args")(), str(test_arg)]
    try:
        code, stdout = _spawn(cmd, repo_root, run_env)
    except OSError as exc:
        return _fail(f"could not start pytest: {exc}")
    if code is None:
        return _fail("timed out", True)
    last = ([line.strip() for line in stdout.splitlines() if line.strip()] or [""])[-1]
    if code == 0 and re.search(r"\b[1-9]\d* passed\b", last):
        return {"result": "pass"}
    return _fail(last or f"pytest exited with code {code}")


def _compile(repo_root, cap, scenario):
    compiler = _load_dep("criterion_compiler", repo_root)
    parsed = compiler.ParsedCriterion(
        criterion_id=scenario["id"], covers=scenario["covers"], kind=scenario["kind"],
        gherkin=scenario["gherkin"], file=cap["file"],
    )
    return compiler.compile_criterion(parsed, surface=None)


# ---------------------------------------------------------------------------
# Dispatch


def _dispatch(repo_root, cap, realizing, scenario, judge, test_author, envh):
    root = Path(repo_root)
    kind = scenario["kind"]
    if kind == "compiled":
        compiled = _compile(repo_root, cap, scenario)
        if _get(compiled, "status") == "error":
            return _fail(_get(compiled, "message"))
        rel = f"verification/capabilities/{cap['id']}/compiled/{_test_name(scenario['id'])}"
        _write(root / rel, _get(compiled, "source"))
        return _run_test(repo_root, envh, realizing, rel)
    bundle = {
        "capability_id": cap["id"],
        "scenario_id": scenario["id"],
        "covers": scenario["covers"],
        "kind": kind,
        "gherkin": scenario["gherkin"],
        "file": cap["file"],
    }
    if kind == "generated-test":
        if test_author is None:
            return _fail("no test_author")
        try:
            outcome = test_author(bundle)
        except _ScenarioFail as exc:
            return _fail(str(exc))
        error = _get(outcome, "model_call_error")
        if error:
            return _fail(f"{_get(error, 'category')}: {_get(error, 'message')}", True)
        file = _get(outcome, "file")
        if not file:
            return _fail("no file")
        path = str(_get(file, "path"))
        parts = Path(path).parts
        if parts[:1] != ("verification",) or ".." in parts:
            return _fail(path)
        _write(root / path, _get(file, "content"))
        return _run_test(repo_root, envh, realizing, path)
    if kind == "llm-judge":
        if judge is None:
            return {"result": "skipped"}
        outcome = judge(bundle)
        result = outcome if isinstance(outcome, str) else _get(outcome, "result", _get(outcome, "verdict"))
        entry = {"result": result, "rationale": _get(outcome, "rationale")}
        if result == "fail" and _get(outcome, "environment") is True:
            entry["environment"] = True
        return entry
    return _fail(f"unknown kind: {kind}")


def _run_capability(repo_root, cap, realizing, judge, test_author):
    envh = _Env(cap["id"], repo_root)
    entries = []
    try:
        for scenario in cap["scenarios"]:
            fragment = _dispatch(repo_root, cap, realizing, scenario, judge, test_author, envh)
            entries.append({"id": scenario["id"], "kind": scenario["kind"], **fragment})
    finally:
        envh.close()
    return {"overall": _overall(entries), "scenarios": entries}


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    comps = _components(repo_root)
    radius = set(blast_radius)
    capability_ids = sorted({cid for c in comps if c["id"] in radius for cid in c["realizes"]})
    report = {}
    for capability_id in capability_ids:
        cap = _capability(repo_root, capability_id) or {"id": capability_id, "scenarios": []}
        report[capability_id] = _run_capability(
            repo_root, cap, _realizing(comps, capability_id), judge, test_author
        )
    return report


# ---------------------------------------------------------------------------
# Built callables


def _interface_text(root, realizing):
    blocks = []
    for comp in realizing:
        directory = root / "specs" / "components" / comp["slug"] / "interface"
        texts = [f.read_text(encoding="utf-8") for f in sorted(directory.rglob("*.md"))]
        blocks.append("\n".join([f"## {comp['id']}"] + texts))
    return "\n".join(blocks)


def _testing(root, cap):
    text = ""
    for name in cap["drivers"]:
        adapter = _load_driver(root, name)
        text += "\n## Test driver: " + name + "\n\n" + _get(adapter.guidance(), "test_author").strip()
    return text


def _criterion_header(criterion):
    payload = {k: criterion[k] for k in
               ("criterion_text", "requirement_text", "interface", "glossary", "testing")}
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def _build_test_author(repo_root, cap, realizing, model, seed, llm_backend, set_aside):
    root = Path(repo_root)
    glossary_path = root / "specs" / "glossary.md"

    def author(bundle):
        scenario_id = bundle["scenario_id"]
        criterion = {
            "component_id": f"capabilities/{cap['id']}",
            "criterion_id": scenario_id,
            "covers": bundle["covers"],
            "criterion_text": bundle["gherkin"],
            "requirement_text": cap["text"],
            "interface": _interface_text(root, realizing),
            "glossary": glossary_path.read_text(encoding="utf-8") if glossary_path.is_file() else "",
            "dependency_interfaces": {},
            "module_names": [c["slug"].replace("-", "_") for c in realizing],
            "testing": _testing(root, cap),
        }
        rel = f"verification/capabilities/{cap['id']}/generated-test/{_test_name(scenario_id)}"
        committed = root / rel
        if scenario_id not in set_aside and committed.is_file():
            content = committed.read_text(encoding="utf-8")
            if content.split("\n", 1)[0] == _criterion_header(criterion):
                return {"model_call_error": None, "file": {"path": rel, "content": content}}
        return _load_dep("test_author", repo_root).author_test(
            criterion, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend
        )

    return author


def _judge_prompt(bundle, realizing):
    parts = [
        "You are judging whether a software system satisfies one capability scenario.",
        f"Capability: {bundle['capability_id']}",
        f"Scenario: {bundle['scenario_id']}",
        f"Covers: {bundle['covers']}",
        "",
        "Scenario steps (Gherkin):",
        bundle["gherkin"],
        "",
        "The system's code:",
    ]
    for comp in realizing:
        for rel, full in _code_files(comp["code_dir"]):
            parts.append(f"--- {comp['id']}: {rel} ---")
            parts.append(full.read_text(encoding="utf-8", errors="replace"))
    parts.append("")
    parts.append('Reply with JSON only: {"result": "pass" | "fail", "rationale": "..."}')
    return "\n".join(parts)


def _reply_json(text):
    lines = text.splitlines()
    fences = [i for i, line in enumerate(lines) if line.startswith("```")]
    if fences:
        end = (fences[1:] + [len(lines)])[0]
        return "\n".join(lines[fences[0] + 1:end])
    return text.strip()


def _build_judge(repo_root, realizing, model, llm_backend):
    def judge(bundle):
        prompt = _judge_prompt(bundle, realizing)
        response = _load_dep("llm_endpoint", repo_root).complete(prompt, model, backend=llm_backend)
        error = _get(response, "model_call_error")
        if error:
            return {
                "result": "fail",
                "rationale": f"judge unavailable: {_get(error, 'category')}: {_get(error, 'message')}",
                "environment": True,
            }
        try:
            verdict = json.loads(_reply_json(_get(response, "text") or ""))
        except ValueError:
            return {"result": "fail", "rationale": "judge unavailable: unparseable reply"}
        result = _get(verdict, "result")
        if result not in ("pass", "fail"):
            return {"result": "fail", "rationale": f"judge unavailable: result is {result!r}"}
        return {"result": result, "rationale": _get(verdict, "rationale")}

    return judge


# ---------------------------------------------------------------------------
# Provenance


def _record_path(repo_root, capability_id):
    return Path(repo_root) / "verification" / "capabilities" / capability_id / ".provenance.json"


def _read_record(repo_root, capability_id):
    try:
        data = json.loads(_record_path(repo_root, capability_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _recorded_scenarios(record, capability_id):
    if record is None:
        return []
    report = record.get("capability_scenario_report") or {}
    return (report.get(capability_id) or {}).get("scenarios") or []


def _content_hash(cap, realizing):
    h = hashlib.sha256()
    h.update(cap["path"].read_bytes() + b"\0")
    for comp in realizing:
        h.update(comp["id"].encode("utf-8") + b"\0")
        for rel, full in _code_files(comp["code_dir"]):
            if full.name != ".provenance.json":
                h.update(rel.encode("utf-8") + b"\0")
                h.update(full.read_bytes() + b"\0")
    return "sha256:" + h.hexdigest()


def _environment_key(capability_id, repo_root):
    lock = Path(repo_root) / "environments" / "python" / "requirements.lock"
    lock_hash = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest() if lock.is_file() else None
    env = _load_dep("run_environment", repo_root).prepare_capability(capability_id, repo_root)
    versions = {"python": {}}
    for asset in _get(env, "assets") or []:
        if _get(asset, "kind") == "python":
            versions["python"] = _get(asset, "versions") or {}
    for driver in _get(env, "drivers") or []:
        versions[_get(driver, "name")] = _get(driver, "versions") or {}
    _get(env, "close")()
    return json.loads(json.dumps({"lockfile_sha256": lock_hash, "versions": versions}))


def _show(value):
    return value if isinstance(value, str) else json.dumps(value)


def _environment_changes(old, new):
    changes = []
    if old.get("lockfile_sha256") != new["lockfile_sha256"]:
        changes.append("python: lockfile changed")
    old_versions = old.get("versions") or {}
    new_versions = new["versions"]
    for n in sorted(set(old_versions) | set(new_versions)):
        a = old_versions.get(n, {})
        b = new_versions.get(n, {})
        for k in sorted(set(a) | set(b)):
            va = a.get(k, _MISSING)
            vb = b.get(k, _MISSING)
            if va == vb:
                continue
            if isinstance(va, dict) and isinstance(vb, dict):
                for p in sorted(set(va) | set(vb)):
                    if p not in va:
                        changes.append(f"{n}: {p} added ({_show(vb[p])})")
                    elif p not in vb:
                        changes.append(f"{n}: {p} removed ({_show(va[p])})")
                    elif va[p] != vb[p]:
                        changes.append(f"{n}: {p} {_show(va[p])} -> {_show(vb[p])}")
            elif isinstance(va, str) and isinstance(vb, str):
                changes.append(f"{n}: {k} {va} -> {vb}")
            else:
                changes.append(f"{n}: {k} changed")
    return changes


def _environment_failure_recorded(record):
    report = record.get("capability_scenario_report") or {}
    return any(
        scenario.get("environment") is True
        for entry in report.values()
        for scenario in entry.get("scenarios") or []
    )


def _miss_reason(record, key):
    if record is None:
        return "no record"
    if record.get("gate_version") != GATE_VERSION:
        return "gate version differs"
    if record.get("content_hash") != key["content_hash"]:
        return "content differs"
    model = record.get("model")
    if isinstance(model, str) and (not model.strip() or model.startswith("-")):
        return "model is not a model id"
    if _environment_failure_recorded(record):
        return "environment failure recorded"
    if record.get("environment") != key["environment"]:
        return "environment differs"
    return None


def _check(capability_id, repo_root):
    cap = _capability(repo_root, capability_id)
    if cap is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    realizing = _realizing(_components(repo_root), capability_id)
    key = {
        "content_hash": _content_hash(cap, realizing),
        "environment": _environment_key(capability_id, repo_root),
    }
    record = _read_record(repo_root, capability_id)
    reason = _miss_reason(record, key)
    result = {
        "hit": reason is None,
        "reason": reason,
        "capability_scenario_report": record["capability_scenario_report"] if reason is None else None,
        "environment_changes": (
            _environment_changes(record.get("environment") or {}, key["environment"])
            if reason == "environment differs" else []
        ),
    }
    return result, cap, realizing, key, record


def check_capability_provenance(capability_id, repo_root):
    return _check(capability_id, repo_root)[0]


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):
    check, cap, realizing, key, record = _check(capability_id, repo_root)
    if check["hit"] and not rerun:
        return check
    if model is None:
        raise ModelRequiredError(f"a model is required to run the scenarios of {capability_id}")
    set_aside = set()
    if rerun:
        set_aside = {
            scenario.get("id")
            for scenario in _recorded_scenarios(record, capability_id)
            if scenario.get("result") == "fail" and scenario.get("environment") is not True
        }
    test_author = _build_test_author(repo_root, cap, realizing, model, seed, llm_backend, set_aside)
    judge = _build_judge(repo_root, realizing, model, llm_backend)
    report = {capability_id: _run_capability(repo_root, cap, realizing, judge, test_author)}
    fresh = {
        "capability_id": capability_id,
        "gate_version": GATE_VERSION,
        "content_hash": key["content_hash"],
        "environment": key["environment"],
        "realizing_components": sorted(c["id"] for c in realizing),
        "capability_scenario_report": report,
        "model": model,
        "seed": seed,
    }
    _write(_record_path(repo_root, capability_id), json.dumps(fresh, sort_keys=True, indent=2) + "\n")
    return {
        "hit": False,
        "reason": "rerun requested" if check["hit"] else check["reason"],
        "capability_scenario_report": report,
        "environment_changes": check["environment_changes"],
    }


# ---------------------------------------------------------------------------
# Re-running committed tests in another environment


def _rerun_one(repo_root, cap, realizing, scenario, recorded, envh):
    kind = scenario["kind"]
    if kind == "generated-test":
        rel = f"verification/capabilities/{cap['id']}/generated-test/{_test_name(scenario['id'])}"
        if not (Path(repo_root) / rel).is_file():
            return _fail("no committed test")
        return _run_test(repo_root, envh, realizing, rel)
    if kind == "compiled":
        compiled = _compile(repo_root, cap, scenario)
        if _get(compiled, "status") == "error":
            return _fail(_get(compiled, "message"))
        tmp = Path(tempfile.mkdtemp())
        try:
            target = tmp / _test_name(scenario["id"])
            target.write_text(_get(compiled, "source"), encoding="utf-8")
            return _run_test(repo_root, envh, realizing, target)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if kind == "llm-judge":
        entry = recorded.get(scenario["id"])
        if entry is None:
            return _fail("no recorded verdict")
        return {**entry, "recorded": True}
    return _fail(f"unknown kind: {kind}")


def rerun_capability_scenarios(capability_id, repo_root):
    cap = _capability(repo_root, capability_id)
    if cap is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    realizing = _realizing(_components(repo_root), capability_id)
    recorded = {
        scenario.get("id"): scenario
        for scenario in _recorded_scenarios(_read_record(repo_root, capability_id), capability_id)
    }
    envh = _Env(capability_id, repo_root)
    entries = []
    try:
        for scenario in cap["scenarios"]:
            fragment = _rerun_one(repo_root, cap, realizing, scenario, recorded, envh)
            entries.append({"id": scenario["id"], "kind": scenario["kind"], **fragment})
    finally:
        envh.close()
    return {capability_id: {"overall": _overall(entries), "scenarios": entries}}
