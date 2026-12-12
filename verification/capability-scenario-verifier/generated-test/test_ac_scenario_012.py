# hotdocs-criterion: sha256:0fb4c226802fa1cc21efe6128a24a4fa7653ba65b2363045949a666cf9458bc0
import json
import os
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
FAILING_TEST = "def test_x():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_fixture(repo_root, log_path):
    # Planted python adapter, so no criterion depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A capability with exactly one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X capability\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # A component realizing it, with its code under gen/foo/.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # Fake test-author: logs each call, returns a full TestAuthoringResult
    # whose test fails an assertion.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('author_test ' + str(bundle['criterion_id']) + chr(10))\n"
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
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('complete' + chr(10))\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line.strip()]


def _entry(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    return field(report, CAP_ID)


def test_recorded_failure_is_a_hit_and_not_rerun(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fixture(repo_root, log_path)

    # Fresh run: the only scenario's test fails an assertion.
    fresh = capability_scenario_verifier.run_capability_gates(
        CAP_ID, repo_root, model="fake-model", seed=0
    )
    assert field(fresh, "hit") is False
    fresh_entry = _entry(fresh)
    assert field(fresh_entry, "overall") == "fail"
    scenarios = field(fresh_entry, "scenarios")
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == SCENARIO_ID
    assert field(scenarios[0], "result") == "fail"
    # A failure the test produced, not the environment.
    sc = scenarios[0]
    env_flag = sc.get("environment") if isinstance(sc, dict) else getattr(sc, "environment", None)
    assert env_flag is not True
    assert any(line.startswith("author_test") for line in _read_log(log_path))

    record_path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    assert record_path.is_file()
    record_bytes = record_path.read_bytes()
    record = json.loads(record_bytes)
    rec_entry = record["capability_scenario_report"][CAP_ID]
    assert rec_entry["overall"] == "fail"
    assert [s["result"] for s in rec_entry["scenarios"]] == ["fail"]

    # Reset the call log: nothing from here on may call a fake.
    log_path.write_text("")

    checked = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(checked, "hit") is True
    assert field(_entry(checked), "overall") == "fail"

    rerun = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, model=None)
    assert field(rerun, "hit") is True
    assert field(_entry(rerun), "overall") == "fail"

    assert _read_log(log_path) == []
    assert record_path.read_bytes() == record_bytes