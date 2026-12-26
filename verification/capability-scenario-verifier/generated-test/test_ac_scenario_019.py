# hotdocs-criterion: sha256:7d5c28ec6d7b7506f55d25d4d93e39751201a19306d1eb24d6d1c0e0d9e48930
import importlib.util
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
PASSING_TEST = "def test_x():\n    assert True\n"
FAILING_TEST = "def test_x():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def to_plain(value):
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "to_dict"):
        return to_plain(value.to_dict())
    return to_plain(vars(value))


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(root, kind, author_error=None, test_content=PASSING_TEST,
               provision_ok=True):
    root.mkdir(parents=True, exist_ok=True)
    write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(root / "gen" / "foo" / "foo.py", "def f():\n    return 1\n")
    write(
        root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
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
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )
    if provision_ok:
        adapter = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, "
            "\"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    else:
        adapter = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": " + repr("no interpreter")
            + ", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": None}\n"
        )
    write(root / "gen" / "kind-python" / "kind_python.py", adapter)

    author_log = root / "author_calls.log"
    write(
        root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(author_log)) + "\n"
        "ERROR = " + repr(author_error) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, \"a\") as handle:\n"
        "        handle.write(str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    if ERROR is not None:\n"
        "        file = None\n"
        "    else:\n"
        "        file = {\"path\": PATH, \"content\": CONTENT}\n"
        "    return {\n"
        "        \"component_id\": None,\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": file,\n"
        "        \"model_call_error\": ERROR,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    endpoint_log = root / "endpoint_calls.log"
    write(
        root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(endpoint_log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, \"a\") as handle:\n"
        "        handle.write(\"call\\n\")\n"
        "    if backend is not None:\n"
        "        return backend(prompt, model, **params)\n"
        "    return {\"text\": " + repr('{"result": "pass", "rationale": "ok"}')
        + ", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )
    return root


def report_of(result):
    return to_plain(field(result, "capability_scenario_report"))


def entry_of(result):
    report = report_of(result)
    scenarios = report[CAP_ID]["scenarios"]
    matches = [s for s in scenarios if s["id"] == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return matches[0]


def record_of(repo_root):
    path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    assert path.is_file()
    return json.loads(path.read_text(encoding="utf-8"))


def load_run_environment():
    live = (Path(capability_scenario_verifier.__file__).resolve().parents[1]
            / "llm-endpoint").resolve().parents[1]
    base = live / "gen" / "run-environment"
    path = base / "run_environment.py"
    if not path.is_file():
        path = base / "run_environment" / "__init__.py"
    return load_module(path, "run_environment")


def test_author_model_call_error_is_environment_failure(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo", "generated-test",
        author_error={"category": "auth", "message": "401 from backend"},
    )
    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")

    log = repo_root / "author_calls.log"
    assert log.is_file()
    assert SCENARIO_ID in log.read_text(encoding="utf-8").splitlines()

    entry = entry_of(result)
    assert entry["result"] == "fail"
    assert entry.get("environment") is True
    assert entry.get("reason") == "auth: 401 from backend"

    record = record_of(repo_root)
    assert record["capability_scenario_report"] == report_of(result)

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is False


def test_environment_not_ok_is_environment_failure(tmp_path):
    repo_root = build_repo(tmp_path / "repo", "generated-test", provision_ok=False)

    run_environment = load_run_environment()
    env = run_environment.prepare_capability(CAP_ID, repo_root)
    try:
        assert field(env, "ok") is False
        failure_message = field(env, "failure_message")
    finally:
        env.close()

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    entry = entry_of(result)
    assert entry["result"] == "fail"
    assert entry.get("environment") is True
    assert "no interpreter" in entry.get("reason")
    assert entry.get("reason") == failure_message


def test_judge_model_call_error_is_environment_failure(tmp_path):
    repo_root = build_repo(tmp_path / "repo", "llm-judge")
    calls = []

    def backend(prompt, model, **params):
        calls.append(model)
        return {"text": None, "model": model, "backend": "fake",
                "model_call_error": {"category": "timeout", "message": "slow"}}

    result = capability_scenario_verifier.run_capability_gates(
        CAP_ID, repo_root, "m", llm_backend=backend)
    assert calls

    entry = entry_of(result)
    assert entry["result"] == "fail"
    assert entry.get("environment") is True

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is False


def test_judge_unparseable_reply_is_not_environment(tmp_path):
    repo_root = build_repo(tmp_path / "repo", "llm-judge")
    calls = []

    def backend(prompt, model, **params):
        calls.append(model)
        return {"text": "not json", "model": model, "backend": "fake",
                "model_call_error": None}

    result = capability_scenario_verifier.run_capability_gates(
        CAP_ID, repo_root, "m", llm_backend=backend)
    assert calls

    entry = entry_of(result)
    assert entry["result"] == "fail"
    assert "environment" not in entry


def test_failing_assertion_is_not_environment_and_record_hits(tmp_path):
    repo_root = build_repo(tmp_path / "repo", "generated-test",
                           test_content=FAILING_TEST)
    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")

    entry = entry_of(result)
    assert entry["result"] == "fail"
    assert "environment" not in entry

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True