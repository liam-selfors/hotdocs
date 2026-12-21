# hotdocs-criterion: sha256:3304fee358237b0b3388c7c44b549730929a42a98a21bab9a7494c31bd82956c
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    if hasattr(value, "to_dict"):
        return dict(value.to_dict())
    return {k: v for k, v in vars(value).items() if not k.startswith("_")}


def report_keys(report):
    if isinstance(report, dict):
        return list(report.keys())
    return list(as_dict(report).keys())


def report_entry(report, key):
    if isinstance(report, dict):
        return report[key]
    return as_dict(report)[key]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

GHERKIN_1 = "Given a foo\nWhen it runs\nThen it passes\n"
GHERKIN_2 = "Given a foo\nWhen it is read\nThen it reads well\n"

PASSING_TEST = "# hotdocs-criterion: sha256:0000\ndef test_x():\n    assert True\n"
FAILING_TEST = "# hotdocs-criterion: sha256:0000\ndef test_x():\n    assert False\n"

REL_TEST = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
REL_RECORD = "verification/capabilities/P-X/.provenance.json"


def fake_test_author_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "with open(LOG, 'a', encoding='utf-8') as _f:\n"
        "    _f.write('test-author loaded\\n')\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('author_test called\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(REL_TEST) + ",\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def fake_llm_endpoint_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "with open(LOG, 'a', encoding='utf-8') as _f:\n"
        "    _f.write('llm-endpoint loaded\\n')\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete called\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )


def build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "log.txt"
    log_path.write_text("", encoding="utf-8")

    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + GHERKIN_1 + "```\n"
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n" + GHERKIN_2 + "```\n",
    )

    write(repo_root / "gen" / "test-author" / "test_author.py", fake_test_author_source(log_path))
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", fake_llm_endpoint_source(log_path))

    write(repo_root / REL_TEST, PASSING_TEST)

    record = {
        "capability_id": "P-X",
        "gate_version": capability_scenario_verifier.GATE_VERSION,
        "content_hash": "sha256:" + "0" * 64,
        "environment": {
            "lockfile_sha256": None,
            "versions": {"python": {}},
        },
        "realizing_components": ["comp-foo"],
        "capability_scenario_report": {
            "P-X": {
                "overall": "pass",
                "scenarios": [
                    {"id": "CS-X-001", "kind": "generated-test", "result": "pass"},
                    {"id": "CS-X-002", "kind": "llm-judge", "result": "pass", "rationale": "ok"},
                ],
            }
        },
        "model": "m",
        "seed": 0,
    }
    write(repo_root / REL_RECORD, json.dumps(record, indent=2) + "\n")
    return repo_root, log_path


def snapshot(repo_root):
    out = {}
    for p in sorted(repo_root.rglob("*")):
        rel = p.relative_to(repo_root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out[str(rel)] = p.read_bytes()
    return out


def scenario_map(report):
    entry = report_entry(report, "P-X")
    return {field(s, "id"): as_dict(s) for s in field(entry, "scenarios")}


def test_rerun_passes_from_record_and_committed_test_without_changes(tmp_path):
    repo_root, log_path = build(tmp_path)
    before = snapshot(repo_root)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    assert report_keys(report) == ["P-X"]
    entry = report_entry(report, "P-X")
    assert field(entry, "overall") == "pass"
    scenarios = [as_dict(s) for s in field(entry, "scenarios")]
    assert len(scenarios) == 2
    by_id = {s["id"]: s for s in scenarios}
    assert by_id["CS-X-001"] == {"id": "CS-X-001", "kind": "generated-test", "result": "pass"}
    assert by_id["CS-X-002"] == {
        "id": "CS-X-002",
        "kind": "llm-judge",
        "result": "pass",
        "rationale": "ok",
        "recorded": True,
    }

    assert log_path.read_text(encoding="utf-8") == ""

    after = snapshot(repo_root)
    assert sorted(after.keys()) == sorted(before.keys())
    for k in before:
        assert after[k] == before[k], k


def test_rerun_failing_committed_test_fails(tmp_path):
    repo_root, log_path = build(tmp_path)
    write(repo_root / REL_TEST, FAILING_TEST)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry = report_entry(report, "P-X")
    by_id = scenario_map(report)
    s1 = by_id["CS-X-001"]
    assert s1["result"] == "fail"
    assert isinstance(s1.get("reason"), str) and s1["reason"] != ""
    assert field(entry, "overall") == "fail"


def test_rerun_missing_committed_test_fails(tmp_path):
    repo_root, log_path = build(tmp_path)
    (repo_root / REL_TEST).unlink()

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry = report_entry(report, "P-X")
    by_id = scenario_map(report)
    s1 = by_id["CS-X-001"]
    assert s1["result"] == "fail"
    assert s1.get("reason") == "no committed test"
    assert field(entry, "overall") == "fail"
    assert log_path.read_text(encoding="utf-8") == ""
    assert not (repo_root / REL_TEST).exists()


def test_rerun_missing_recorded_verdict_fails(tmp_path):
    repo_root, log_path = build(tmp_path)
    record_path = repo_root / REL_RECORD
    record = json.loads(record_path.read_text(encoding="utf-8"))
    scen = record["capability_scenario_report"]["P-X"]["scenarios"]
    record["capability_scenario_report"]["P-X"]["scenarios"] = [
        s for s in scen if s["id"] != "CS-X-002"
    ]
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    by_id = scenario_map(report)
    s2 = by_id["CS-X-002"]
    assert s2["result"] == "fail"
    assert s2.get("reason") == "no recorded verdict"


def test_rerun_unknown_capability_raises(tmp_path):
    repo_root, log_path = build(tmp_path)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.rerun_capability_scenarios("P-NOPE", repo_root)