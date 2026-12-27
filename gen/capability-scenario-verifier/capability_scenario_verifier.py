"""Capability Scenario Verifier.

Runs the capability scenarios of every product capability whose
`realizes`-set intersects a blast radius against the real, assembled
`gen/` output, and keeps a provenance record per capability.
"""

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

_TIMEOUT_SECONDS = 120
_RUN_ENVIRONMENT = "gen/run-environment"
_TEST_AUTHOR = "gen/test-author"
_LLM_ENDPOINT = "gen/llm-endpoint"
_CRITERION_COMPILER = "pipeline/criterion-compiler"
_REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal "
    "such a PID needs a box (sandbox-exec, unshare or bwrap), or must hold "
    "the call only as text it never runs"
)


class UnknownCapabilityError(ValueError):
    pass


class ModelRequiredError(ValueError):
    pass


# --------------------------------------------------------------------------
# Small helpers


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _fail(reason, environment=False):
    entry = {"result": "fail", "reason": reason}
    if environment:
        entry["environment"] = True
    return entry


def _test_name(scenario_id):
    return "test_" + scenario_id.lower().replace("-", "_") + ".py"


def _committed_path(capability_id, scenario_id):
    return (
        f"verification/capabilities/{capability_id}/generated-test/"
        + _test_name(scenario_id)
    )


def _record_path(repo_root, capability_id):
    return repo_root / "verification" / "capabilities" / capability_id / ".provenance.json"


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# --------------------------------------------------------------------------
# Dependency loading


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_path(name, path):
    locations = [str(path.parent)] if path.name == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(
        name, path, submodule_search_locations=locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load(repo_root, rel_dir, name):
    base = repo_root / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    path = base / (name + ".py")
    if not path.is_file():
        path = base / name / "__init__.py"
    return _load_path(name, path)


# --------------------------------------------------------------------------
# Corpus reading


def _frontmatter(text):
    lines = text.splitlines()
    fields = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                fields.setdefault(key.strip(), value.strip())
    return fields


def _items(value):
    inner = value.partition("[")[2].partition("]")[0]
    return [item.strip() for item in inner.split(",") if item.strip()]


def _components(repo_root):
    components = []
    for md in sorted((repo_root / "specs" / "components").glob("*/component.md")):
        fields = _frontmatter(md.read_text(encoding="utf-8"))
        component_id = fields["id"]
        slug = component_id.removeprefix("comp-")
        if fields.get("sealed") == "true":
            code_dir = repo_root / fields["source_path"]
        else:
            code_dir = repo_root / "gen" / slug
        components.append({
            "id": component_id,
            "slug": slug,
            "spec_dir": md.parent,
            "code_dir": code_dir,
            "realizes": _items(fields.get("realizes", "")),
        })
    return components


def _products(repo_root):
    products = {}
    for md in sorted((repo_root / "specs" / "product").glob("*.md")):
        fields = _frontmatter(md.read_text(encoding="utf-8"))
        products.setdefault(fields.get("id"), md)
    return products


def _scenarios(text):
    scenarios = []
    current = None
    fence = None
    in_fence = False
    for line in text.splitlines():
        if line.startswith("```"):
            if in_fence:
                in_fence = False
                fence = None
            else:
                in_fence = True
                if current is not None and current["gherkin"] is None:
                    current["gherkin"] = []
                    fence = current["gherkin"]
            continue
        if in_fence:
            if fence is not None:
                fence.append(line)
            continue
        if line.startswith("#"):
            current = None
            if line.startswith("### CS-"):
                current = {"id": line[4:].split()[0], "covers": "", "kind": "", "gherkin": None}
                scenarios.append(current)
            continue
        if current is not None:
            stripped = line.strip()
            if stripped.startswith("Covers:"):
                current["covers"] = stripped[len("Covers:"):].strip()
            elif stripped.startswith("Kind:"):
                current["kind"] = stripped[len("Kind:"):].strip()
    for scenario in scenarios:
        scenario["gherkin"] = "\n".join(scenario["gherkin"] or [])
    return scenarios


def _cap_info(repo_root, capability_id, path, components):
    text = path.read_text(encoding="utf-8") if path is not None else ""
    realizing = sorted(
        (c for c in components if capability_id in c["realizes"]),
        key=lambda c: c["id"],
    )
    return {
        "id": capability_id,
        "path": path,
        "text": text,
        "scenarios": _scenarios(text),
        "realizing": realizing,
        "drivers": sorted(_items(_frontmatter(text).get("drivers", ""))),
    }


def _capability(repo_root, capability_id):
    path = _products(repo_root).get(capability_id)
    if path is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    return _cap_info(repo_root, capability_id, path, _components(repo_root))


def _code_files(code_dir):
    files = []
    for f in code_dir.rglob("*"):
        rel = f.relative_to(code_dir)
        if "__pycache__" in rel.parts or f.name == ".provenance.json" or not f.is_file():
            continue
        files.append((rel.as_posix(), f))
    return sorted(files)


def _cap_file(repo_root, cap):
    return cap["path"].relative_to(repo_root).as_posix()


# --------------------------------------------------------------------------
# Running a test


class _Session:
    def __init__(self, renv, box, repo_root, cap):
        self.renv = renv
        self.box = box
        self.repo_root = repo_root
        self.cap = cap
        self.env = None

    def close(self):
        if self.env is not None:
            _get(self.env, "close")()

    def run(self, path):
        if self.env is None:
            self.env = self.renv.prepare_capability(self.cap["id"], self.repo_root)
        if not _get(self.env, "ok"):
            return _fail(_get(self.env, "failure_message"), True)
        code_dirs = [c["code_dir"] for c in self.cap["realizing"]]
        if not _get(self.box, "contained"):
            code = sorted(
                f.resolve()
                for d in code_dirs
                for _rel, f in _code_files(d)
                if f.suffix == ".py"
            )
            findings = self.renv.unsafe_signals(code + [(self.repo_root / path).resolve()])
            if findings:
                return _fail(_REFUSAL.format(findings[0]), True)
        env = dict(os.environ)
        env.update(_get(self.env, "env_for")(self.repo_root))
        env["PYTHONPATH"] = os.pathsep.join(
            [str(d) for d in code_dirs] + [str(_get(self.env, "plugin_dir"))]
        )
        env["HOTDOCS_CONTAINED"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        token = secrets.token_hex(16)
        inherited = os.environ.get("HOTDOCS_RUNS")
        env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
        cmd = list(_get(self.box, "prefix")()) + [
            _get(self.env, "interpreter"), "-m", "pytest", "-q", "-p", "no:cacheprovider",
            *_get(self.env, "pytest_args")(), str(path),
        ]
        return _pytest(self.renv, cmd, self.repo_root, env, token)


def _pytest(renv, cmd, cwd, env, token):
    try:
        proc = subprocess.Popen(
            cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", start_new_session=True,
        )
    except OSError as exc:
        return _fail(f"failed to start: {exc}")
    timed_out = False
    try:
        out, _err = proc.communicate(timeout=_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        if proc.poll() is None:
            renv.kill_tree(proc.pid)
        renv.end_marked(token, proc.pid)
    if timed_out:
        proc.communicate()
        return _fail("timed out", True)
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    if proc.returncode == 0 and re.search(r"\b\d+ passed\b", last):
        return {"result": "pass"}
    return _fail(last or f"exit code {proc.returncode}")


def _overall(entries):
    results = [e["result"] for e in entries]
    if "fail" in results or not results:
        return "fail"
    if all(r == "skipped" for r in results):
        return "skipped"
    return "pass"


def _run(repo_root, caps, fields_for):
    renv = _load(repo_root, _RUN_ENVIRONMENT, "run_environment")
    box = renv.containment()
    report = {}
    for cap in caps:
        session = _Session(renv, box, repo_root, cap)
        try:
            entries = [
                {"id": sc["id"], "kind": sc["kind"], **fields_for(session, cap, sc)}
                for sc in cap["scenarios"]
            ]
        finally:
            session.close()
        report[cap["id"]] = {"overall": _overall(entries), "scenarios": entries}
    return report


# --------------------------------------------------------------------------
# Dispatch by kind


def _compile(repo_root, cap, sc):
    compiler = _load(repo_root, _CRITERION_COMPILER, "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id=sc["id"], covers=sc["covers"], kind=sc["kind"],
        gherkin=sc["gherkin"], file=_cap_file(repo_root, cap),
    )
    return compiler.compile_criterion(parsed, surface=None)


def _compiled(session, cap, sc):
    result = _compile(session.repo_root, cap, sc)
    if _get(result, "status") == "error":
        return _fail(_get(result, "message"))
    rel = f"verification/capabilities/{cap['id']}/compiled/" + _test_name(sc["id"])
    _write(session.repo_root / rel, _get(result, "source"))
    return session.run(rel)


def _generated(session, bundle, test_author):
    if test_author is None:
        return _fail("no test_author")
    outcome = test_author(bundle)
    error = _get(outcome, "model_call_error")
    if error:
        return _fail(f"{_get(error, 'category')}: {_get(error, 'message')}", True)
    file = _get(outcome, "file")
    if not file:
        return _fail(_get(outcome, "reason") or "no test file")
    path = str(_get(file, "path"))
    parts = Path(path)
    if parts.is_absolute() or parts.parts[:1] != ("verification",) or ".." in parts.parts:
        return _fail(path)
    _write(session.repo_root / parts, _get(file, "content"))
    return session.run(path)


def _judged(bundle, judge):
    if judge is None:
        return {"result": "skipped"}
    outcome = judge(bundle)
    result = _get(outcome, "result", _get(outcome, "verdict", outcome))
    entry = {"result": result, "rationale": _get(outcome, "rationale")}
    if result == "fail" and _get(outcome, "environment") is True:
        entry["environment"] = True
    return entry


def _dispatch(judge, test_author):
    def fields(session, cap, sc):
        if sc["kind"] == "compiled":
            return _compiled(session, cap, sc)
        bundle = {
            "capability_id": cap["id"],
            "scenario_id": sc["id"],
            "covers": sc["covers"],
            "kind": sc["kind"],
            "gherkin": sc["gherkin"],
            "file": _cap_file(session.repo_root, cap),
        }
        if sc["kind"] == "generated-test":
            return _generated(session, bundle, test_author)
        return _judged(bundle, judge)
    return fields


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root)
    radius = set(blast_radius)
    components = _components(repo_root)
    cap_ids = sorted({p for c in components if c["id"] in radius for p in c["realizes"]})
    products = _products(repo_root)
    caps = [_cap_info(repo_root, p, products.get(p), components) for p in cap_ids]
    return _run(repo_root, caps, _dispatch(judge, test_author))


# --------------------------------------------------------------------------
# Built callables


def _interface_text(cap):
    parts = []
    for component in cap["realizing"]:
        parts.append(f"## {component['id']}\n")
        idir = component["spec_dir"] / "interface"
        parts.extend(f.read_text(encoding="utf-8") for f in sorted(idir.rglob("*.md")))
    return "".join(parts)


def _criterion_hash(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys}, sort_keys=True, ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _build_test_author(repo_root, cap, model, seed, llm_backend, set_aside):
    def author(bundle):
        scenario_id = bundle["scenario_id"]
        testing = ""
        for name in cap["drivers"]:
            rel = Path("gen") / f"driver-{name}" / f"driver_{name.replace('-', '_')}.py"
            path = repo_root / rel
            if not path.is_file():
                path = _tool_root() / rel
            if not path.is_file():
                return {"model_call_error": None, "file": None,
                        "reason": f"unknown test driver: {name}"}
            adapter = _load_path(path.stem, path)
            testing += (
                "\n## Test driver: " + name + "\n\n"
                + _get(adapter.guidance(), "test_author").strip()
            )
        glossary = repo_root / "specs" / "glossary.md"
        criterion_bundle = {
            "component_id": f"capabilities/{cap['id']}",
            "criterion_id": scenario_id,
            "covers": bundle["covers"],
            "criterion_text": bundle["gherkin"],
            "requirement_text": cap["text"],
            "interface": _interface_text(cap),
            "glossary": glossary.read_text(encoding="utf-8") if glossary.is_file() else "",
            "dependency_interfaces": {},
            "module_names": [c["slug"].replace("-", "_") for c in cap["realizing"]],
            "testing": testing,
        }
        rel = _committed_path(cap["id"], scenario_id)
        committed = repo_root / rel
        if scenario_id not in set_aside and committed.is_file():
            content = committed.read_text(encoding="utf-8")
            header = "# hotdocs-criterion: sha256:" + _criterion_hash(criterion_bundle)
            if content.split("\n", 1)[0] == header:
                return {"model_call_error": None, "file": {"path": rel, "content": content}}
        test_author = _load(repo_root, _TEST_AUTHOR, "test_author")
        return test_author.author_test(
            criterion_bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend
        )
    return author


def _judge_json(text):
    lines = text.splitlines()
    fences = [i for i, line in enumerate(lines) if line.startswith("```")]
    if fences:
        return "\n".join(lines[fences[0] + 1:(fences + [len(lines)])[1]])
    return text.strip()


def _unavailable(reason):
    return {"result": "fail", "rationale": f"judge unavailable: {reason}"}


def _build_judge(repo_root, cap, model, llm_backend):
    def judge(bundle):
        code = "".join(
            f"\n--- {component['id']}: {rel} ---\n"
            + f.read_text(encoding="utf-8", errors="replace")
            for component in cap["realizing"]
            for rel, f in _code_files(component["code_dir"])
        )
        prompt = (
            "You are judging whether a system satisfies a capability scenario.\n\n"
            f"Covers: {bundle['covers']}\n\n"
            f"Scenario (Gherkin):\n{bundle['gherkin']}\n\n"
            f"The code of every component realizing the capability:\n{code}\n\n"
            'Reply with JSON only: {"result": "pass" | "fail", "rationale": "..."}\n'
        )
        llm = _load(repo_root, _LLM_ENDPOINT, "llm_endpoint")
        response = llm.complete(prompt, model, backend=llm_backend)
        error = _get(response, "model_call_error")
        if error:
            verdict = _unavailable(f"{_get(error, 'category')}: {_get(error, 'message')}")
            verdict["environment"] = True
            return verdict
        try:
            parsed = json.loads(_judge_json(_get(response, "text")))
        except ValueError:
            return _unavailable("reply is not JSON")
        result = parsed.get("result") if isinstance(parsed, dict) else None
        if result not in ("pass", "fail"):
            return _unavailable(f"result is {json.dumps(result)}")
        return {"result": result, "rationale": parsed.get("rationale")}
    return judge


# --------------------------------------------------------------------------
# Provenance


def _content_hash(cap):
    digest = hashlib.sha256()
    digest.update(cap["path"].read_bytes() + b"\0")
    for component in cap["realizing"]:
        digest.update(component["id"].encode("utf-8") + b"\0")
        for rel, f in _code_files(component["code_dir"]):
            digest.update(rel.encode("utf-8") + b"\0")
            digest.update(f.read_bytes() + b"\0")
    return "sha256:" + digest.hexdigest()


def _environment(renv, capability_id, repo_root):
    env = renv.prepare_capability(capability_id, repo_root)
    versions = {"python": next(
        (_get(a, "versions") or {} for a in _get(env, "assets") if _get(a, "kind") == "python"),
        {},
    )}
    for driver in _get(env, "drivers"):
        versions[_get(driver, "name")] = _get(driver, "versions") or {}
    _get(env, "close")()
    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock_sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest() if lock.is_file() else None
    return {"lockfile_sha256": lock_sha, "versions": versions}


def _read_record(repo_root, capability_id):
    try:
        data = json.loads(_record_path(repo_root, capability_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _recorded_entries(record, capability_id):
    try:
        return list(record["capability_scenario_report"][capability_id]["scenarios"])
    except (KeyError, TypeError):
        return None


def _miss_reason(record, key, capability_id):
    if record is None:
        return "no record"
    if record.get("gate_version") != GATE_VERSION:
        return "gate version differs"
    if record.get("content_hash") != key["content_hash"]:
        return "content differs"
    model = record.get("model")
    if isinstance(model, str) and (not model.strip() or model.startswith("-")):
        return "model is not a model id"
    entries = _recorded_entries(record, capability_id) or []
    if any(isinstance(e, dict) and e.get("environment") is True for e in entries):
        return "environment failure recorded"
    if record.get("environment") != key["environment"]:
        return "environment differs"
    return None


def _show(value):
    return value if isinstance(value, str) else json.dumps(value)


def _environment_changes(old, new):
    old = old if isinstance(old, dict) else {}
    changes = []
    if old.get("lockfile_sha256") != new["lockfile_sha256"]:
        changes.append("python: lockfile changed")
    old_versions = old.get("versions") or {}
    new_versions = new["versions"]
    missing = object()
    for name in sorted(set(old_versions) | set(new_versions)):
        a = old_versions.get(name, {})
        b = new_versions.get(name, {})
        for k in sorted(set(a) | set(b)):
            va = a.get(k, missing)
            vb = b.get(k, missing)
            if va == vb:
                continue
            if isinstance(va, dict) and isinstance(vb, dict):
                for p in sorted(set(va) | set(vb)):
                    if p in va and p in vb:
                        if va[p] != vb[p]:
                            changes.append(f"{name}: {p} {_show(va[p])} -> {_show(vb[p])}")
                    elif p in vb:
                        changes.append(f"{name}: {p} added ({_show(vb[p])})")
                    else:
                        changes.append(f"{name}: {p} removed ({_show(va[p])})")
            elif isinstance(va, str) and isinstance(vb, str):
                changes.append(f"{name}: {k} {va} -> {vb}")
            else:
                changes.append(f"{name}: {k} changed")
    return changes


def _check(cap, repo_root):
    renv = _load(repo_root, _RUN_ENVIRONMENT, "run_environment")
    key = {
        "content_hash": _content_hash(cap),
        "environment": _environment(renv, cap["id"], repo_root),
    }
    record = _read_record(repo_root, cap["id"])
    reason = _miss_reason(record, key, cap["id"])
    changes = (
        _environment_changes(record.get("environment"), key["environment"])
        if reason == "environment differs" else []
    )
    result = {
        "hit": reason is None,
        "reason": reason,
        "capability_scenario_report": record["capability_scenario_report"] if reason is None else None,
        "environment_changes": changes,
    }
    return result, key, record


def check_capability_provenance(capability_id, repo_root):
    repo_root = Path(repo_root)
    cap = _capability(repo_root, capability_id)
    return _check(cap, repo_root)[0]


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):
    repo_root = Path(repo_root)
    cap = _capability(repo_root, capability_id)
    result, key, record = _check(cap, repo_root)
    if result["hit"] and not rerun:
        return result
    if model is None:
        raise ModelRequiredError(f"a model is required to run {capability_id}'s scenarios")
    set_aside = set()
    if rerun:
        set_aside = {
            e.get("id") for e in _recorded_entries(record, capability_id) or []
            if e.get("result") == "fail" and e.get("environment") is not True
        }
    report = _run(repo_root, [cap], _dispatch(
        _build_judge(repo_root, cap, model, llm_backend),
        _build_test_author(repo_root, cap, model, seed, llm_backend, set_aside),
    ))
    fresh = {
        "capability_id": capability_id,
        "gate_version": GATE_VERSION,
        "content_hash": key["content_hash"],
        "environment": key["environment"],
        "realizing_components": sorted(c["id"] for c in cap["realizing"]),
        "capability_scenario_report": report,
        "model": model,
        "seed": seed,
    }
    _write(_record_path(repo_root, capability_id), json.dumps(fresh, sort_keys=True, indent=2) + "\n")
    return {
        "hit": False,
        "reason": "rerun requested" if result["hit"] else result["reason"],
        "capability_scenario_report": report,
        "environment_changes": result["environment_changes"],
    }


# --------------------------------------------------------------------------
# Re-running committed tests


def _rerun_fields(recorded):
    def fields(session, cap, sc):
        if sc["kind"] == "generated-test":
            rel = _committed_path(cap["id"], sc["id"])
            if not (session.repo_root / rel).is_file():
                return _fail("no committed test")
            return session.run(rel)
        if sc["kind"] == "compiled":
            result = _compile(session.repo_root, cap, sc)
            if _get(result, "status") == "error":
                return _fail(_get(result, "message"))
            tmp = Path(tempfile.mkdtemp())
            try:
                test = tmp / _test_name(sc["id"])
                test.write_text(_get(result, "source"), encoding="utf-8")
                return session.run(str(test))
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        if sc["id"] in recorded:
            return {**recorded[sc["id"]], "recorded": True}
        return _fail("no recorded verdict")
    return fields


def rerun_capability_scenarios(capability_id, repo_root):
    repo_root = Path(repo_root)
    cap = _capability(repo_root, capability_id)
    entries = _recorded_entries(_read_record(repo_root, capability_id), capability_id) or []
    recorded = {e["id"]: e for e in entries}
    return _run(repo_root, [cap], _rerun_fields(recorded))
