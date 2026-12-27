# hotdocs-criterion: sha256:76488239530ff84e9de8f405eeab2f2df082876f0446f2e5245291591c21c329
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FAILING_TEST = "def test_x():\n    assert 1 == 2\n"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def build_repo(repo_root, log_path):
    # Planted python adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing, unsealed component with its code under gen/.
    write(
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
    write(repo_root / "gen" / "foo" / "foo.py", "def f():\n    return 1\n")

    # The capability, with exactly one generated-test scenario.
    write(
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
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # Fake test-author: logs each call, writes and returns a failing test.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CONTENT = " + repr(FAILING_TEST) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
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
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def log_lines(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def capability_entry(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    return field(report, "P-X")


def test_recorded_failure_is_a_hit_and_not_rerun(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    build_repo(repo_root, log_path)

    # Fresh run: the only scenario's test fails an assertion.
    first = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    assert field(first, "hit") is False
    entry = capability_entry(first)
    assert field(entry, "overall") == "fail"
    scenarios = field(entry, "scenarios")
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "result") == "fail"
    # A failure the test produced, not the environment.
    if isinstance(scenario, dict):
        assert scenario.get("environment") is not True
    else:
        assert getattr(scenario, "environment", None) is not True

    # The fake test-author was actually used for the fresh run.
    assert any(line.startswith("author_test") for line in log_lines(log_path))

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    rec_entry = record["capability_scenario_report"]["P-X"]
    assert rec_entry["overall"] == "fail"
    assert len(rec_entry["scenarios"]) == 1
    assert rec_entry["scenarios"][0]["id"] == "CS-X-001"
    assert rec_entry["scenarios"][0]["result"] == "fail"
    assert rec_entry["scenarios"][0].get("environment") is not True

    # Clear the log: nothing below may call a fake.
    if log_path.exists():
        log_path.unlink()

    checked = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(checked, "hit") is True
    assert field(checked, "reason") is None
    assert field(capability_entry(checked), "overall") == "fail"

    again = capability_scenario_verifier.run_capability_gates("P-X", repo_root, None)
    assert field(again, "hit") is True
    assert field(again, "reason") is None
    assert field(capability_entry(again), "overall") == "fail"

    assert log_lines(log_path) == []