# hotdocs-criterion: sha256:0df93d3d236880a52c0473e0c4a9ebcb5f4e121caebe6a8365272a7882930c5e
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PASS_BODY = "def test_x():\n    assert True\n"
FAIL_BODY = "def test_x():\n    assert False\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "author.log"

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

    # The one realizing component.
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
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # The capability with two generated-test scenarios.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When foo is called\n"
        "Then it returns 1\n"
        "```\n"
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given another foo\n"
        "When foo is called twice\n"
        "Then it returns 1 both times\n"
        "```\n",
    )

    # Fake test-author.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import hashlib\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "PASS_BODY = " + repr(PASS_BODY) + "\n"
        "FAIL_BODY = " + repr(FAIL_BODY) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    prior = []\n"
        "    if Path(LOG).exists():\n"
        "        prior = Path(LOG).read_text(encoding=\"utf-8\").splitlines()\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(cid + \"\\n\")\n"
        "    keys = (\"criterion_text\", \"requirement_text\", \"interface\", \"glossary\", \"testing\")\n"
        "    material = json.dumps({k: bundle[k] for k in keys}, sort_keys=True,\n"
        "                          ensure_ascii=False, separators=(\",\", \":\"))\n"
        "    header = \"# hotdocs-criterion: sha256:\" + hashlib.sha256(material.encode(\"utf-8\")).hexdigest()\n"
        "    fails = cid == \"CS-X-002\" and cid not in prior\n"
        "    body = FAIL_BODY if fails else PASS_BODY\n"
        "    rel = \"verification/capabilities/P-X/generated-test/test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\", \"comp-foo\"),\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": rel, \"content\": header + \"\\n\" + body},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    return repo_root, log


def log_counts(log):
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return {"CS-X-001": lines.count("CS-X-001"), "CS-X-002": lines.count("CS-X-002"), "total": len(lines)}


def results_by_id(report):
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    return {field(s, "id"): field(s, "result") for s in field(cap, "scenarios")}, field(cap, "overall")


def read_record(repo_root):
    return json.loads(
        (repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json").read_text(encoding="utf-8")
    )


def test_ac_scenario_023_rerun(tmp_path):
    repo_root, log = build_repo(tmp_path)
    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"

    # Given: one run, record holds CS-X-001 pass and CS-X-002 fail, and is a hit.
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert record_path.is_file()
    first = log_counts(log)
    assert first == {"CS-X-001": 1, "CS-X-002": 1, "total": 2}

    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    by_id, overall = results_by_id(field(check, "capability_scenario_report"))
    assert by_id == {"CS-X-001": "pass", "CS-X-002": "fail"}
    assert overall == "fail"

    # When: rerun with model "m2".
    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m2", rerun=True)

    # Then: author_test called again for CS-X-002 only.
    second = log_counts(log)
    assert second == {"CS-X-001": 1, "CS-X-002": 2, "total": 3}
    assert field(result, "hit") is False
    assert field(result, "reason") == "rerun requested"
    report = field(result, "capability_scenario_report")
    by_id, overall = results_by_id(report)
    assert overall == "pass"
    assert by_id == {"CS-X-001": "pass", "CS-X-002": "pass"}

    record = read_record(repo_root)
    assert record["model"] == "m2"
    assert record["capability_scenario_report"] == json.loads(json.dumps(report))
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"

    # Given that passing record, when rerun with "m3": no authoring, model "m3".
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m3", rerun=True)
    third = log_counts(log)
    assert third == second
    record = read_record(repo_root)
    assert record["model"] == "m3"
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"

    # Given that record, when rerun with no model: ModelRequiredError, record unchanged.
    before = record_path.read_bytes()
    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, rerun=True)
    assert record_path.read_bytes() == before
    assert log_counts(log) == third