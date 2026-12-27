# hotdocs-criterion: sha256:36413818d7671134677add361a354ec0ea2cb1cdc363c31d63158af932c40d8d
import importlib.util
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP = "P-X"
SCENARIO = "CS-X-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _adapter_source(ok=True, reason=""):
    if ok:
        body = (
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, "
            "\"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    else:
        body = (
            "    return {\"ok\": False, \"reason\": " + repr(reason) + ", \"versions\": {}, "
            "\"lockfile_sha256\": None,\n"
            "            \"interpreter\": None}\n"
        )
    return "import sys\n\n\ndef provision(repo_root):\n" + body


def _test_author_source(log_path, model_call_error, test_content):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "ERROR = " + repr(model_call_error) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'criterion_id': bundle['criterion_id'], 'model': model}) + '\\n')\n"
        "    cid = bundle['criterion_id']\n"
        "    if ERROR is not None:\n"
        "        file = None\n"
        "    else:\n"
        "        file = {'path': 'verification/capabilities/P-X/generated-test/test_'\n"
        "                + cid.lower().replace('-', '_') + '.py',\n"
        "                'content': CONTENT}\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': file,\n"
        "        'model_call_error': ERROR,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    if backend is not None:\n"
        "        return backend(prompt, model, **params)\n"
        "    return {'text': '{\"result\": \"pass\", \"rationale\": \"ok\"}', 'model': model,\n"
        "            'backend': 'fake', 'model_call_error': None}\n"
    )


def _build(tmp_path, kind, author_error=None, test_content="def test_x():\n    assert True\n",
           adapter_ok=True, adapter_reason=""):
    repo = tmp_path / "repo"
    repo.mkdir()
    _write(
        repo / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(repo / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")
    _write(
        repo / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a foo value\n"
        "When the value is read\n"
        "Then it is one\n"
        "```\n",
    )
    _write(repo / "gen" / "kind-python" / "kind_python.py",
           _adapter_source(adapter_ok, adapter_reason))
    log_path = tmp_path / "author.log"
    _write(repo / "gen" / "test-author" / "test_author.py",
           _test_author_source(log_path, author_error, test_content))
    _write(repo / "gen" / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source())
    return repo, log_path


def _entry(result):
    report = field(result, "capability_scenario_report")
    cap = report[CAP] if isinstance(report, dict) else getattr(report, CAP)
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    entry = scenarios[0]
    if not isinstance(entry, dict):
        entry = dict(vars(entry))
    assert entry["id"] == SCENARIO
    return entry, report


def _record(repo):
    path = repo / "verification" / "capabilities" / CAP / ".provenance.json"
    assert path.is_file()
    return json.loads(path.read_text(encoding="utf-8"))


def _live_run_environment():
    gen_dir = Path(capability_scenario_verifier.__file__).resolve().parents[1]
    live = (gen_dir / "llm-endpoint").resolve().parents[1]
    base = live / "gen" / "run-environment"
    path = base / "run_environment.py"
    if not path.is_file():
        path = base / "run_environment" / "__init__.py"
    return load_module(path, "run_environment")


def test_test_author_model_call_error_is_environment_failure(tmp_path):
    repo, log_path = _build(
        tmp_path, "generated-test",
        author_error={"category": "auth", "message": "401 from backend"},
    )
    result = capability_scenario_verifier.run_capability_gates(CAP, repo, "m")
    assert log_path.is_file() and log_path.read_text(encoding="utf-8").strip()
    entry, report = _entry(result)
    assert entry["result"] == "fail"
    assert entry.get("environment") is True

    record = _record(repo)
    rec_entry = record["capability_scenario_report"][CAP]["scenarios"][0]
    assert rec_entry["id"] == SCENARIO
    assert rec_entry["result"] == "fail"
    assert rec_entry.get("environment") is True
    if isinstance(report, dict):
        assert record["capability_scenario_report"] == json.loads(json.dumps(report))

    check = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(check, "hit") is False


def test_provision_not_ok_is_environment_failure(tmp_path):
    repo, _ = _build(tmp_path, "generated-test", adapter_ok=False,
                     adapter_reason="no interpreter")
    result = capability_scenario_verifier.run_capability_gates(CAP, repo, "m")
    entry, _ = _entry(result)
    assert entry["result"] == "fail"
    assert entry.get("environment") is True
    reason = entry.get("reason")
    assert isinstance(reason, str) and "no interpreter" in reason

    run_environment = _live_run_environment()
    env = run_environment.prepare_capability(CAP, repo)
    try:
        assert field(env, "ok") is False
        assert reason == field(env, "failure_message")
    finally:
        env.close()


def test_judge_model_call_error_is_environment_failure(tmp_path):
    repo, _ = _build(tmp_path, "llm-judge")

    def backend(prompt, model, **params):
        return {"text": None, "model": model, "backend": "fake",
                "model_call_error": {"category": "timeout", "message": "slow"}}

    result = capability_scenario_verifier.run_capability_gates(
        CAP, repo, "m", llm_backend=backend)
    entry, _ = _entry(result)
    assert entry["kind"] == "llm-judge"
    assert entry["result"] == "fail"
    assert entry.get("environment") is True

    check = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(check, "hit") is False


def test_judge_unparseable_reply_is_not_environment_failure(tmp_path):
    repo, _ = _build(tmp_path, "llm-judge")

    def backend(prompt, model, **params):
        return {"text": "not json", "model": model, "backend": "fake",
                "model_call_error": None}

    result = capability_scenario_verifier.run_capability_gates(
        CAP, repo, "m", llm_backend=backend)
    entry, _ = _entry(result)
    assert entry["kind"] == "llm-judge"
    assert entry["result"] == "fail"
    assert "environment" not in entry


def test_failing_assertion_is_not_environment_failure(tmp_path):
    repo, log_path = _build(
        tmp_path, "generated-test",
        test_content="def test_x():\n    assert False\n",
    )
    result = capability_scenario_verifier.run_capability_gates(CAP, repo, "m")
    assert log_path.is_file() and log_path.read_text(encoding="utf-8").strip()
    entry, _ = _entry(result)
    assert entry["result"] == "fail"
    assert "environment" not in entry

    check = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(check, "hit") is True