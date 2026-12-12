# hotdocs-criterion: sha256:f3056e6dd18bc3226e0cd13d9357d8cd18a915a8b429734ef7b00a165aa9a8eb
import json
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-ZERO-EDIT"
RECORD_REL = Path("verification") / "capabilities" / CAP_ID / ".provenance.json"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(result):
    return {
        "hit": field(result, "hit"),
        "capability_scenario_report": field(result, "capability_scenario_report"),
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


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

    # A component realizing the capability.
    write(
        repo_root / "specs" / "components" / "zero-edit" / "component.md",
        "---\n"
        "id: comp-zero-edit\n"
        "title: Zero Edit\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-ZERO-EDIT]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero Edit\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "gen" / "zero-edit" / "zero_edit.py",
        "def value():\n    return 1\n",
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
        "### CS-ZERO-EDIT-001\n"
        "\n"
        "Covers: P-ZERO-EDIT\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a clean repository\n"
        "When nothing changes\n"
        "Then nothing is regenerated\n"
        "```\n",
    )

    # Fake test-author, logging every call.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'P-ZERO-EDIT',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': " + repr("verification/capabilities/P-ZERO-EDIT/generated-test/test_cs_zero_edit_001.py") + ",\n"
        "            'content': " + repr("def test_x():\n    assert True\n") + ",\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint, logging every call.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )

    return repo_root, log_path


def seed_record(tmp_path):
    """Produce a record keyed by the current gate_version and content_hash,
    then make its report a passing one."""
    repo_root, log_path = build_repo(tmp_path)
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    record_path = repo_root / RECORD_REL
    assert record_path.is_file(), "a fresh run must write the committed record"
    record = json.loads(record_path.read_text())
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    assert record.get("content_hash")
    record["capability_scenario_report"] = {
        CAP_ID: {
            "overall": "pass",
            "scenarios": [
                {"id": "CS-ZERO-EDIT-001", "kind": "generated-test", "result": "pass"}
            ],
        }
    }
    record_path.write_text(json.dumps(record, indent=2))
    if log_path.exists():
        log_path.unlink()
    return repo_root, log_path, record


def snapshot(root):
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames:
            p = Path(dirpath) / name
            state[str(p.relative_to(root)) + "/"] = None
        for name in filenames:
            p = Path(dirpath) / name
            st = p.stat()
            state[str(p.relative_to(root))] = (p.read_bytes(), st.st_mtime_ns)
    return state


def calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line.strip()]


def test_current_record_is_hit_and_gates_reuse_it(tmp_path, monkeypatch):
    repo_root, log_path, record = seed_record(tmp_path)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)

    before = snapshot(repo_root)

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True
    assert field(check, "capability_scenario_report") == record["capability_scenario_report"]

    result = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    assert as_plain(result) == as_plain(check)

    result_none = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    assert as_plain(result_none) == as_plain(check)

    result_default = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root)
    assert as_plain(result_default) == as_plain(check)

    assert calls(log_path) == []
    after = snapshot(repo_root)
    assert after == before


def test_missing_invalid_or_stale_record_is_miss(tmp_path):
    repo_root, log_path, record = seed_record(tmp_path)
    record_path = repo_root / RECORD_REL

    # A record that is not valid JSON.
    record_path.write_text("{ this is not json")
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None

    # A record with a different gate_version.
    stale = dict(record)
    stale["gate_version"] = "capability_scenario_verifier@0.0.1"
    record_path.write_text(json.dumps(stale, indent=2))
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None

    # No record at all.
    record_path.unlink()
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None


def test_no_record_in_fresh_repo_is_miss(tmp_path):
    repo_root, log_path = build_repo(tmp_path)
    r = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(r, "hit") is False
    assert field(r, "capability_scenario_report") is None


def test_unknown_capability_raises(tmp_path):
    repo_root, log_path = build_repo(tmp_path)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance("P-NO-SUCH", repo_root)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NO-SUCH", repo_root, "m")
    assert calls(log_path) == []