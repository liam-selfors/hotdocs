"""Capability Scenario Verifier: runs product capability scenarios against the assembled gen/ output."""

import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GATE_VERSION = "capability_scenario_verifier@5.0.0"

_TIMEOUT = 120
_REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal such a PID "
    "needs a box (sandbox-exec, unshare or bwrap), or must hold the call only as text it never runs"
)
_HASHED_FIELDS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")


class UnknownCapabilityError(ValueError):
    pass


class ModelRequiredError(ValueError):
    pass


# ---------------------------------------------------------------- helpers


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _call(obj, name, *args):
    value = _get(obj, name)
    return value(*args) if callable(value) else value


def _tool_root():
    return next(p.parent for p in Path(os.path.abspath(__file__)).parents if p.name == "gen")


def _load_path(path, name):
    spec = importlib.util.spec_from_file_location(
        name,
        path,
        submodule_search_locations=[str(path.parent)] if path.name == "__init__.py" else None,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_module(repo_root, rel_dir, name):
    base = repo_root / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    path = base / f"{name}.py"
    if not path.is_file():
        path = base / name / "__init__.py"
    return _load_path(path, name)


def _load_run_environment(repo_root):
    return _load_module(repo_root, "gen/run-environment", "run_environment")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _test_name(scenario_id):
    return f"test_{scenario_id.lower().replace('-', '_')}.py"


def _error_text(error):
    return f"{_get(error, 'category')}: {_get(error, 'message')}"


def _frontmatter(text):
    fields = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def _list(value):
    inner = value.partition("[")[2].partition("]")[0]
    return [item.strip() for item in inner.split(",") if item.strip()]


def _walk(code_dir):
    files = [
        p for p in code_dir.rglob("*")
        if p.is_file() and "__pycache__" not in p.relative_to(code_dir).parts
    ]
    return sorted(files, key=lambda p: p.relative_to(code_dir).as_posix())


# ---------------------------------------------------------------- corpus


def _components(repo_root):
    comps = []
    for md in (repo_root / "specs" / "components").glob("*/component.md"):
        fm = _frontmatter(md.read_text(encoding="utf-8"))
        slug = md.parent.name
        if fm.get("sealed") == "true":
            code_dir = repo_root / fm["source_path"]
        else:
            code_dir = repo_root / "gen" / slug
        comps.append({
            "id": fm["id"],
            "slug": slug,
            "realizes": _list(fm.get("realizes", "")),
            "code_dir": code_dir,
        })
    return sorted(comps, key=lambda c: c["id"])


def _realizing(components, capability_id):
    return [c for c in components if capability_id in c["realizes"]]


def _capability_file(repo_root, capability_id):
    for md in sorted((repo_root / "specs" / "product").glob("*.md")):
        if _frontmatter(md.read_text(encoding="utf-8")).get("id") == capability_id:
            return md
    return None


def _scenarios(repo_root, md):
    if md is None:
        return []
    rel = md.relative_to(repo_root).as_posix()
    scenarios = []
    current = None
    in_fence = False
    collecting = False
    for line in md.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if in_fence:
            if stripped.startswith("```"):
                in_fence = False
            elif collecting:
                current["lines"].append(line)
            continue
        if stripped.startswith("```"):
            in_fence = True
            collecting = current is not None and stripped.startswith("```gherkin")
            continue
        if line.startswith("#"):
            current = None
            if line.startswith("### CS-"):
                current = {"id": line[4:].split()[0], "covers": "", "kind": "", "lines": [], "file": rel}
                scenarios.append(current)
            continue
        if current is not None:
            if stripped.startswith("Covers:"):
                current["covers"] = stripped[len("Covers:"):].strip()
            elif stripped.startswith("Kind:"):
                current["kind"] = stripped[len("Kind:"):].strip()
    return [
        {"id": s["id"], "covers": s["covers"], "kind": s["kind"],
         "gherkin": "\n".join(s["lines"]), "file": s["file"]}
        for s in scenarios
    ]


def _bundle(capability_id, scenario):
    return {
        "capability_id": capability_id,
        "scenario_id": scenario["id"],
        "covers": scenario["covers"],
        "kind": scenario["kind"],
        "gherkin": scenario["gherkin"],
        "file": scenario["file"],
    }


def _overall(entries):
    results = [e["result"] for e in entries]
    if "fail" in results or not results:
        return "fail"
    if all(r == "skipped" for r in results):
        return "skipped"
    return "pass"


# ---------------------------------------------------------------- running


class _Context:
    def __init__(self, renv, box, repo_root, capability_id, realizing):
        self.renv = renv
        self.repo_root = repo_root
        self.capability_id = capability_id
        self.realizing = realizing
        self.contained = _get(box, "contained")
        self.prefix = list(_call(box, "prefix"))
        self.env = None

    def environment(self):
        if self.env is None:
            self.env = self.renv.prepare_capability(self.capability_id, self.repo_root)
        return self.env

    def close(self):
        if self.env is not None:
            _call(self.env, "close")

    def run(self, test_path):
        code_dirs = [c["code_dir"] for c in self.realizing]
        if not self.contained:
            code_files = sorted(p.resolve() for d in code_dirs for p in _walk(d) if p.suffix == ".py")
            findings = self.renv.unsafe_signals([*code_files, test_path.resolve()])
            if findings:
                return {"result": "fail", "reason": _REFUSAL.format(findings[0]), "environment": True}
        env = self.environment()
        if not _get(env, "ok"):
            return {"result": "fail", "reason": _get(env, "failure_message"), "environment": True}
        cmd = [
            *self.prefix,
            _get(env, "interpreter"), "-m", "pytest", "-q", "-p", "no:cacheprovider",
            *_call(env, "pytest_args"), str(test_path),
        ]
        run_env = dict(os.environ)
        run_env.update(_call(env, "env_for", self.repo_root))
        run_env["PYTHONPATH"] = os.pathsep.join([*(str(d) for d in code_dirs), str(_get(env, "plugin_dir"))])
        run_env["HOTDOCS_CONTAINED"] = "1"
        run_env["PYTHONDONTWRITEBYTECODE"] = "1"
        token = secrets.token_hex(16)
        inherited = os.environ.get("HOTDOCS_RUNS")
        run_env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
        try:
            proc = subprocess.Popen(
                cmd, cwd=str(self.repo_root), env=run_env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
        except OSError as exc:
            return {"result": "fail", "reason": f"failed to start: {exc}"}
        try:
            out, _ = proc.communicate(timeout=_TIMEOUT)
        except subprocess.TimeoutExpired:
            self.renv.kill_tree(proc.pid)
            proc.communicate()
            self.renv.end_marked(token, proc.pid)
            return {"result": "fail", "reason": "timed out", "environment": True}
        self.renv.end_marked(token, proc.pid)
        lines = [line.strip() for line in out.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        match = re.search(r"(\d+) passed", last)
        if proc.returncode == 0 and match and int(match.group(1)) > 0:
            return {"result": "pass"}
        return {"result": "fail", "reason": last or f"pytest exited with code {proc.returncode}"}


def _compile(repo_root, scenario):
    cc = _load_module(repo_root, "pipeline/criterion-compiler", "criterion_compiler")
    parsed = cc.ParsedCriterion(
        criterion_id=scenario["id"], covers=scenario["covers"], kind=scenario["kind"],
        gherkin=scenario["gherkin"], file=scenario["file"],
    )
    return cc.compile_criterion(parsed, surface=None)


def _compiled(ctx, scenario, directory):
    res = _compile(ctx.repo_root, scenario)
    if _get(res, "status") == "error":
        return {"result": "fail", "reason": _get(res, "message")}
    path = directory / _test_name(scenario["id"])
    _write(path, _get(res, "source"))
    return ctx.run(path)


def _generated(ctx, scenario, test_author):
    if test_author is None:
        return {"result": "fail", "reason": "no test_author supplied"}
    outcome = test_author(_bundle(ctx.capability_id, scenario))
    error = _get(outcome, "model_call_error")
    if error:
        return {"result": "fail", "reason": _error_text(error), "environment": True}
    file = _get(outcome, "file")
    if not file:
        return {"result": "fail", "reason": _get(outcome, "reason") or "test_author returned no file"}
    rel = str(_get(file, "path"))
    parts = Path(rel).parts
    if parts[:1] != ("verification",) or ".." in parts:
        return {"result": "fail", "reason": rel}
    path = ctx.repo_root / rel
    _write(path, _get(file, "content"))
    return ctx.run(path)


def _judged(capability_id, scenario, judge):
    if judge is None:
        return {"result": "skipped"}
    outcome = judge(_bundle(capability_id, scenario))
    result = _get(outcome, "result")
    if result is None:
        result = _get(outcome, "verdict", outcome)
    entry = {"result": result, "rationale": _get(outcome, "rationale")}
    if _get(outcome, "environment") is True:
        entry["environment"] = True
    return entry


def _run(capability_ids, repo_root, components, judge, test_author):
    renv = _load_run_environment(repo_root)
    box = renv.containment()
    report = {}
    for capability_id in capability_ids:
        ctx = _Context(renv, box, repo_root, capability_id, _realizing(components, capability_id))
        compiled_dir = repo_root / "verification" / "capabilities" / capability_id / "compiled"
        entries = []
        for scenario in _scenarios(repo_root, _capability_file(repo_root, capability_id)):
            entry = {"id": scenario["id"], "kind": scenario["kind"]}
            if scenario["kind"] == "compiled":
                entry.update(_compiled(ctx, scenario, compiled_dir))
            elif scenario["kind"] == "generated-test":
                entry.update(_generated(ctx, scenario, test_author))
            else:
                entry.update(_judged(capability_id, scenario, judge))
            entries.append(entry)
        ctx.close()
        report[capability_id] = {"overall": _overall(entries), "scenarios": entries}
    return report


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root)
    components = _components(repo_root)
    radius = set(blast_radius)
    capability_ids = sorted({cap for c in components if c["id"] in radius for cap in c["realizes"]})
    return _run(capability_ids, repo_root, components, judge, test_author)


# ---------------------------------------------------------------- provenance


def _record_path(repo_root, capability_id):
    return repo_root / "verification" / "capabilities" / capability_id / ".provenance.json"


def _read_record(path):
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def _recorded_entries(record, capability_id):
    if record is None:
        return []
    return record.get("capability_scenario_report", {}).get(capability_id, {}).get("scenarios", [])


def _content_hash(md, realizing):
    h = hashlib.sha256()
    h.update(md.read_bytes() + b"\0")
    for comp in realizing:
        h.update(comp["id"].encode("utf-8") + b"\0")
        for p in _walk(comp["code_dir"]):
            if p.name != ".provenance.json":
                h.update(p.relative_to(comp["code_dir"]).as_posix().encode("utf-8") + b"\0")
                h.update(p.read_bytes() + b"\0")
    return "sha256:" + h.hexdigest()


def _environment(renv, capability_id, repo_root):
    lock = repo_root / "environments" / "python" / "requirements.lock"
    env = renv.prepare_capability(capability_id, repo_root)
    versions = {"python": {}}
    for asset in _get(env, "assets") or []:
        if _get(asset, "kind") == "python":
            versions["python"] = _get(asset, "versions") or {}
    for driver in _get(env, "drivers") or []:
        versions[_get(driver, "name")] = _get(driver, "versions") or {}
    _call(env, "close")
    return {
        "lockfile_sha256": "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest() if lock.is_file() else None,
        "versions": versions,
    }


def _env_failure_recorded(report):
    return any(
        s.get("environment") is True
        for cap in (report or {}).values()
        for s in cap.get("scenarios", [])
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
    if _env_failure_recorded(record.get("capability_scenario_report")):
        return "environment failure recorded"
    if record.get("environment") != key["environment"]:
        return "environment differs"
    return None


def _fmt(value):
    return value if isinstance(value, str) else json.dumps(value)


_MISSING = object()


def _environment_changes(old, new):
    changes = []
    if old.get("lockfile_sha256") != new.get("lockfile_sha256"):
        changes.append("python: lockfile changed")
    old_versions = old.get("versions") or {}
    new_versions = new.get("versions") or {}
    for n in sorted(set(old_versions) | set(new_versions)):
        a = old_versions.get(n, {})
        b = new_versions.get(n, {})
        for k in sorted(set(a) | set(b)):
            x = a.get(k, _MISSING)
            y = b.get(k, _MISSING)
            if x == y:
                continue
            if isinstance(x, dict) and isinstance(y, dict):
                for p in sorted(set(x) | set(y)):
                    if p in x and p in y:
                        if x[p] != y[p]:
                            changes.append(f"{n}: {p} {_fmt(x[p])} -> {_fmt(y[p])}")
                    elif p in y:
                        changes.append(f"{n}: {p} added ({_fmt(y[p])})")
                    else:
                        changes.append(f"{n}: {p} removed ({_fmt(x[p])})")
            elif isinstance(x, str) and isinstance(y, str):
                changes.append(f"{n}: {k} {x} -> {y}")
            else:
                changes.append(f"{n}: {k} changed")
    return changes


def _check(capability_id, repo_root):
    md = _capability_file(repo_root, capability_id)
    if md is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    realizing = _realizing(_components(repo_root), capability_id)
    renv = _load_run_environment(repo_root)
    key = {
        "content_hash": _content_hash(md, realizing),
        "environment": _environment(renv, capability_id, repo_root),
    }
    record = _read_record(_record_path(repo_root, capability_id))
    reason = _miss_reason(record, key)
    if reason == "environment differs":
        changes = _environment_changes(record.get("environment") or {}, key["environment"])
    else:
        changes = []
    result = {
        "hit": reason is None,
        "reason": reason,
        "capability_scenario_report": record["capability_scenario_report"] if reason is None else None,
        "environment_changes": changes,
    }
    return result, key, md, realizing


def check_capability_provenance(capability_id, repo_root):
    return _check(capability_id, Path(repo_root))[0]


# ---------------------------------------------------------------- built callables


def _driver_adapter(repo_root, name):
    rel = Path("gen") / f"driver-{name}" / f"driver_{name.replace('-', '_')}.py"
    for root in (repo_root, _tool_root()):
        if (root / rel).is_file():
            return root / rel
    return None


def _interface_text(repo_root, realizing):
    chunks = []
    for comp in realizing:
        chunks.append(f"## {comp['id']}")
        idir = repo_root / "specs" / "components" / comp["slug"] / "interface"
        files = sorted(idir.rglob("*.md"), key=lambda p: p.relative_to(idir).as_posix())
        chunks.extend(p.read_text(encoding="utf-8") for p in files)
    return "\n".join(chunks)


def _header(criterion_bundle):
    payload = json.dumps(
        {k: criterion_bundle[k] for k in _HASHED_FIELDS},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _build_test_author(repo_root, capability_id, md, realizing, model, seed, llm_backend, set_aside):
    def author(bundle):
        requirement_text = md.read_text(encoding="utf-8")
        testing = ""
        for name in sorted(_list(_frontmatter(requirement_text).get("drivers", ""))):
            adapter = _driver_adapter(repo_root, name)
            if adapter is None:
                return {"model_call_error": None, "file": None, "reason": f"unknown test driver: {name}"}
            module = _load_path(adapter, adapter.stem)
            testing += "\n## Test driver: " + name + "\n\n" + _get(module.guidance(), "test_author").strip()
        glossary = repo_root / "specs" / "glossary.md"
        scenario_id = bundle["scenario_id"]
        criterion_bundle = {
            "component_id": f"capabilities/{capability_id}",
            "criterion_id": scenario_id,
            "covers": bundle["covers"],
            "criterion_text": bundle["gherkin"],
            "requirement_text": requirement_text,
            "interface": _interface_text(repo_root, realizing),
            "glossary": glossary.read_text(encoding="utf-8") if glossary.is_file() else "",
            "dependency_interfaces": {},
            "module_names": [c["slug"].replace("-", "_") for c in realizing],
            "testing": testing,
        }
        rel = f"verification/capabilities/{capability_id}/generated-test/{_test_name(scenario_id)}"
        path = repo_root / rel
        if scenario_id not in set_aside and path.is_file():
            content = path.read_text(encoding="utf-8")
            if content.split("\n", 1)[0] == _header(criterion_bundle):
                return {"model_call_error": None, "file": {"path": rel, "content": content}}
        ta = _load_module(repo_root, "gen/test-author", "test_author")
        return ta.author_test(criterion_bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)

    return author


def _judge_prompt(repo_root, realizing, bundle):
    parts = [
        "You are judging whether an assembled software system satisfies one capability scenario.",
        f"Capability: {bundle['capability_id']}",
        f"Scenario: {bundle['scenario_id']}",
        f"Covers: {bundle['covers']}",
        "",
        "Scenario steps (Gherkin):",
        bundle["gherkin"],
        "",
        "The full code of every component realizing the capability follows.",
    ]
    for comp in realizing:
        for p in _walk(comp["code_dir"]):
            parts += [
                "",
                f"--- {comp['id']}: {p.relative_to(comp['code_dir']).as_posix()} ---",
                p.read_text(encoding="utf-8", errors="replace"),
            ]
    parts += [
        "",
        "Decide whether this code satisfies the scenario. Reply with only a JSON object: "
        '{"result": "pass" | "fail", "rationale": "..."}',
    ]
    return "\n".join(parts)


def _json_text(text):
    lines = text.splitlines()
    fences = [i for i, line in enumerate(lines) if line.startswith("```")]
    if fences:
        end = (fences[1:] or [len(lines)])[0]
        return "\n".join(lines[fences[0] + 1:end])
    return text.strip()


def _build_judge(repo_root, realizing, model, llm_backend):
    def judge(bundle):
        llm = _load_module(repo_root, "gen/llm-endpoint", "llm_endpoint")
        response = llm.complete(_judge_prompt(repo_root, realizing, bundle), model, backend=llm_backend)
        error = _get(response, "model_call_error")
        if error:
            return {"result": "fail", "rationale": "judge unavailable: " + _error_text(error), "environment": True}
        try:
            parsed = json.loads(_json_text(_get(response, "text")))
        except ValueError:
            return {"result": "fail", "rationale": "judge unavailable: the reply is not JSON"}
        result = _get(parsed, "result")
        if result not in ("pass", "fail"):
            return {"result": "fail", "rationale": f"judge unavailable: result {result!r} is neither pass nor fail"}
        return {"result": result, "rationale": _get(parsed, "rationale")}

    return judge


# ---------------------------------------------------------------- gates


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):
    repo_root = Path(repo_root)
    check, key, md, realizing = _check(capability_id, repo_root)
    if check["hit"] and not rerun:
        return check
    if model is None:
        raise ModelRequiredError(f"a model is required to run the scenarios of {capability_id}")
    set_aside = set()
    if rerun:
        set_aside = {
            e.get("id")
            for e in _recorded_entries(_read_record(_record_path(repo_root, capability_id)), capability_id)
            if e.get("result") == "fail" and e.get("environment") is not True
        }
    author = _build_test_author(repo_root, capability_id, md, realizing, model, seed, llm_backend, set_aside)
    judge = _build_judge(repo_root, realizing, model, llm_backend)
    report = _run([capability_id], repo_root, _components(repo_root), judge, author)
    record = {
        "capability_id": capability_id,
        "gate_version": GATE_VERSION,
        "content_hash": key["content_hash"],
        "environment": key["environment"],
        "realizing_components": sorted(c["id"] for c in realizing),
        "capability_scenario_report": report,
        "model": model,
        "seed": seed,
    }
    _write(_record_path(repo_root, capability_id), json.dumps(record, sort_keys=True, indent=2) + "\n")
    return {
        "hit": False,
        "reason": "rerun requested" if check["hit"] else check["reason"],
        "capability_scenario_report": report,
        "environment_changes": check["environment_changes"],
    }


def rerun_capability_scenarios(capability_id, repo_root):
    repo_root = Path(repo_root)
    md = _capability_file(repo_root, capability_id)
    if md is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    realizing = _realizing(_components(repo_root), capability_id)
    renv = _load_run_environment(repo_root)
    ctx = _Context(renv, renv.containment(), repo_root, capability_id, realizing)
    recorded = {
        e.get("id"): e
        for e in _recorded_entries(_read_record(_record_path(repo_root, capability_id)), capability_id)
    }
    test_dir = repo_root / "verification" / "capabilities" / capability_id / "generated-test"
    entries = []
    for scenario in _scenarios(repo_root, md):
        entry = {"id": scenario["id"], "kind": scenario["kind"]}
        if scenario["kind"] == "generated-test":
            path = test_dir / _test_name(scenario["id"])
            if path.is_file():
                entry.update(ctx.run(path))
            else:
                entry.update({"result": "fail", "reason": "no committed test"})
        elif scenario["kind"] == "compiled":
            tmp = Path(tempfile.mkdtemp())
            try:
                entry.update(_compiled(ctx, scenario, tmp))
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        elif scenario["id"] in recorded:
            entry = dict(recorded[scenario["id"]], recorded=True)
        else:
            entry.update({"result": "fail", "reason": "no recorded verdict"})
        entries.append(entry)
    ctx.close()
    return {capability_id: {"overall": _overall(entries), "scenarios": entries}}
