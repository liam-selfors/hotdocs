# hotdocs-criterion: sha256:e8a0e63587847880db888a0e7a0da342ff37641b18761f36ea4325161e6d13ae
import json
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


OK_ADAPTER = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def failing_adapter(reason):
    return (
        "def provision(repo_root):\n"
        "    return {\"ok\": False, \"reason\": " + repr(reason) + ", \"versions\": {},\n"
        "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
    )


def fake_test_author_source(file_value, error_value):
    return (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": " + repr(file_value) + ",\n"
        "        \"model_call_error\": " + repr(error_value) + ",\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


def fake_llm_endpoint_source(text_value, error_value):
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\n"
        "        \"text\": " + repr(text_value) + ",\n"
        "        \"model\": model,\n"
        "        \"backend\": \"fake\",\n"
        "        \"model_call_error\": " + repr(error_value) + ",\n"
        "    }\n"
    )


def build_repo(repo_root, kind, adapter_source=OK_ADAPTER):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A component.\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_source)


def plant_test_author(repo_root, file_value, error_value):
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        fake_test_author_source(file_value, error_value),
    )


def plant_llm_endpoint(repo_root, text_value, error_value):
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        fake_llm_endpoint_source(text_value, error_value),
    )


def the_entry(result):
    report = field(result, "capability_scenario_report")
    cap = field(report, CAP_ID)
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == SCENARIO_ID
    return entry


def read_record(repo_root):
    path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    assert path.is_file()
    return json.loads(path.read_text(encoding="utf-8"))


def test_test_author_model_call_error_is_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test")
    plant_test_author(repo_root, None, {"category": "auth", "message": "401 from backend"})

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    entry = the_entry(result)
    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True

    record = read_record(repo_root)
    rec_entry = record["capability_scenario_report"][CAP_ID]["scenarios"][0]
    assert rec_entry["id"] == SCENARIO_ID
    assert rec_entry["result"] == "fail"
    assert rec_entry.get("environment") is True
    assert rec_entry.get("reason") == field(entry, "reason")

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is False


def test_environment_not_ok_is_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test", failing_adapter("no interpreter"))
    plant_test_author(
        repo_root,
        {"path": TEST_PATH, "content": "def test_x():\n    assert True\n"},
        None,
    )

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    entry = the_entry(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "no interpreter"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True


def test_judge_model_call_error_is_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "llm-judge")
    plant_llm_endpoint(repo_root, None, {"category": "timeout", "message": "slow"})

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    entry = the_entry(result)
    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is False


def test_judge_unparseable_reply_is_not_environment_failure(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "llm-judge")
    plant_llm_endpoint(repo_root, "not json", None)

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    entry = the_entry(result)
    assert field(entry, "result") == "fail"
    if isinstance(entry, dict):
        assert "environment" not in entry
    else:
        assert getattr(entry, "environment", None) is None


def test_assertion_failure_is_not_environment_failure_and_is_reusable(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test")
    plant_test_author(
        repo_root,
        {"path": TEST_PATH, "content": "def test_x():\n    assert False\n"},
        None,
    )

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    entry = the_entry(result)
    assert field(entry, "result") == "fail"
    if isinstance(entry, dict):
        assert "environment" not in entry
    else:
        assert getattr(entry, "environment", None) is None

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True