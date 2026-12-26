# hotdocs-criterion: sha256:1f72ea0091d1e6028cbdf0bd331a7ff4c7977bb6e9aec34cd62db372ace7f0b2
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _kind_python_source():
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def _author_source(log):
    return (
        "import os\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    cid = bundle['criterion_id']\n"
        "    path = ('verification/capabilities/" + CAP_ID + "/generated-test/test_'\n"
        "            + cid.lower().replace('-', '_') + '.py')\n"
        "    content = 'def test_x():\\n    assert True\\n'\n"
        "    if repo_root is not None:\n"
        "        full = os.path.join(str(repo_root), path)\n"
        "        os.makedirs(os.path.dirname(full), exist_ok=True)\n"
        "        with open(full, 'w') as out:\n"
        "            out.write(content)\n"
        "    return {\n"
        "        'component_id': 'comp-zero-edit',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': path, 'content': content},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _endpoint_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('complete ' + str(model) + '\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")

    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _kind_python_source())
    _write(repo_root / "gen" / "test-author" / "test_author.py", _author_source(log))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _endpoint_source(log))

    _write(
        repo_root / "specs" / "components" / "zero-edit" / "component.md",
        "---\n"
        "id: comp-zero-edit\n"
        "title: Zero Edit\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [" + CAP_ID + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero Edit\n",
    )
    _write(
        repo_root / "gen" / "zero-edit" / "zero_edit.py",
        "def value():\n    return 1\n",
    )
    _write(
        repo_root / "specs" / "product" / "zero-edit.md",
        "---\n"
        "id: " + CAP_ID + "\n"
        "title: Zero Edit\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Zero Edit\n"
        "\n"
        "### " + SCENARIO_ID + "\n"
        "\n"
        "Covers: " + CAP_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a component that edits nothing\n"
        "When it runs\n"
        "Then nothing is edited\n"
        "```\n",
    )
    return repo_root, log


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"


def _make_current_record(repo_root):
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    path = _record_path(repo_root)
    assert path.is_file()
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    report = record["capability_scenario_report"]
    assert report[CAP_ID]["overall"] == "pass", report
    return record


def _snapshot(root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            p = Path(dirpath) / name
            st = p.stat()
            snap[str(p.relative_to(root))] = (p.read_bytes(), st.st_mtime_ns, st.st_size)
    return snap


def _as_tuple(result):
    return (
        field(result, "hit"),
        field(result, "reason"),
        field(result, "capability_scenario_report"),
        list(field(result, "environment_changes")),
    )


def test_hit_returns_record_report_and_gates_touch_nothing(tmp_path):
    repo_root, log = _build_repo(tmp_path)
    record = _make_current_record(repo_root)

    log.write_text("", encoding="utf-8")
    before = _snapshot(repo_root)

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True
    assert field(check, "reason") is None
    assert field(check, "capability_scenario_report") == record["capability_scenario_report"]

    gated = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    assert _as_tuple(gated) == _as_tuple(check)

    gated_none = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    assert _as_tuple(gated_none) == _as_tuple(check)

    gated_default = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root)
    assert _as_tuple(gated_default) == _as_tuple(check)

    assert log.read_text(encoding="utf-8") == ""
    after = _snapshot(repo_root)
    assert sorted(after) == sorted(before)
    for key in before:
        assert after[key] == before[key], key


def test_misses_give_hit_false_and_null_report(tmp_path):
    repo_root, log = _build_repo(tmp_path)
    _make_current_record(repo_root)
    path = _record_path(repo_root)
    original = path.read_text(encoding="utf-8")

    # no record
    path.unlink()
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "no record"

    # not valid JSON
    path.write_text("{not json", encoding="utf-8")
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "no record"

    # different gate_version
    record = json.loads(original)
    record["gate_version"] = "capability_scenario_verifier@0.0.1"
    path.write_text(json.dumps(record), encoding="utf-8")
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "gate version differs"


def test_unknown_capability_raises(tmp_path):
    repo_root, log = _build_repo(tmp_path)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance("P-NO-SUCH", repo_root)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NO-SUCH", repo_root, "m")
    assert log.read_text(encoding="utf-8") == ""