# hotdocs-criterion: sha256:ea222e80cb41d0532acff6dc4dcde6ffc4812d0a7971a99173a0dc0512ffdaab
import json
import sys
from pathlib import Path

import capability_scenario_verifier


MODEL = "claude-sonnet-5"
CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
PASSING_CONTENT = "def test_x():\n    assert True\n"
FAILING_CONTENT = "def test_x():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_key(value, name):
    if isinstance(value, dict):
        return name in value
    return getattr(value, name, None) is not None


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def plant_python_adapter(repo_root, ok=True, reason=""):
    if ok:
        source = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    else:
        source = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": " + repr(reason) + ", \"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def plant_test_author(repo_root, error=None, content=PASSING_CONTENT):
    source = (
        "from pathlib import Path\n"
        "\n"
        "ERROR = " + repr(error) + "\n"
        "CONTENT = " + repr(content) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    criterion_id = bundle.get(\"criterion_id\") if isinstance(bundle, dict) else getattr(bundle, \"criterion_id\", None)\n"
        "    component_id = bundle.get(\"component_id\", \"\") if isinstance(bundle, dict) else getattr(bundle, \"component_id\", \"\")\n"
        "    file = None\n"
        "    if ERROR is None and CONTENT is not None:\n"
        "        file = {\"path\": PATH, \"content\": CONTENT}\n"
        "        if repo_root is not None:\n"
        "            target = Path(repo_root) / PATH\n"
        "            target.parent.mkdir(parents=True, exist_ok=True)\n"
        "            target.write_text(CONTENT)\n"
        "    return {\n"
        "        \"component_id\": component_id,\n"
        "        \"criterion_id\": criterion_id,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": file,\n"
        "        \"model_call_error\": ERROR,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", source)


def plant_llm_endpoint(repo_root, text="{\"result\": \"pass\", \"rationale\": \"ok\"}", error=None):
    source = (
        "TEXT = " + repr(text) + "\n"
        "ERROR = " + repr(error) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    if ERROR is not None:\n"
        "        return {\"text\": None, \"model\": model, \"backend\": \"fake\", \"model_call_error\": ERROR}\n"
        "    return {\"text\": TEXT, \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", source)


def build_corpus(repo_root, kind):
    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A widget.\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "def value():\n    return 1\n")
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When its value is read\n"
        "Then the value is 1\n"
        "```\n",
    )


def entry_of(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    cap = field(report, CAP_ID) if not isinstance(report, dict) else report[CAP_ID]
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    return report, scenarios[0]


def read_record(repo_root):
    path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    assert path.is_file()
    return json.loads(path.read_text())


def test_generated_test_model_call_error_is_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, "generated-test")
    plant_python_adapter(repo_root)
    plant_llm_endpoint(repo_root)
    plant_test_author(
        repo_root,
        error={"category": "auth", "message": "401 from backend"},
        content=None,
    )

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, model=MODEL)

    assert field(result, "hit") is False
    report, entry = entry_of(result)
    assert field(entry, "id") == SCENARIO_ID
    assert field(entry, "result") == "fail"
    assert field(entry, "environment") is True

    record = read_record(repo_root)
    rec_report = record["capability_scenario_report"]
    rec_entry = rec_report[CAP_ID]["scenarios"][0]
    assert rec_entry["result"] == "fail"
    assert rec_entry["environment"] is True
    if isinstance(report, dict):
        assert rec_report == json.loads(json.dumps(report))

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is False


def test_environment_not_ok_is_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, "generated-test")
    plant_python_adapter(repo_root, ok=False, reason="no interpreter")
    plant_llm_endpoint(repo_root)
    plant_test_author(repo_root)

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, model=MODEL)

    _, entry = entry_of(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "no interpreter"
    assert field(entry, "environment") is True


def test_llm_judge_model_call_error_is_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, "llm-judge")
    plant_python_adapter(repo_root)
    plant_test_author(repo_root)
    plant_llm_endpoint(repo_root, error={"category": "timeout", "message": "slow"})

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, model=MODEL)

    _, entry = entry_of(result)
    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "fail"
    assert field(entry, "environment") is True

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is False


def test_llm_judge_unparseable_reply_is_not_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, "llm-judge")
    plant_python_adapter(repo_root)
    plant_test_author(repo_root)
    plant_llm_endpoint(repo_root, text="not json")

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, model=MODEL)

    _, entry = entry_of(result)
    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "fail"
    assert not has_key(entry, "environment")


def test_generated_test_assertion_failure_is_not_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, "generated-test")
    plant_python_adapter(repo_root)
    plant_llm_endpoint(repo_root)
    plant_test_author(repo_root, content=FAILING_CONTENT)

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, model=MODEL)

    _, entry = entry_of(result)
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "fail"
    assert not has_key(entry, "environment")

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True