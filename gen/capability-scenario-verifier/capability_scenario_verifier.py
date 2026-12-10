"""Capability scenario verifier: runs product capability scenarios against
the real, fully assembled ``gen/`` output and records their provenance."""

import hashlib
import importlib.util
import json
import os
import re
import secrets
import signal
import subprocess
import sys
from pathlib import Path

GATE_VERSION = "capability_scenario_verifier@4.0.0"

_TIMEOUT_SECONDS = 120


class UnknownCapabilityError(ValueError):
    """No specs/product/*.md declares the requested capability id."""


class ModelRequiredError(ValueError):
    """A provenance miss needs a model to run the capability's scenarios."""


class _ScenarioFail(Exception):
    def __init__(self, reason, environment=False):
        super().__init__(reason)
        self.reason = reason
        self.environment = environment


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root():
    here = Path(__file__).resolve()
    return next(parent.parent for parent in here.parents if parent.name == "gen")


def _load_path(name, path, search_locations=None):
    spec = importlib.util.spec_from_file_location(
        name, str(path), submodule_search_locations=search_locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dep(repo_root, rel_dir, module_name):
    directory = Path(repo_root) / rel_dir
    if not directory.is_dir():
        directory = _tool_root() / rel_dir
    flat = directory / f"{module_name}.py"
    if flat.is_file():
        return _load_path(module_name, flat)
    package = directory / module_name
    return _load_path(module_name, package / "__init__.py", [str(package)])


def _frontmatter(text):
    fields = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            fields.setdefault(key.strip(), value.strip())
    return fields


def _list(value):
    inner = value.partition("[")[2].partition("]")[0]
    return [item.strip() for item in inner.split(",") if item.strip()]


def _test_name(scenario_id):
    return f"test_{scenario_id.lower().replace('-', '_')}.py"


def _components(repo_root):
    components = []
    for md in sorted((repo_root / "specs" / "components").glob("*/component.md")):
        fields = _frontmatter(md.read_text(encoding="utf-8"))
        slug = md.parent.name
        if fields.get("sealed") == "true":
            code_dir = repo_root / fields.get("source_path", "")
        else:
            code_dir = repo_root / "gen" / slug
        components.append(
            {
                "id": fields["id"],
                "slug": slug,
                "realizes": _list(fields.get("realizes", "")),
                "code_dir": code_dir,
            }
        )
    return sorted(components, key=lambda c: c["id"])


def _realizing(capability_id, components):
    return [c for c in components if capability_id in c["realizes"]]


def _find_product(capability_id, repo_root):
    for path in sorted((repo_root / "specs" / "product").glob("*.md")):
        if _frontmatter(path.read_text(encoding="utf-8")).get("id") == capability_id:
            return path
    return None


def _require_product(capability_id, repo_root):
    product = _find_product(capability_id, repo_root)
    if product is None:
        raise UnknownCapabilityError(f"unknown capability: {capability_id}")
    return product


def _parse_scenarios(text):
    sections = []
    current = None
    for line in text.splitlines():
        if line.startswith("### "):
            heading = line[4:].strip()
            current = None
            if heading.startswith("CS-"):
                current = {"id": heading.split()[0], "lines": []}
                sections.append(current)
        elif current is not None:
            current["lines"].append(line)
    return [_parse_scenario(s["id"], s["lines"]) for s in sections]


def _parse_scenario(scenario_id, lines):
    covers = ""
    kind = ""
    gherkin = []
    in_block = False
    for line in lines:
        stripped = line.strip()
        if in_block:
            if stripped.startswith("```"):
                break
            gherkin.append(line)
        elif stripped.startswith("```gherkin"):
            in_block = True
        elif stripped.startswith("Covers:"):
            covers = stripped[len("Covers:"):].strip()
        elif stripped.startswith("Kind:"):
            kind = stripped[len("Kind:"):].strip()
    return {"id": scenario_id, "covers": covers, "kind": kind, "gherkin": "\n".join(gherkin)}


def _code_files(code_dir):
    files = []
    for path in code_dir.rglob("*"):
        rel = path.relative_to(code_dir)
        if path.is_file() and "__pycache__" not in rel.parts:
            files.append((rel.as_posix(), path))
    return sorted(files)


# --------------------------------------------------------------------------
# Running a test
# --------------------------------------------------------------------------


def _kill(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _kill_tree(root_pid):
    out = subprocess.run(
        ["ps", "-eo", "pid=,ppid="], capture_output=True, text=True
    ).stdout
    children = {}
    for line in out.splitlines():
        pid, ppid = line.split()
        children.setdefault(int(ppid), []).append(int(pid))
    descendants = []
    stack = [root_pid]
    while stack:
        for child in children.get(stack.pop(), []):
            descendants.append(child)
            stack.append(child)
    for pid in descendants:
        _kill(pid)


def _process_runs():
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-E", "-x", "-o", "pid=,command="],
            capture_output=True, text=True, errors="replace",
        ).stdout
        for line in out.splitlines():
            pid, _, rest = line.strip().partition(" ")
            for word in rest.split():
                if word.startswith("HOTDOCS_RUNS="):
                    yield int(pid), word[len("HOTDOCS_RUNS="):]
        return
    uid = os.getuid()
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if entry.stat().st_uid != uid:
                continue
            data = (entry / "environ").read_bytes()
        except OSError:
            continue
        for item in data.split(b"\0"):
            if item.startswith(b"HOTDOCS_RUNS="):
                yield int(entry.name), item[len(b"HOTDOCS_RUNS="):].decode("utf-8", "replace")


def _kill_marked(token, run_pid):
    skip = {run_pid, os.getpid()}
    for pid, runs in list(_process_runs()):
        if pid not in skip and token in runs.split(":"):
            _kill(pid)


def _execute(cmd, cwd, env):
    token = secrets.token_hex(16)
    inherited = env.get("HOTDOCS_RUNS")
    env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, errors="replace",
        )
    except OSError as exc:
        return False, f"failed to start pytest: {exc}", False
    try:
        stdout, _ = proc.communicate(timeout=_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
        proc.kill()
        proc.communicate()
        _kill_marked(token, proc.pid)
        return False, "timed out", True
    _kill_marked(token, proc.pid)
    last = next((ln.strip() for ln in reversed(stdout.splitlines()) if ln.strip()), "")
    passed = re.search(r"\b(\d+) passed\b", last)
    if proc.returncode == 0 and passed and int(passed.group(1)) > 0:
        return True, None, False
    return False, last or f"pytest exited with code {proc.returncode}", False


class _Runner:
    def __init__(self, capability_id, repo_root, code_dirs):
        self.capability_id = capability_id
        self.repo_root = repo_root
        self.code_dirs = code_dirs
        self.env = None

    def run(self, rel_path):
        if self.env is None:
            run_environment = _load_dep(self.repo_root, "gen/run-environment", "run_environment")
            self.env = run_environment.prepare_capability(self.capability_id, self.repo_root)
        env = self.env
        if not _get(env, "ok"):
            return False, str(_get(env, "failure_message")), True
        run_env = dict(os.environ)
        run_env.update(_get(env, "env_for")(self.repo_root))
        run_env["PYTHONPATH"] = os.pathsep.join(
            [str(d) for d in self.code_dirs] + [str(_get(env, "plugin_dir"))]
        )
        cmd = [
            _get(env, "interpreter"), "-m", "pytest", "-q", "-p", "no:cacheprovider",
            *_get(env, "pytest_args")(), rel_path,
        ]
        return _execute(cmd, self.repo_root, run_env)

    def close(self):
        if self.env is not None:
            _get(self.env, "close")()


# --------------------------------------------------------------------------
# Dispatch
# --------------------------------------------------------------------------


def _produce_compiled(bundle, repo_root):
    compiler = _load_dep(repo_root, "pipeline/criterion-compiler", "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id=bundle["scenario_id"],
        covers=bundle["covers"],
        kind=bundle["kind"],
        gherkin=bundle["gherkin"],
        file=bundle["file"],
    )
    outcome = compiler.compile_criterion(parsed, surface=None)
    if _get(outcome, "status") == "error":
        raise _ScenarioFail(str(_get(outcome, "message")))
    rel_path = (
        f"verification/capabilities/{bundle['capability_id']}/compiled/"
        f"{_test_name(bundle['scenario_id'])}"
    )
    return rel_path, _get(outcome, "source")


def _produce_generated(bundle, test_author):
    if test_author is None:
        raise _ScenarioFail("no test_author")
    outcome = test_author(bundle)
    error = _get(outcome, "model_call_error")
    if error:
        raise _ScenarioFail(f"{_get(error, 'category')}: {_get(error, 'message')}", True)
    file = _get(outcome, "file")
    if not file:
        raise _ScenarioFail("test_author returned no file")
    path = str(_get(file, "path"))
    parts = Path(path).parts
    if Path(path).is_absolute() or parts[:1] != ("verification",) or ".." in parts:
        raise _ScenarioFail(path)
    return path, _get(file, "content")


def _judge_outcome(outcome):
    if isinstance(outcome, dict):
        return (
            outcome.get("result", outcome.get("verdict")),
            outcome.get("rationale"),
            outcome.get("environment"),
        )
    return outcome, None, None


def _dispatch(bundle, repo_root, runner, judge, test_author):
    kind = bundle["kind"]
    entry = {"id": bundle["scenario_id"], "kind": kind}
    if kind == "llm-judge":
        if judge is None:
            entry["result"] = "skipped"
            return entry
        result, rationale, environment = _judge_outcome(judge(bundle))
        entry["result"] = result
        entry["rationale"] = rationale
        if result == "fail" and environment is True:
            entry["environment"] = True
        return entry
    try:
        if kind == "compiled":
            rel_path, content = _produce_compiled(bundle, repo_root)
        else:
            rel_path, content = _produce_generated(bundle, test_author)
        target = repo_root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        passed, reason, environment = runner.run(rel_path)
    except _ScenarioFail as fail:
        passed, reason, environment = False, fail.reason, fail.environment
    if passed:
        entry["result"] = "pass"
        return entry
    entry["result"] = "fail"
    entry["reason"] = reason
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


def _run_capability(capability_id, repo_root, product, realizing, judge, test_author):
    scenarios = [] if product is None else _parse_scenarios(product.read_text(encoding="utf-8"))
    runner = _Runner(capability_id, repo_root, [c["code_dir"] for c in realizing])
    entries = []
    try:
        for scenario in scenarios:
            bundle = {
                "capability_id": capability_id,
                "scenario_id": scenario["id"],
                "covers": scenario["covers"],
                "kind": scenario["kind"],
                "gherkin": scenario["gherkin"],
                "file": product.relative_to(repo_root).as_posix(),
            }
            entries.append(_dispatch(bundle, repo_root, runner, judge, test_author))
    finally:
        runner.close()
    return {"overall": _overall(entries), "scenarios": entries}


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root)
    components = _components(repo_root)
    radius = set(blast_radius)
    capability_ids = sorted(
        {cap for c in components if c["id"] in radius for cap in c["realizes"]}
    )
    report = {}
    for capability_id in capability_ids:
        report[capability_id] = _run_capability(
            capability_id,
            repo_root,
            _find_product(capability_id, repo_root),
            _realizing(capability_id, components),
            judge,
            test_author,
        )
    return report


# --------------------------------------------------------------------------
# Built callables (R-SCENARIO-007, R-SCENARIO-008)
# --------------------------------------------------------------------------


def _interface_text(repo_root, realizing):
    lines = []
    for component in realizing:
        lines.append(f"## {component['id']}")
        interface_dir = repo_root / "specs" / "components" / component["slug"] / "interface"
        files = sorted(
            (p.relative_to(interface_dir).as_posix(), p)
            for p in interface_dir.rglob("*.md") if p.is_file()
        )
        for _, path in files:
            lines.append(path.read_text(encoding="utf-8"))
    return "\n".join(lines)


def _driver_adapter(repo_root, name):
    module_name = f"driver_{name.replace('-', '_')}"
    rel = Path("gen") / f"driver-{name}" / f"{module_name}.py"
    for base in (repo_root, _tool_root()):
        if (base / rel).is_file():
            return _load_path(module_name, base / rel)
    raise _ScenarioFail(f"unknown test driver: {name}")


def _testing_text(repo_root, drivers):
    pieces = []
    for name in sorted(drivers):
        guidance = _driver_adapter(repo_root, name).guidance()
        pieces.append(
            "\n## Test driver: " + name + "\n\n" + _get(guidance, "test_author").strip()
        )
    return "".join(pieces)


def _criterion_hash(criterion_bundle):
    payload = {
        key: criterion_bundle[key]
        for key in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    }
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _build_test_author(repo_root, realizing, product_text, drivers, model, seed, llm_backend):
    interface = _interface_text(repo_root, realizing)
    glossary_path = repo_root / "specs" / "glossary.md"
    glossary = glossary_path.read_text(encoding="utf-8") if glossary_path.is_file() else ""
    module_names = [c["slug"].replace("-", "_") for c in realizing]

    def author(bundle):
        testing = _testing_text(repo_root, drivers)
        capability_id = bundle["capability_id"]
        criterion_bundle = {
            "component_id": f"capabilities/{capability_id}",
            "criterion_id": bundle["scenario_id"],
            "covers": bundle["covers"],
            "criterion_text": bundle["gherkin"],
            "requirement_text": product_text,
            "interface": interface,
            "glossary": glossary,
            "dependency_interfaces": {},
            "module_names": list(module_names),
            "testing": testing,
        }
        rel_path = (
            f"verification/capabilities/{capability_id}/generated-test/"
            f"{_test_name(bundle['scenario_id'])}"
        )
        committed = repo_root / rel_path
        if committed.is_file():
            content = committed.read_text(encoding="utf-8")
            marker = f"# hotdocs-criterion: sha256:{_criterion_hash(criterion_bundle)}"
            if content.split("\n", 1)[0] == marker:
                return {"model_call_error": None, "file": {"path": rel_path, "content": content}}
        test_author = _load_dep(repo_root, "gen/test-author", "test_author")
        return test_author.author_test(
            criterion_bundle, model, seed=seed, repo_root=repo_root, llm_backend=llm_backend
        )

    return author


def _judge_prompt(bundle, realizing):
    parts = [
        "You are judging whether a product capability scenario holds for the "
        "real, fully assembled code of the components that realize it.",
        "",
        f"Covers: {bundle['covers']}",
        "",
        "Scenario (Gherkin):",
        bundle["gherkin"],
        "",
        "Code of the realizing components:",
    ]
    for component in realizing:
        for rel, path in _code_files(component["code_dir"]):
            parts.append(f"### {component['id']}: {rel}")
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    parts.append("")
    parts.append(
        'Reply with JSON only: {"result": "pass" | "fail", "rationale": "..."}'
    )
    return "\n".join(parts)


def _unavailable(reason, environment=False):
    verdict = {"result": "fail", "rationale": f"judge unavailable: {reason}"}
    if environment:
        verdict["environment"] = True
    return verdict


def _parse_verdict(text):
    text = str(text)
    lines = text.splitlines()
    fences = [i for i, line in enumerate(lines) if line.startswith("```")]
    if fences:
        end = fences[1] if len(fences) > 1 else len(lines)
        body = "\n".join(lines[fences[0] + 1:end])
    else:
        body = text.strip()
    try:
        parsed = json.loads(body)
        result, rationale = parsed.get("result"), parsed.get("rationale")
    except (ValueError, AttributeError):
        return _unavailable("unparseable reply")
    if result not in ("pass", "fail"):
        return _unavailable(f"result {result!r} is not pass or fail")
    return {"result": result, "rationale": rationale}


def _build_judge(repo_root, realizing, model, llm_backend):
    def judge(bundle):
        prompt = _judge_prompt(bundle, realizing)
        endpoint = _load_dep(repo_root, "gen/llm-endpoint", "llm_endpoint")
        response = endpoint.complete(prompt, model, backend=llm_backend)
        error = _get(response, "model_call_error")
        if error:
            return _unavailable(
                f"{_get(error, 'category')}: {_get(error, 'message')}", environment=True
            )
        return _parse_verdict(_get(response, "text"))

    return judge


# --------------------------------------------------------------------------
# Provenance (R-SCENARIO-004, R-SCENARIO-006)
# --------------------------------------------------------------------------


def _versions(capability_id, repo_root):
    run_environment = _load_dep(repo_root, "gen/run-environment", "run_environment")
    env = run_environment.prepare_capability(capability_id, repo_root)
    try:
        versions = {"python": {}}
        for asset in _get(env, "assets") or []:
            if _get(asset, "kind") == "python":
                versions["python"] = _get(asset, "versions") or {}
        for driver in _get(env, "drivers") or []:
            versions[_get(driver, "name")] = _get(driver, "versions") or {}
    finally:
        _get(env, "close")()
    return versions


def _content_hash(capability_id, repo_root, product, realizing):
    digest = hashlib.sha256()
    digest.update(product.read_bytes() + b"\0")
    for component in realizing:
        digest.update(component["id"].encode("utf-8") + b"\0")
        for rel, path in _code_files(component["code_dir"]):
            if path.name != ".provenance.json":
                digest.update(rel.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    lock = repo_root / "environments" / "python" / "requirements.lock"
    if lock.is_file():
        digest.update(lock.read_bytes() + b"\0")
    versions = json.dumps(
        _versions(capability_id, repo_root), sort_keys=True, separators=(",", ":")
    )
    digest.update(versions.encode("utf-8") + b"\0")
    return "sha256:" + digest.hexdigest()


def _record_path(capability_id, repo_root):
    return repo_root / "verification" / "capabilities" / capability_id / ".provenance.json"


def _read_record(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _has_environment_failure(report):
    return any(
        _get(scenario, "environment") is True
        for capability in (report or {}).values()
        for scenario in (_get(capability, "scenarios") or [])
    )


def check_capability_provenance(capability_id, repo_root):
    repo_root = Path(repo_root)
    product = _require_product(capability_id, repo_root)
    miss = {"hit": False, "capability_scenario_report": None}
    record = _read_record(_record_path(capability_id, repo_root))
    if not isinstance(record, dict) or record.get("gate_version") != GATE_VERSION:
        return miss
    realizing = _realizing(capability_id, _components(repo_root))
    if record.get("content_hash") != _content_hash(capability_id, repo_root, product, realizing):
        return miss
    report = record.get("capability_scenario_report")
    if _has_environment_failure(report):
        return miss
    return {"hit": True, "capability_scenario_report": report}


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):
    repo_root = Path(repo_root)
    checked = check_capability_provenance(capability_id, repo_root)
    if checked["hit"]:
        return checked
    if model is None:
        raise ModelRequiredError(
            f"a model is required to run the scenarios of {capability_id}"
        )
    product = _require_product(capability_id, repo_root)
    realizing = _realizing(capability_id, _components(repo_root))
    product_text = product.read_text(encoding="utf-8")
    drivers = _list(_frontmatter(product_text).get("drivers", ""))
    test_author = _build_test_author(
        repo_root, realizing, product_text, drivers, model, seed, llm_backend
    )
    judge = _build_judge(repo_root, realizing, model, llm_backend)
    report = {
        capability_id: _run_capability(
            capability_id, repo_root, product, realizing, judge, test_author
        )
    }
    record = {
        "capability_id": capability_id,
        "gate_version": GATE_VERSION,
        "content_hash": _content_hash(capability_id, repo_root, product, realizing),
        "realizing_components": sorted(c["id"] for c in realizing),
        "capability_scenario_report": report,
        "model": model,
        "seed": seed,
    }
    path = _record_path(capability_id, repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return {"hit": False, "capability_scenario_report": report}
