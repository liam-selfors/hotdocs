# hotdocs-criterion: sha256:380f61bb54edb641d9089382f512bc0be78a7fccb0a9f305523d47d92fb52c35
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP = "P-X"
TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
RECORD_REL = "verification/capabilities/P-X/.provenance.json"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plain(value):
    if isinstance(value, dict):
        return dict(value)
    if hasattr(value, "to_dict"):
        return dict(value.to_dict())
    return dict(vars(value))


def report_keys(report):
    if isinstance(report, dict):
        return list(report.keys())
    if hasattr(report, "to_dict"):
        return list(report.to_dict().keys())
    return list(vars(report).keys())


def scenarios_by_id(report):
    entry = field(report, CAP)
    out = {}
    for s in field(entry, "scenarios"):
        d = plain(s)
        out[d["id"]] = d
    return out


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def snapshot(repo_root):
    snap = {}
    for p in sorted(repo_root.rglob("*")):
        rel = p.relative_to(repo_root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            snap[rel.as_posix()] = p.read_bytes()
    return snap


def committed_test_source(passes):
    body = "    assert True\n" if passes else "    assert False\n"
    return "# hotdocs-criterion: sha256:0000\n" + "def test_x():\n" + body


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "loaded.log"

    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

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
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n    return 1\n",
    )

    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        "When its value is read\n"
        "Then it is 1\n"
        "```\n"
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When a reader looks at it\n"
        "Then it reads well\n"
        "```\n",
    )

    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "with open(" + repr(str(log)) + ", \"a\") as _f:\n"
        "    _f.write(\"test-author loaded\\n\")\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(TEST_REL) + ",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "with open(" + repr(str(log)) + ", \"a\") as _f:\n"
        "    _f.write(\"llm-endpoint loaded\\n\")\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"{\\\"result\\\": \\\"pass\\\", \\\"rationale\\\": \\\"ok\\\"}\",\n"
        "            \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )

    write(repo_root / TEST_REL, committed_test_source(True))

    record = {
        "capability_id": CAP,
        "gate_version": capability_scenario_verifier.GATE_VERSION,
        "content_hash": "sha256:0000",
        "environment": {
            "lockfile_sha256": None,
            "versions": {"python": {}},
        },
        "realizing_components": ["comp-foo"],
        "capability_scenario_report": {
            CAP: {
                "overall": "pass",
                "scenarios": [
                    {"id": "CS-X-001", "kind": "generated-test", "result": "pass"},
                    {"id": "CS-X-002", "kind": "llm-judge", "result": "pass",
                     "rationale": "ok"},
                ],
            }
        },
        "model": "m",
        "seed": 0,
    }
    write(repo_root / RECORD_REL, json.dumps(record, indent=2) + "\n")
    return repo_root, log


def log_text(log):
    return log.read_text(encoding="utf-8") if log.exists() else ""


def test_rerun_passes_and_changes_nothing(tmp_path):
    repo_root, log = build_repo(tmp_path)
    before = snapshot(repo_root)

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    assert report_keys(report) == [CAP]
    assert field(field(report, CAP), "overall") == "pass"
    scen = scenarios_by_id(report)
    assert sorted(scen) == ["CS-X-001", "CS-X-002"]
    assert scen["CS-X-001"] == {"id": "CS-X-001", "kind": "generated-test", "result": "pass"}
    assert scen["CS-X-002"] == {
        "id": "CS-X-002", "kind": "llm-judge", "result": "pass",
        "rationale": "ok", "recorded": True,
    }
    assert log_text(log) == ""
    after = snapshot(repo_root)
    assert sorted(after) == sorted(before)
    for rel in before:
        assert after[rel] == before[rel], rel


def test_rerun_failing_committed_test(tmp_path):
    repo_root, log = build_repo(tmp_path)
    write(repo_root / TEST_REL, committed_test_source(False))

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    scen = scenarios_by_id(report)
    assert scen["CS-X-001"]["result"] == "fail"
    reason = scen["CS-X-001"].get("reason")
    assert isinstance(reason, str) and reason.strip() != ""
    assert field(field(report, CAP), "overall") == "fail"


def test_rerun_missing_committed_test(tmp_path):
    repo_root, log = build_repo(tmp_path)
    (repo_root / TEST_REL).unlink()

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    scen = scenarios_by_id(report)
    assert scen["CS-X-001"]["result"] == "fail"
    assert scen["CS-X-001"].get("reason") == "no committed test"
    assert field(field(report, CAP), "overall") == "fail"
    assert log_text(log) == ""


def test_rerun_missing_recorded_verdict(tmp_path):
    repo_root, log = build_repo(tmp_path)
    record_path = repo_root / RECORD_REL
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["capability_scenario_report"][CAP]["scenarios"] = [
        s for s in record["capability_scenario_report"][CAP]["scenarios"]
        if s["id"] != "CS-X-002"
    ]
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    scen = scenarios_by_id(report)
    assert scen["CS-X-002"]["result"] == "fail"
    assert scen["CS-X-002"].get("reason") == "no recorded verdict"


def test_rerun_unknown_capability(tmp_path):
    repo_root, log = build_repo(tmp_path)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.rerun_capability_scenarios("P-NOPE", repo_root)