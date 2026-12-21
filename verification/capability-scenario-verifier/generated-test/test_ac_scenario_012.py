# hotdocs-criterion: sha256:f74ddd2d75085ade32431cae15cbf7220eb84cdd71b5901757ba77e0fed268c1
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_REL_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
FAILING_TEST = "def test_x():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, author_log, llm_log):
    # Planted python adapter.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing (unsealed) component with its code under gen/<slug>/.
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
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n"
        "    return 1\n",
    )

    # The capability with one generated-test scenario.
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

    # Fake test-author: logs each call, returns a test that fails an assertion.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(author_log)) + "\n"
        "PATH = " + repr(TEST_REL_PATH) + "\n"
        "CONTENT = " + repr(FAILING_TEST) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id', '') if isinstance(bundle, dict) else '',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': PATH, 'content': CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint: logs each call.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(llm_log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def _read_log(path):
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _cap_report(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    return field(report, CAP_ID)


def test_recorded_failure_is_a_hit_and_not_rerun(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    author_log = logs / "author.log"
    llm_log = logs / "llm.log"
    _build_repo(repo_root, author_log, llm_log)

    # Fresh run: the only scenario's test fails an assertion.
    first = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")

    assert "author_test " + SCENARIO_ID in _read_log(author_log)

    assert field(first, "hit") is False
    first_cap = _cap_report(first)
    assert field(first_cap, "overall") == "fail"
    first_scenarios = field(first_cap, "scenarios")
    assert len(first_scenarios) == 1
    s = first_scenarios[0]
    assert field(s, "id") == SCENARIO_ID
    assert field(s, "result") == "fail"
    # A failure the test produced, not the environment.
    env_flag = s.get("environment") if isinstance(s, dict) else getattr(s, "environment", None)
    assert env_flag is not True

    record_path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    rec_report = record["capability_scenario_report"]
    assert rec_report[CAP_ID]["overall"] == "fail"
    rec_scenarios = rec_report[CAP_ID]["scenarios"]
    assert len(rec_scenarios) == 1
    assert rec_scenarios[0]["id"] == SCENARIO_ID
    assert rec_scenarios[0]["result"] == "fail"
    assert rec_scenarios[0].get("environment") is not True

    author_before = _read_log(author_log)
    llm_before = _read_log(llm_log)
    record_before = record_path.read_bytes()

    # Unchanged code: the check is a hit carrying the failing report.
    checked = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(checked, "hit") is True
    assert field(checked, "reason") is None
    assert field(_cap_report(checked), "overall") == "fail"

    # And run_capability_gates with no model returns the hit unchanged.
    again = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    assert field(again, "hit") is True
    assert field(again, "reason") is None
    assert field(_cap_report(again), "overall") == "fail"

    # No fake module was called: not hidden, not re-run.
    assert _read_log(author_log) == author_before
    assert _read_log(llm_log) == llm_before
    assert record_path.read_bytes() == record_before