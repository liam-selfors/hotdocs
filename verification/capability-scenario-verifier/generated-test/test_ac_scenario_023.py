# hotdocs-criterion: sha256:9551c12f4a7efa9f819885eaad00ab2e31303fb07c6f188bd3f83f17da48bb72
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def to_plain(value):
    return json.loads(json.dumps(value, default=lambda o: o.to_dict() if hasattr(o, "to_dict") else vars(o)))


KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def fake_test_author_source(log_path):
    return (
        "import hashlib\n"
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    try:\n"
        "        with open(LOG, encoding=\"utf-8\") as f:\n"
        "            prior = [line.strip() for line in f]\n"
        "    except FileNotFoundError:\n"
        "        prior = []\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as f:\n"
        "        f.write(cid + \"\\n\")\n"
        "    key = json.dumps({k: bundle[k] for k in (\"criterion_text\", \"requirement_text\",\n"
        "                     \"interface\", \"glossary\", \"testing\")},\n"
        "                     sort_keys=True, ensure_ascii=False, separators=(\",\", \":\"))\n"
        "    header = \"# hotdocs-criterion: sha256:\" + hashlib.sha256(key.encode(\"utf-8\")).hexdigest()\n"
        "    if cid == \"CS-X-002\" and \"CS-X-002\" not in prior:\n"
        "        body = \"def test_x():\\n    assert False\\n\"\n"
        "    else:\n"
        "        body = \"def test_x():\\n    assert True\\n\"\n"
        "    path = (\"verification/capabilities/P-X/generated-test/test_\"\n"
        "            + cid.lower().replace(\"-\", \"_\") + \".py\")\n"
        "    return {\n"
        "        \"component_id\": \"comp-x\",\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": path, \"content\": header + \"\\n\" + body},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


FAKE_LLM_ENDPOINT = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
    "            \"model_call_error\": None}\n"
)


def scenario_section(sid):
    return (
        "### " + sid + "\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing for " + sid + "\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n"
        "\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "author_calls.log"
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)
    write(repo_root / "gen" / "test-author" / "test_author.py", fake_test_author_source(log_path))
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT)
    write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A component realizing P-X.\n",
    )
    write(repo_root / "gen" / "x" / "x.py", "def value():\n    return 1\n")
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        + scenario_section("CS-X-001")
        + scenario_section("CS-X-002"),
    )
    return repo_root, log_path


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line.strip() for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def read_record(repo_root):
    return json.loads(record_path(repo_root).read_text(encoding="utf-8"))


def results_by_id(report):
    entry = field(report, "P-X")
    return {field(s, "id"): field(s, "result") for s in field(entry, "scenarios")}


def establish_failing_record(tmp_path):
    repo_root, log_path = build_repo(tmp_path)
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    results = results_by_id(field(check, "capability_scenario_report"))
    assert results == {"CS-X-001": "pass", "CS-X-002": "fail"}
    return repo_root, log_path


def establish_passing_record(tmp_path):
    repo_root, log_path = establish_failing_record(tmp_path)
    before = len(read_log(log_path))
    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m2", rerun=True)
    return repo_root, log_path, before, result


def test_rerun_reauthors_only_failed_scenario(tmp_path):
    repo_root, log_path, before, result = establish_passing_record(tmp_path)

    assert read_log(log_path)[before:] == ["CS-X-002"]

    assert field(result, "hit") is False
    assert field(result, "reason") == "rerun requested"
    report = field(result, "capability_scenario_report")
    assert field(field(report, "P-X"), "overall") == "pass"

    record = read_record(repo_root)
    assert record["capability_scenario_report"] == to_plain(report)
    assert record["model"] == "m2"


def test_rerun_of_passing_record_authors_nothing(tmp_path):
    repo_root, log_path, _, _ = establish_passing_record(tmp_path)
    before = len(read_log(log_path))

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m3", rerun=True)

    assert read_log(log_path)[before:] == []
    assert read_record(repo_root)["model"] == "m3"


def test_rerun_without_model_raises_and_leaves_record(tmp_path):
    repo_root, log_path, _, _ = establish_passing_record(tmp_path)
    before_bytes = record_path(repo_root).read_bytes()
    before_log = read_log(log_path)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, rerun=True)

    assert record_path(repo_root).read_bytes() == before_bytes
    assert read_log(log_path) == before_log