# hotdocs-criterion: sha256:d52fcc19178f21172d1cc7829a271df90f459f86de8297871b2e9946efc95bf7
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_REL_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, log_path):
    # Planted python adapter, as the test spec gives it.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing component.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n"
        "    return 1\n",
    )

    # The capability with exactly one scenario.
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

    # A failing test the fake test-author produces: an assertion failure,
    # produced by the test itself, not by the environment.
    failing_content = "def test_x():\n    assert 1 == 2\n"

    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "TEST_PATH = " + repr(TEST_REL_PATH) + "\n"
        "TEST_CONTENT = " + repr(failing_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': TEST_PATH, 'content': TEST_CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _cap_report(report):
    assert report is not None
    if isinstance(report, dict):
        assert CAP_ID in report
        return report[CAP_ID]
    return getattr(report, CAP_ID)


def test_ac_scenario_012(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    _build_repo(repo_root, log_path)

    record_path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    assert not record_path.exists()

    # --- Fresh run whose only scenario's test fails an assertion.
    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    cap = _cap_report(report)
    assert field(cap, "overall") == "fail"
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == SCENARIO_ID
    assert field(entry, "result") == "fail"
    # The failure came from the test, not the environment.
    env_flag = entry.get("environment") if isinstance(entry, dict) else getattr(entry, "environment", None)
    assert env_flag is not True

    # The fake test-author really ran for that fresh run.
    assert any(line.startswith("author_test") for line in _log_lines(log_path))

    # The record exists, holding that failing report.
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    recorded = record["capability_scenario_report"]
    assert CAP_ID in recorded
    assert recorded[CAP_ID]["overall"] == "fail"
    assert len(recorded[CAP_ID]["scenarios"]) == 1
    assert recorded[CAP_ID]["scenarios"][0]["id"] == SCENARIO_ID
    assert recorded[CAP_ID]["scenarios"][0]["result"] == "fail"
    assert recorded[CAP_ID]["scenarios"][0].get("environment") is not True
    assert json.loads(json.dumps(report, default=lambda o: o.__dict__)) == recorded

    record_bytes = record_path.read_bytes()

    # --- With that record and unchanged code: no fake may be called from here on.
    log_path.write_text("", encoding="utf-8")

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True
    assert field(check, "reason") is None
    assert field(_cap_report(field(check, "capability_scenario_report")), "overall") == "fail"

    again = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    assert field(again, "hit") is True
    assert field(again, "reason") is None
    assert field(_cap_report(field(again, "capability_scenario_report")), "overall") == "fail"

    # A recorded failure is neither hidden nor re-run.
    assert _log_lines(log_path) == []
    assert record_path.read_bytes() == record_bytes