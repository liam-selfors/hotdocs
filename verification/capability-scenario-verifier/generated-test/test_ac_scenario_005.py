# hotdocs-criterion: sha256:636584e466f6050e1b7622aa50a716b7a2b63eba24d019711fad64b342bc2a0c
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP = "P-ZERO-EDIT"
RECORD_REL = Path("verification") / "capabilities" / CAP / ".provenance.json"
PASSING_REPORT = {
    CAP: {
        "overall": "pass",
        "scenarios": [
            {"id": "CS-ZERO-EDIT-001", "kind": "generated-test", "result": "pass"}
        ],
    }
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, log_path):
    # Planted python adapter (test spec).
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A non-sealed component realizing the capability.
    _write(
        repo_root / "specs" / "components" / "zero-edit" / "component.md",
        "---\n"
        "id: comp-zero-edit\n"
        "title: Zero Edit\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-ZERO-EDIT]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero Edit\n",
    )
    _write(
        repo_root / "gen" / "zero-edit" / "zero_edit.py",
        "def value():\n    return 1\n",
    )

    # The capability.
    _write(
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
        "Given an unchanged spec\n"
        "When verification runs\n"
        "Then nothing is regenerated\n"
        "```\n",
    )

    # Fake test-author that logs every call.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('author_test\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-zero-edit',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': 'verification/capabilities/P-ZERO-EDIT/generated-test/test_cs_zero_edit_001.py',\n"
        "            'content': 'def test_x():\\n    assert True\\n',\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint that logs every call.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def _snapshot(repo_root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(repo_root):
        for name in filenames:
            p = Path(dirpath) / name
            st = p.stat()
            snap[str(p.relative_to(repo_root))] = (
                st.st_size,
                st.st_mtime_ns,
                hashlib.sha256(p.read_bytes()).hexdigest(),
            )
    return snap


def _norm(result):
    return {
        "hit": field(result, "hit"),
        "capability_scenario_report": field(result, "capability_scenario_report"),
    }


@pytest.fixture(scope="module")
def primed(tmp_path_factory):
    base = tmp_path_factory.mktemp("cap_prov")
    repo_root = base / "repo"
    repo_root.mkdir()
    log_path = base / "calls.log"
    _build_repo(repo_root, log_path)

    # Produce a committed record carrying the current gate_version and
    # content_hash by letting the component write it itself.
    capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")
    record_path = repo_root / RECORD_REL
    assert record_path.is_file()
    record = json.loads(record_path.read_text())
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION

    # Give the record a known passing report, keeping its key fields.
    record["capability_scenario_report"] = PASSING_REPORT
    hit_text = json.dumps(record, indent=2)
    record_path.write_text(hit_text)
    return {
        "repo_root": repo_root,
        "log_path": log_path,
        "record_path": record_path,
        "record": record,
        "hit_text": hit_text,
    }


def _restore(primed):
    primed["record_path"].write_text(primed["hit_text"])
    primed["log_path"].write_text("")


def test_check_hit_carries_record_report(primed):
    _restore(primed)
    result = capability_scenario_verifier.check_capability_provenance(
        CAP, primed["repo_root"]
    )
    assert field(result, "hit") is True
    assert field(result, "capability_scenario_report") == PASSING_REPORT


def test_run_gates_on_hit_returns_check_result_untouched(primed):
    _restore(primed)
    repo_root = primed["repo_root"]
    check = _norm(
        capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    )
    assert check["hit"] is True

    primed["log_path"].write_text("")
    before = _snapshot(repo_root)

    with_model = capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")
    assert _norm(with_model) == check
    assert primed["log_path"].read_text() == ""
    assert _snapshot(repo_root) == before

    without_model = capability_scenario_verifier.run_capability_gates(
        CAP, repo_root, None
    )
    assert _norm(without_model) == check
    assert primed["log_path"].read_text() == ""
    assert _snapshot(repo_root) == before


def test_check_misses(primed):
    repo_root = primed["repo_root"]
    record_path = primed["record_path"]

    # No record.
    _restore(primed)
    record_path.unlink()
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None

    # Not valid JSON.
    record_path.write_text("{ this is not json")
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None

    # Different gate_version.
    stale = dict(primed["record"])
    stale["gate_version"] = "capability_scenario_verifier@0.0.1-other"
    record_path.write_text(json.dumps(stale, indent=2))
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None

    _restore(primed)


def test_unknown_capability_raises(primed):
    _restore(primed)
    repo_root = primed["repo_root"]
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance(
            "P-NO-SUCH-CAPABILITY", repo_root
        )
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates(
            "P-NO-SUCH-CAPABILITY", repo_root, "m"
        )