# hotdocs-criterion: sha256:bad79bf8cd86b8c44db541c07edfd088117bb1bec18847bb584b3e4ac4dd6d19
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"

    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    _write(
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
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n"
        "    return 1\n",
    )

    _write(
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
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value\n"
        "When it is read\n"
        "Then it is one\n"
        "```\n",
    )

    test_rel = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    test_content = "def test_x():\n    assert True\n"
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "TEST_REL = " + repr(test_rel) + "\n"
        "TEST_CONTENT = " + repr(test_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG_PATH, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / TEST_REL\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(TEST_CONTENT, encoding=\"utf-8\")\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\") if isinstance(bundle, dict) else None,\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": TEST_REL, \"content\": TEST_CONTENT},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    return repo_root


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def _current_record(tmp_path):
    repo_root = _build_repo(tmp_path)
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    record_path = _record_path(repo_root)
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    return repo_root, record


def _rewrite(repo_root, record):
    _record_path(repo_root).write_text(json.dumps(record, indent=2), encoding="utf-8")


def _failing_report(with_environment):
    entry = {
        "id": "CS-X-001",
        "kind": "generated-test",
        "result": "fail",
        "reason": "auth: 401 from backend",
    }
    if with_environment:
        entry["environment"] = True
    return {"P-X": {"overall": "fail", "scenarios": [entry]}}


def test_environment_failure_recorded_is_a_miss(tmp_path):
    repo_root, record = _current_record(tmp_path)
    record["capability_scenario_report"] = _failing_report(True)
    _rewrite(repo_root, record)

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment failure recorded"
    assert field(result, "capability_scenario_report") is None


def test_failing_report_without_environment_key_is_a_hit(tmp_path):
    repo_root, record = _current_record(tmp_path)
    report = _failing_report(False)
    record["capability_scenario_report"] = report
    _rewrite(repo_root, record)

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)

    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") == report


def test_old_gate_version_is_a_miss(tmp_path):
    repo_root, record = _current_record(tmp_path)
    record["capability_scenario_report"] = _failing_report(False)
    record["gate_version"] = "capability_scenario_verifier@4.0.0"
    _rewrite(repo_root, record)

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "gate version differs"
    assert field(result, "capability_scenario_report") is None