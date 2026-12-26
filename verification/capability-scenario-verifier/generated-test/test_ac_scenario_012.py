# hotdocs-criterion: sha256:a6c531d2d5c89ef10877cc6f52a0986e773d7721e3a2219b45ca791c339f86f9
import json
from pathlib import Path

import capability_scenario_verifier


CAP = "P-X"
SCENARIO = "CS-X-001"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
FAILING_TEST = "def test_x():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, log_path):
    # Planted python kind adapter.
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
        "# Foo\n",
    )
    _write(repo_root / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")

    # The capability with exactly one scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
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
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it is used\n"
        "Then it works\n"
        "```\n",
    )

    # Fake test-author: logs each call, returns a test that fails an assertion.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id') if isinstance(bundle, dict) else None,\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(TEST_PATH) + ", 'content': " + repr(FAILING_TEST) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint: logs each call.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _normalize(value):
    return json.loads(json.dumps(value))


def test_ac_scenario_012_recorded_failure_is_a_hit_and_not_rerun(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)

    # Fresh run: the only scenario's test fails an assertion.
    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert report is not None
    report = _normalize(report)
    assert list(report.keys()) == [CAP]
    assert report[CAP]["overall"] == "fail"
    scenarios = report[CAP]["scenarios"]
    assert len(scenarios) == 1
    assert scenarios[0]["id"] == SCENARIO
    assert scenarios[0]["result"] == "fail"
    # The failure was the test's, not the environment's.
    assert scenarios[0].get("environment") is not True

    # The fake test-author was actually used for the fresh run.
    assert any(line.startswith("author_test") for line in _read_log(log_path))

    # The record exists with that failing report.
    record_path = repo_root / "verification" / "capabilities" / CAP / ".provenance.json"
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    assert record["capability_scenario_report"] == report
    assert record["capability_scenario_report"][CAP]["overall"] == "fail"

    # Clear the call log; nothing below may call a fake.
    log_path.write_text("", encoding="utf-8")

    # Unchanged code: the check is a hit with the recorded failing report.
    check = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(check, "hit") is True
    assert field(check, "reason") is None
    check_report = _normalize(field(check, "capability_scenario_report"))
    assert check_report[CAP]["overall"] == "fail"
    assert check_report == record["capability_scenario_report"]

    # run_capability_gates with model None: a hit, returned unchanged, no re-run.
    again = capability_scenario_verifier.run_capability_gates(CAP, repo_root, None)
    assert field(again, "hit") is True
    assert field(again, "reason") is None
    again_report = _normalize(field(again, "capability_scenario_report"))
    assert again_report[CAP]["overall"] == "fail"
    assert again_report == record["capability_scenario_report"]

    # No fake module was called by the check or the second run.
    assert _read_log(log_path) == []

    # The record was not rewritten.
    assert json.loads(record_path.read_text(encoding="utf-8")) == record