# hotdocs-criterion: sha256:bfb62c8bebba3aeea7059a9dfd5d147c544cc3c2df20f1fd94990c298ec1522e
import json
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-ZERO-EDIT"
SCENARIO_ID = "CS-ZERO-EDIT-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def summary(result):
    return {
        "hit": field(result, "hit"),
        "reason": field(result, "reason"),
        "capability_scenario_report": field(result, "capability_scenario_report"),
        "environment_changes": list(field(result, "environment_changes")),
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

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

    # A realizing component.
    write(
        repo_root / "specs" / "components" / "zero" / "component.md",
        "---\n"
        "id: comp-zero\n"
        "title: Zero\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-ZERO-EDIT]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero\n",
    )
    write(repo_root / "gen" / "zero" / "zero.py", "def zero():\n    return 0\n")

    # The capability.
    write(
        repo_root / "specs" / "product" / "zero-edit.md",
        "---\n"
        "id: P-ZERO-EDIT\n"
        "title: Zero edit\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Zero edit\n"
        "\n"
        "### CS-ZERO-EDIT-001\n"
        "\n"
        "Covers: P-ZERO-EDIT\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a zero component\n"
        "When it is called\n"
        "Then it returns zero\n"
        "```\n",
    )

    # Fake test-author.
    test_path = "verification/capabilities/P-ZERO-EDIT/generated-test/test_cs_zero_edit_001.py"
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle.get('criterion_id')) + '\\n')\n"
        "    return {\n"
        "        'component_id': " + repr(CAP_ID) + ",\n"
        "        'criterion_id': bundle.get('criterion_id'),\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(test_path) + ",\n"
        "                 'content': " + repr("def test_x():\n    assert True\n") + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )

    return repo_root, log_path


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"


PASSING_REPORT = {
    CAP_ID: {
        "overall": "pass",
        "scenarios": [{"id": SCENARIO_ID, "kind": "generated-test", "result": "pass"}],
    }
}


def make_current_record(repo_root, log_path):
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    rp = record_path(repo_root)
    assert rp.is_file()
    record = json.loads(rp.read_text(encoding="utf-8"))
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    record["capability_scenario_report"] = PASSING_REPORT
    rp.write_text(json.dumps(record, indent=2), encoding="utf-8")
    if log_path.exists():
        log_path.unlink()
    return record


def snapshot(root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for d in dirnames:
            p = Path(dirpath) / d
            snap[str(p.relative_to(root))] = ("dir",)
        for f in filenames:
            p = Path(dirpath) / f
            st = p.stat()
            snap[str(p.relative_to(root))] = ("file", p.read_bytes(), st.st_mtime_ns)
    return snap


def test_hit_returns_record_report_and_run_reuses_it(tmp_path):
    repo_root, log_path = build_repo(tmp_path)
    record = make_current_record(repo_root, log_path)

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True
    assert field(check, "capability_scenario_report") == record["capability_scenario_report"]
    assert field(check, "capability_scenario_report") == PASSING_REPORT

    before = snapshot(repo_root)

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    assert summary(result) == summary(check)

    result_none = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    assert summary(result_none) == summary(check)

    after = snapshot(repo_root)
    assert after == before

    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == ""


def test_misses_give_hit_false_and_null_report(tmp_path):
    repo_root, log_path = build_repo(tmp_path)
    record = make_current_record(repo_root, log_path)
    rp = record_path(repo_root)

    # No record.
    rp.unlink()
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None

    # Not valid JSON.
    rp.write_text("{ this is not json", encoding="utf-8")
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None

    # Different gate_version.
    other = dict(record)
    other["gate_version"] = "capability_scenario_verifier@0.0.1"
    rp.write_text(json.dumps(other, indent=2), encoding="utf-8")
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None


def test_unknown_capability_raises(tmp_path):
    repo_root, log_path = build_repo(tmp_path)

    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance("P-NOWHERE", repo_root)

    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NOWHERE", repo_root, "m")