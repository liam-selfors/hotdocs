# hotdocs-criterion: sha256:5668c4c6890a9e97eaaf155b0d14d219fb9b726bbdcd7a37bdb78c508891724b
import json
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP = "P-ZERO-EDIT"
SCENARIO = "CS-ZERO-EDIT-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_result(value):
    return {
        "hit": field(value, "hit"),
        "reason": field(value, "reason"),
        "capability_scenario_report": field(value, "capability_scenario_report"),
        "environment_changes": list(field(value, "environment_changes")),
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"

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
        repo_root / "specs" / "product" / "zero-edit.md",
        "---\n"
        "id: " + CAP + "\n"
        "title: Zero edit\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Zero edit\n"
        "\n"
        "### " + SCENARIO + "\n"
        "\n"
        "Covers: " + CAP + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a zero edit run\n"
        "When it is verified\n"
        "Then it passes\n"
        "```\n",
    )

    write(
        repo_root / "specs" / "components" / "zero-edit-impl" / "component.md",
        "---\n"
        "id: comp-zero-edit-impl\n"
        "title: Zero edit impl\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [" + CAP + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero edit impl\n",
    )
    write(
        repo_root / "gen" / "zero-edit-impl" / "zero_edit_impl.py",
        "def value():\n"
        "    return 1\n",
    )

    test_path = "verification/capabilities/" + CAP + "/generated-test/test_cs_zero_edit_001.py"
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('author_test ' + str(bundle.get('criterion_id')) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id'),\n"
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
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('complete\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )
    return repo_root, log


def snapshot(root):
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        state[str(d.relative_to(root)) + "/"] = None
        for name in filenames:
            p = d / name
            st = p.stat()
            state[str(p.relative_to(root))] = (p.read_bytes(), st.st_mtime_ns)
    return state


def log_lines(log):
    if not log.exists():
        return []
    return [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def current_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    repo_root, log = build_repo(tmp_path)
    capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")
    record_path = repo_root / "verification" / "capabilities" / CAP / ".provenance.json"
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    record["capability_scenario_report"] = {
        CAP: {
            "overall": "pass",
            "scenarios": [{"id": SCENARIO, "kind": "generated-test", "result": "pass"}],
        }
    }
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    if log.exists():
        log.unlink()
    return repo_root, log, record_path, record


def test_hit_returns_record_report(current_repo):
    repo_root, log, record_path, record = current_repo
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") == record["capability_scenario_report"]


def test_run_gates_on_hit_reuses_and_touches_nothing(current_repo):
    repo_root, log, record_path, record = current_repo
    check = as_result(capability_scenario_verifier.check_capability_provenance(CAP, repo_root))
    assert check["hit"] is True
    assert check["capability_scenario_report"] == record["capability_scenario_report"]

    before = snapshot(repo_root)

    with_model = capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")
    assert as_result(with_model) == check
    assert log_lines(log) == []
    assert snapshot(repo_root) == before

    no_model = capability_scenario_verifier.run_capability_gates(CAP, repo_root, None)
    assert as_result(no_model) == check
    assert log_lines(log) == []
    assert snapshot(repo_root) == before

    default_model = capability_scenario_verifier.run_capability_gates(CAP, repo_root)
    assert as_result(default_model) == check
    assert log_lines(log) == []
    assert snapshot(repo_root) == before


def test_misses_give_no_report(current_repo):
    repo_root, log, record_path, record = current_repo
    original = record_path.read_text(encoding="utf-8")

    record_path.unlink()
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None

    record_path.write_text("{this is not json", encoding="utf-8")
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None

    changed = json.loads(original)
    changed["gate_version"] = "capability_scenario_verifier@0.0.1-other"
    record_path.write_text(json.dumps(changed, indent=2) + "\n", encoding="utf-8")
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None


def test_unknown_capability_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    repo_root, log = build_repo(tmp_path)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance("P-NOT-DECLARED", repo_root)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NOT-DECLARED", repo_root, "m")
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NOT-DECLARED", repo_root, None)