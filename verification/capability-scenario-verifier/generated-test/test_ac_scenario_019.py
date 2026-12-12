# hotdocs-criterion: sha256:ddf6ec427982d3b2b96afe515a5c2b53755dd56e9a0f4d3ac66d06a247458574
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP = "P-X"
SCENARIO = "CS-X-001"
MODEL = "anthropic:claude-sonnet-5"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_corpus(repo_root, kind, provision_ok=True):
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
    write(repo_root / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")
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
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a foo component\n"
        "When its value is read\n"
        "Then the value is one\n"
        "```\n",
    )
    if provision_ok:
        adapter = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    else:
        adapter = (
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": \"no interpreter\", \"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter)


def plant_test_author(repo_root, mode, log_path):
    src = (
        "MODE = " + repr(mode) + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    with open(LOG, \"a\") as fh:\n"
        "        fh.write(\"author_test \" + cid + \"\\n\")\n"
        "    result = {\n"
        "        \"component_id\": bundle.get(\"component_id\", \"\"),\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": None,\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
        "    if MODE == \"auth\":\n"
        "        result[\"model_call_error\"] = {\"category\": \"auth\", \"message\": \"401 from backend\"}\n"
        "        return result\n"
        "    if MODE == \"fail\":\n"
        "        content = \"def test_x():\\n    assert 1 == 2\\n\"\n"
        "    else:\n"
        "        content = \"def test_x():\\n    assert True\\n\"\n"
        "    result[\"file\"] = {\n"
        "        \"path\": \"verification/capabilities/P-X/generated-test/test_\"\n"
        "        + cid.lower().replace(\"-\", \"_\") + \".py\",\n"
        "        \"content\": content,\n"
        "    }\n"
        "    return result\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", src)


def plant_llm_endpoint(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, \"a\") as fh:\n"
        "        fh.write(\"complete\\n\")\n"
        "    if backend is not None:\n"
        "        return backend(prompt, model, **params)\n"
        "    return {\"text\": '{\"result\": \"pass\", \"rationale\": \"ok\"}', \"model\": model,\n"
        "            \"backend\": \"fake\", \"model_call_error\": None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", src)


def setup(tmp_path, kind, author_mode="pass", provision_ok=True):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_corpus(repo_root, kind, provision_ok=provision_ok)
    plant_test_author(repo_root, author_mode, log_path)
    plant_llm_endpoint(repo_root, log_path)
    return repo_root, log_path


def only_entry(report):
    cap = field(report, CAP)
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    return scenarios[0]


def entry_of(result):
    return only_entry(field(result, "capability_scenario_report"))


def test_generated_test_auth_error_is_environment_fail_and_not_reused(tmp_path):
    repo_root, log_path = setup(tmp_path, "generated-test", author_mode="auth")

    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, MODEL, 0, None)

    assert log_path.is_file()
    assert "author_test " + SCENARIO in log_path.read_text()

    entry = entry_of(result)
    assert field(entry, "id") == SCENARIO
    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True

    record_path = repo_root / "verification" / "capabilities" / CAP / ".provenance.json"
    assert record_path.is_file()
    record = json.loads(record_path.read_text())
    rec_entry = only_entry(record["capability_scenario_report"])
    assert rec_entry["id"] == SCENARIO
    assert rec_entry["result"] == "fail"
    assert rec_entry.get("environment") is True
    if has_field(entry, "reason"):
        assert rec_entry.get("reason") == field(entry, "reason")

    check = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(check, "hit") is False


def test_generated_test_environment_not_ok_is_environment_fail(tmp_path):
    repo_root, _ = setup(tmp_path, "generated-test", author_mode="pass", provision_ok=False)

    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, MODEL, 0, None)

    entry = entry_of(result)
    assert field(entry, "result") == "fail"
    assert "no interpreter" in field(entry, "reason")
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True


def test_llm_judge_timeout_is_environment_fail_and_not_reused(tmp_path):
    repo_root, log_path = setup(tmp_path, "llm-judge")

    def backend(prompt, model, **params):
        return {"text": None, "model": model, "backend": "mock",
                "model_call_error": {"category": "timeout", "message": "slow"}}

    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, MODEL, 0, backend)

    assert "complete" in log_path.read_text()
    entry = entry_of(result)
    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True

    check = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(check, "hit") is False


def test_llm_judge_unparseable_reply_is_plain_fail(tmp_path):
    repo_root, _ = setup(tmp_path, "llm-judge")

    def backend(prompt, model, **params):
        return {"text": "not json", "model": model, "backend": "mock",
                "model_call_error": None}

    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, MODEL, 0, backend)

    entry = entry_of(result)
    assert field(entry, "result") == "fail"
    if isinstance(entry, dict):
        assert "environment" not in entry
    else:
        assert getattr(entry, "environment", None) in (None, False)
        assert not getattr(entry, "environment", None)


def test_generated_test_assertion_failure_is_plain_fail_and_reused(tmp_path):
    repo_root, _ = setup(tmp_path, "generated-test", author_mode="fail")

    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, MODEL, 0, None)

    entry = entry_of(result)
    assert field(entry, "result") == "fail"
    if isinstance(entry, dict):
        assert "environment" not in entry
    else:
        assert not getattr(entry, "environment", None)

    check = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(check, "hit") is True