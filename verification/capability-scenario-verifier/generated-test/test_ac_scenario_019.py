# hotdocs-criterion: sha256:24c0a25ca44ad2c497d1b1eba51b5c14df5941db778d2cb736c4eef18e01c500
import json
import sys
from pathlib import Path

import capability_scenario_verifier


P_ID = "P-X"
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
        result = {
            "ok": False,
            "reason": reason,
            "versions": {},
            "lockfile_sha256": None,
            "interpreter": None,
        }
        source = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return " + repr(result) + "\n"
        )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def plant_test_author(repo_root, model_call_error=None, content=None):
    file_value = None
    if content is not None:
        file_value = {"path": TEST_PATH, "content": content}
    result = {
        "component_id": "comp-foo",
        "criterion_id": SCENARIO_ID,
        "model": "m",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": file_value,
        "model_call_error": model_call_error,
        "repair_attempts": 0,
        "probe_findings": [],
    }
    source = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    result = " + repr(result) + "\n"
        "    if isinstance(bundle, dict) and bundle.get(\"criterion_id\"):\n"
        "        result[\"criterion_id\"] = bundle[\"criterion_id\"]\n"
        "    result[\"model\"] = model\n"
        "    result[\"seed\"] = seed\n"
        "    return result\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", source)


def plant_llm_endpoint(repo_root, text=None, model_call_error=None):
    if text is None and model_call_error is None:
        text = "{}"
    source = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": " + repr(text) + ", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": " + repr(model_call_error) + "}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", source)


def build_repo(repo_root, kind):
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
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a thing exists\n"
        "When the thing runs\n"
        "Then the thing works\n"
        "```\n",
    )


def only_entry(result):
    report = field(result, "capability_scenario_report")
    capability = report[P_ID] if isinstance(report, dict) else getattr(report, P_ID)
    scenarios = field(capability, "scenarios")
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == SCENARIO_ID
    return entry


def read_record(repo_root):
    path = repo_root / "verification" / "capabilities" / P_ID / ".provenance.json"
    assert path.is_file()
    return json.loads(path.read_text(encoding="utf-8"))


def test_generated_test_model_call_error_is_environment_fail_and_not_reused(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test")
    plant_python_adapter(repo_root)
    plant_test_author(
        repo_root,
        model_call_error={"category": "auth", "message": "401 from backend"},
        content=None,
    )
    plant_llm_endpoint(repo_root)

    result = capability_scenario_verifier.run_capability_gates(P_ID, repo_root, "m")
    entry = only_entry(result)
    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True

    record = read_record(repo_root)
    report = field(result, "capability_scenario_report")
    recorded_entry = record["capability_scenario_report"][P_ID]["scenarios"][0]
    assert recorded_entry["id"] == SCENARIO_ID
    assert recorded_entry["result"] == "fail"
    assert recorded_entry["environment"] is True
    if isinstance(report, dict):
        assert record["capability_scenario_report"] == json.loads(json.dumps(report))

    check = capability_scenario_verifier.check_capability_provenance(P_ID, repo_root)
    assert field(check, "hit") is False


def test_python_environment_not_ok_is_environment_fail_with_reason(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test")
    plant_python_adapter(repo_root, ok=False, reason="no interpreter")
    plant_test_author(repo_root, content="def test_x():\n    assert True\n")
    plant_llm_endpoint(repo_root)

    result = capability_scenario_verifier.run_capability_gates(P_ID, repo_root, "m")
    entry = only_entry(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "no interpreter"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True


def test_llm_judge_model_call_error_is_environment_fail_and_not_reused(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "llm-judge")
    plant_python_adapter(repo_root)
    plant_test_author(repo_root, content="def test_x():\n    assert True\n")
    plant_llm_endpoint(
        repo_root,
        text=None,
        model_call_error={"category": "timeout", "message": "slow"},
    )

    result = capability_scenario_verifier.run_capability_gates(P_ID, repo_root, "m")
    entry = only_entry(result)
    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True

    check = capability_scenario_verifier.check_capability_provenance(P_ID, repo_root)
    assert field(check, "hit") is False


def test_llm_judge_unparseable_reply_is_fail_without_environment(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "llm-judge")
    plant_python_adapter(repo_root)
    plant_test_author(repo_root, content="def test_x():\n    assert True\n")
    plant_llm_endpoint(repo_root, text="not json", model_call_error=None)

    result = capability_scenario_verifier.run_capability_gates(P_ID, repo_root, "m")
    entry = only_entry(result)
    assert field(entry, "result") == "fail"
    if isinstance(entry, dict):
        assert "environment" not in entry
    else:
        assert getattr(entry, "environment", None) is None


def test_generated_test_assertion_failure_is_fail_without_environment_and_reused(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "generated-test")
    plant_python_adapter(repo_root)
    plant_test_author(repo_root, content="def test_x():\n    assert False\n")
    plant_llm_endpoint(repo_root)

    result = capability_scenario_verifier.run_capability_gates(P_ID, repo_root, "m")
    entry = only_entry(result)
    assert field(entry, "result") == "fail"
    if isinstance(entry, dict):
        assert "environment" not in entry
    else:
        assert getattr(entry, "environment", None) is None

    check = capability_scenario_verifier.check_capability_provenance(P_ID, repo_root)
    assert field(check, "hit") is True