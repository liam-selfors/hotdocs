# hotdocs-criterion: sha256:06b1a2c5f4bcdae2a074811b0e6d2e114e311ea1c028c4463f67aecb23945171
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    return dict(vars(value))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
RECORD_REL = "verification/capabilities/P-X/.provenance.json"


def build(tmp_path, test_body="    assert True\n"):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "loaded.log"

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
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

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
        "When it is run\n"
        "Then it returns 1\n"
        "```\n"
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it is read\n"
        "Then it reads well\n"
        "```\n",
    )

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
        repo_root / "gen" / "test-author" / "test_author.py",
        "with open(" + repr(str(log)) + ", 'a') as _f:\n"
        "    _f.write('test_author loaded\\n')\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log)) + ", 'a') as _f:\n"
        "        _f.write('author_test called\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(TEST_REL) + ",\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "with open(" + repr(str(log)) + ", 'a') as _f:\n"
        "    _f.write('llm_endpoint loaded\\n')\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log)) + ", 'a') as _f:\n"
        "        _f.write('complete called\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )

    write(
        repo_root / TEST_REL,
        "# hotdocs-criterion: sha256:0000\n"
        "def test_x():\n" + test_body,
    )

    record = {
        "capability_id": "P-X",
        "gate_version": capability_scenario_verifier.GATE_VERSION,
        "content_hash": "sha256:0000",
        "environment": {"lockfile_sha256": None, "versions": {"python": {}}},
        "realizing_components": ["comp-foo"],
        "capability_scenario_report": {
            "P-X": {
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


def snapshot(repo_root):
    result = {}
    for p in sorted(repo_root.rglob("*")):
        rel = p.relative_to(repo_root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            result[rel.as_posix()] = p.read_bytes()
        elif p.is_dir():
            result[rel.as_posix() + "/"] = None
    return result


def log_lines(log):
    if not log.exists():
        return []
    return [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def scenarios_of(report):
    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    return entry, [as_dict(s) for s in field(entry, "scenarios")]


def by_id(scenarios, sid):
    matches = [s for s in scenarios if s.get("id") == sid]
    assert len(matches) == 1, scenarios
    return matches[0]


def test_passing_committed_test_reruns_without_model_or_writes(tmp_path):
    repo_root, log = build(tmp_path)
    before = snapshot(repo_root)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    keys = list(report.keys()) if hasattr(report, "keys") else list(vars(report).keys())
    assert keys == ["P-X"]
    entry, scenarios = scenarios_of(report)
    assert field(entry, "overall") == "pass"
    assert scenarios == [
        {"id": "CS-X-001", "kind": "generated-test", "result": "pass"},
        {"id": "CS-X-002", "kind": "llm-judge", "result": "pass",
         "rationale": "ok", "recorded": True},
    ]
    assert log_lines(log) == []
    after = snapshot(repo_root)
    assert sorted(after) == sorted(before)
    for key in before:
        assert after[key] == before[key], key


def test_failing_committed_test_fails_scenario(tmp_path):
    repo_root, log = build(tmp_path, test_body="    assert False\n")

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry, scenarios = scenarios_of(report)
    s1 = by_id(scenarios, "CS-X-001")
    assert s1["result"] == "fail"
    assert isinstance(s1.get("reason"), str) and s1["reason"].strip() != ""
    assert field(entry, "overall") == "fail"


def test_missing_committed_test(tmp_path):
    repo_root, log = build(tmp_path)
    (repo_root / TEST_REL).unlink()

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry, scenarios = scenarios_of(report)
    s1 = by_id(scenarios, "CS-X-001")
    assert s1["result"] == "fail"
    assert s1["reason"] == "no committed test"
    assert field(entry, "overall") == "fail"
    assert log_lines(log) == []


def test_missing_recorded_verdict(tmp_path):
    repo_root, log = build(tmp_path)
    record_path = repo_root / RECORD_REL
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["capability_scenario_report"]["P-X"]["scenarios"] = [
        s for s in record["capability_scenario_report"]["P-X"]["scenarios"]
        if s["id"] != "CS-X-002"
    ]
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry, scenarios = scenarios_of(report)
    s2 = by_id(scenarios, "CS-X-002")
    assert s2["result"] == "fail"
    assert s2["reason"] == "no recorded verdict"


def test_unknown_capability_raises(tmp_path):
    repo_root, log = build(tmp_path)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.rerun_capability_scenarios("P-NOPE", repo_root)