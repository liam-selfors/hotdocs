# hotdocs-criterion: sha256:f2f7ee558ca6481b711221a7a931d04d96a3412aa9209e3d97445a2e109315d2
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP = "P-X"
TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
RECORD_REL = "verification/capabilities/P-X/.provenance.json"
STALE_HEADER = "# hotdocs-criterion: sha256:0000\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    return dict(vars(value))


def report_keys(report):
    if isinstance(report, dict):
        return list(report.keys())
    return list(report.keys())


def report_get(report, key):
    return report[key]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def snapshot(root):
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out[rel.as_posix()] = p.read_bytes()
    return out


def log_is_empty(log):
    return (not log.exists()) or log.read_text(encoding="utf-8") == ""


def scenario_by_id(entry, sid):
    for s in field(entry, "scenarios"):
        if field(s, "id") == sid:
            return s
    raise AssertionError("no scenario " + sid)


def build_fixture(tmp_path, test_body="def test_x():\n    assert True\n"):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "load.log"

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

    # Realizing component comp-foo.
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
        "# comp-foo\n"
        "\n"
        "Foo component.\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def foo():\n    return 1\n",
    )

    # Capability P-X.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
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
        "When it is used\n"
        "Then it works\n"
        "```\n"
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it is reviewed\n"
        "Then it reads well\n"
        "```\n",
    )

    # Fake test-author, logging when loaded.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log)) + "\n"
        "with open(LOG, 'a', encoding='utf-8') as _f:\n"
        "    _f.write('test_author loaded\\n')\n"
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
        "        'file': {\n"
        "            'path': " + repr(TEST_REL) + ",\n"
        "            'content': 'def test_x():\\n    assert True\\n',\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint, logging when loaded.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log)) + "\n"
        "with open(LOG, 'a', encoding='utf-8') as _f:\n"
        "    _f.write('llm_endpoint loaded\\n')\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete called\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )

    # The committed test, with a stale header.
    write(repo_root / TEST_REL, STALE_HEADER + test_body)

    # The committed record.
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


def test_passing_committed_test_reports_pass_and_touches_nothing(tmp_path):
    repo_root, log = build_fixture(tmp_path)
    before = snapshot(repo_root)

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    assert report_keys(report) == [CAP]
    entry = report_get(report, CAP)
    assert field(entry, "overall") == "pass"
    scenarios = sorted(
        (as_dict(s) for s in field(entry, "scenarios")), key=lambda d: d["id"]
    )
    assert scenarios == [
        {"id": "CS-X-001", "kind": "generated-test", "result": "pass"},
        {"id": "CS-X-002", "kind": "llm-judge", "result": "pass",
         "rationale": "ok", "recorded": True},
    ]
    assert log_is_empty(log)

    after = snapshot(repo_root)
    assert sorted(after.keys()) == sorted(before.keys())
    for rel, content in before.items():
        assert after[rel] == content, rel


def test_failing_committed_test_fails_scenario(tmp_path):
    repo_root, log = build_fixture(
        tmp_path, test_body="def test_x():\n    assert False\n"
    )

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    entry = report_get(report, CAP)
    s1 = scenario_by_id(entry, "CS-X-001")
    assert field(s1, "result") == "fail"
    reason = field(s1, "reason")
    assert isinstance(reason, str) and reason != ""
    assert field(entry, "overall") == "fail"


def test_missing_committed_test_fails_with_no_committed_test(tmp_path):
    repo_root, log = build_fixture(tmp_path)
    (repo_root / TEST_REL).unlink()

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    entry = report_get(report, CAP)
    s1 = scenario_by_id(entry, "CS-X-001")
    assert field(s1, "result") == "fail"
    assert field(s1, "reason") == "no committed test"
    assert field(entry, "overall") == "fail"
    assert log_is_empty(log)


def test_missing_recorded_verdict_fails_llm_judge_scenario(tmp_path):
    repo_root, log = build_fixture(tmp_path)
    record_path = repo_root / RECORD_REL
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["capability_scenario_report"][CAP]["scenarios"] = [
        s for s in record["capability_scenario_report"][CAP]["scenarios"]
        if s["id"] != "CS-X-002"
    ]
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    report = capability_scenario_verifier.rerun_capability_scenarios(CAP, repo_root)

    entry = report_get(report, CAP)
    s2 = scenario_by_id(entry, "CS-X-002")
    assert field(s2, "result") == "fail"
    assert field(s2, "reason") == "no recorded verdict"


def test_unknown_capability_raises(tmp_path):
    repo_root, log = build_fixture(tmp_path)

    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.rerun_capability_scenarios("P-NOPE", repo_root)