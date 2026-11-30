# hotdocs-criterion: sha256:3342ca8e3e8985be360f51ca55c657c9ece2eb66972660e2b1a1a3a2e6a89a73
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-ZERO-EDIT"
SCENARIO_ID = "CS-ZERO-EDIT-001"

PASSING_REPORT = {
    CAP_ID: {
        "overall": "pass",
        "scenarios": [
            {"id": SCENARIO_ID, "kind": "generated-test", "result": "pass"},
        ],
    }
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"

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

    # A component realizing the capability.
    write(
        repo_root / "specs" / "components" / "zero-edit-core" / "component.md",
        "---\n"
        "id: comp-zero-edit-core\n"
        "title: Zero Edit Core\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-ZERO-EDIT]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero Edit Core\n",
    )
    write(
        repo_root / "gen" / "zero-edit-core" / "zero_edit_core.py",
        "VALUE = 1\n",
    )

    # The capability.
    write(
        repo_root / "specs" / "product" / "zero-edit.md",
        "---\n"
        "id: P-ZERO-EDIT\n"
        "title: Zero Edit\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Zero Edit\n"
        "\n"
        "### " + SCENARIO_ID + "\n"
        "\n"
        "Covers: P-ZERO-EDIT\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given an unchanged spec\n"
        "When the pipeline runs\n"
        "Then nothing is regenerated\n"
        "```\n",
    )

    # Fake test-author.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('author_test\\n')\n"
        "    cid = bundle['criterion_id'] if isinstance(bundle, dict) else getattr(bundle, 'criterion_id')\n"
        "    path = ('verification/capabilities/P-ZERO-EDIT/generated-test/test_'\n"
        "            + cid.lower().replace('-', '_') + '.py')\n"
        "    return {\n"
        "        'component_id': 'comp-zero-edit-core',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': path, 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )

    return repo_root, log


def bootstrap_record(repo_root, log):
    """Produce a committed record carrying the current gate_version and
    content_hash by a fresh run, then pin its report to a passing one."""
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    path = record_path(repo_root)
    assert path.is_file(), "a fresh run must write the committed record"
    record = json.loads(path.read_text())
    assert isinstance(record, dict)
    record["gate_version"] = capability_scenario_verifier.GATE_VERSION
    record["capability_scenario_report"] = json.loads(json.dumps(PASSING_REPORT))
    path.write_text(json.dumps(record, indent=2))
    if log.exists():
        log.unlink()
    return record


def snapshot(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if "__pycache__" in p.parts:
            continue
        rel = str(p.relative_to(root))
        if p.is_file():
            st = p.stat()
            out[rel] = ("f", p.read_bytes(), st.st_mtime_ns)
        elif p.is_dir():
            out[rel] = ("d",)
    return out


def calls(log):
    if not log.exists():
        return []
    return [line for line in log.read_text().splitlines() if line.strip()]


@pytest.fixture
def hit_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    repo_root, log = build_repo(tmp_path)
    record = bootstrap_record(repo_root, log)
    return repo_root, log, record


def test_check_returns_hit_with_record_report(hit_repo):
    repo_root, log, record = hit_repo
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is True
    assert field(result, "capability_scenario_report") == record["capability_scenario_report"]
    assert field(result, "capability_scenario_report") == PASSING_REPORT


def test_run_gates_on_hit_returns_check_result_without_side_effects(hit_repo):
    repo_root, log, record = hit_repo

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True

    before = snapshot(repo_root)
    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    after = snapshot(repo_root)

    assert field(result, "hit") == field(check, "hit")
    assert field(result, "capability_scenario_report") == field(check, "capability_scenario_report")
    assert field(result, "hit") is True
    assert field(result, "capability_scenario_report") == PASSING_REPORT
    assert calls(log) == []
    assert after == before

    # model None behaves identically.
    before_none = snapshot(repo_root)
    result_none = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    after_none = snapshot(repo_root)

    assert field(result_none, "hit") == field(check, "hit")
    assert field(result_none, "capability_scenario_report") == field(
        check, "capability_scenario_report"
    )
    assert calls(log) == []
    assert after_none == before_none

    # Also with model omitted entirely.
    result_default = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root)
    assert field(result_default, "hit") == field(check, "hit")
    assert field(result_default, "capability_scenario_report") == field(
        check, "capability_scenario_report"
    )
    assert calls(log) == []
    assert snapshot(repo_root) == before_none


def test_check_misses_without_record(hit_repo):
    repo_root, log, record = hit_repo
    record_path(repo_root).unlink()
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None


def test_check_misses_on_invalid_json_record(hit_repo):
    repo_root, log, record = hit_repo
    record_path(repo_root).write_text("{this is not json")
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None


def test_check_misses_on_different_gate_version(hit_repo):
    repo_root, log, record = hit_repo
    stale = dict(record)
    stale["gate_version"] = "capability_scenario_verifier@0.0.1-old"
    assert stale["gate_version"] != capability_scenario_verifier.GATE_VERSION
    record_path(repo_root).write_text(json.dumps(stale, indent=2))
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None


def test_unknown_capability_raises(hit_repo):
    repo_root, log, record = hit_repo
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance("P-NO-SUCH-THING", repo_root)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NO-SUCH-THING", repo_root, "m")
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NO-SUCH-THING", repo_root, None)
    assert calls(log) == []