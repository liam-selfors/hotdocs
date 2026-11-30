# hotdocs-criterion: sha256:0c13fe9f2d50a23724f225320ee90ab8784fa5417a4e93c89f0440e649e77b4f
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"
GENERATED_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
FAILING_TEST = "def test_x():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, log_path):
    # Planted python adapter (test spec): no criterion depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A component realizing the capability.
    _write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    _write(repo_root / "gen" / "x" / "x.py", "def value():\n    return 1\n")

    # The capability, with exactly one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value\n"
        "When it is read\n"
        "Then it is one\n"
        "```\n",
    )

    # Fake test-author: authors a test that fails its own assertion.
    result_literal = (
        "{\"component_id\": None, "
        "\"criterion_id\": bundle[\"criterion_id\"], "
        "\"model\": model, "
        "\"seed\": seed, "
        "\"prompt_version\": \"v1\", "
        "\"cache_hit\": False, "
        "\"file\": {\"path\": " + repr(GENERATED_PATH) + ", \"content\": " + repr(FAILING_TEST) + "}, "
        "\"model_call_error\": None, "
        "\"repair_attempts\": 0, "
        "\"probe_findings\": []}"
    )
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as fh:\n"
        "        fh.write(\"author_test \" + str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    return " + result_literal + "\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as fh:\n"
        "        fh.write(\"complete\\n\")\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _report_entry(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = report[CAPABILITY_ID] if isinstance(report, dict) else getattr(report, CAPABILITY_ID)
    return entry


def _scenarios(entry):
    return list(field(entry, "scenarios"))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line.strip()]


def test_recorded_failing_report_is_a_hit_and_not_rerun(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)

    # --- Fresh run: the only scenario's test fails an assertion. ---
    first = capability_scenario_verifier.run_capability_gates(
        CAPABILITY_ID, repo_root, model="claude-sonnet-5", seed=0, llm_backend=None
    )

    assert field(first, "hit") is False
    first_entry = _report_entry(first)
    assert field(first_entry, "overall") == "fail"
    first_scenarios = _scenarios(first_entry)
    assert len(first_scenarios) == 1
    assert field(first_scenarios[0], "id") == SCENARIO_ID
    assert field(first_scenarios[0], "result") == "fail"
    # The failure is the test's own, not the environment's.
    sc0 = first_scenarios[0]
    env_flag = sc0.get("environment") if isinstance(sc0, dict) else getattr(sc0, "environment", None)
    assert env_flag is not True

    # The fake test author actually ran.
    assert any(line.startswith("author_test") for line in _read_log(log_path))

    record_path = repo_root / "verification" / "capabilities" / CAPABILITY_ID / ".provenance.json"
    assert record_path.is_file()
    record = json.loads(record_path.read_text())
    assert isinstance(record, dict)
    rec_entry = record["capability_scenario_report"][CAPABILITY_ID]
    assert rec_entry["overall"] == "fail"
    assert [s["id"] for s in rec_entry["scenarios"]] == [SCENARIO_ID]
    assert [s["result"] for s in rec_entry["scenarios"]] == ["fail"]

    # --- Unchanged code: check, then run with model None. ---
    log_path.write_text("")

    checked = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(checked, "hit") is True
    checked_entry = _report_entry(checked)
    assert field(checked_entry, "overall") == "fail"
    assert [field(s, "id") for s in _scenarios(checked_entry)] == [SCENARIO_ID]
    assert [field(s, "result") for s in _scenarios(checked_entry)] == ["fail"]

    gated = capability_scenario_verifier.run_capability_gates(CAPABILITY_ID, repo_root, model=None)
    assert field(gated, "hit") is True
    gated_entry = _report_entry(gated)
    assert field(gated_entry, "overall") == "fail"
    assert [field(s, "id") for s in _scenarios(gated_entry)] == [SCENARIO_ID]
    assert [field(s, "result") for s in _scenarios(gated_entry)] == ["fail"]

    # No fake module was called: the recorded failure was not re-run.
    assert _read_log(log_path) == []