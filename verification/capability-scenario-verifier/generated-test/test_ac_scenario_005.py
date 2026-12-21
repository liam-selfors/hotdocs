# hotdocs-criterion: sha256:1e2f1f71219326fea657c4915aa731df0a850c82b9473fd2342ccbc05cf86dce
import json
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-ZERO-EDIT"
SCENARIO_ID = "CS-ZERO-EDIT-001"
TEST_REL_PATH = "verification/capabilities/P-ZERO-EDIT/generated-test/test_cs_zero_edit_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, log_path):
    repo_root = Path(repo_root)

    # Planted python adapter (test spec).
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A capability with one generated-test scenario.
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
        "Given a repository\n"
        "When nothing is edited\n"
        "Then nothing changes\n"
        "```\n",
    )

    # A realizing, unsealed component with its code under gen/.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-ZERO-EDIT]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # Fake test-author, logging every call.
    author_lines = [
        "import os",
        "",
        "LOG = " + repr(str(log_path)),
        "PATH = " + repr(TEST_REL_PATH),
        "CONTENT = " + repr(TEST_CONTENT),
        "",
        "",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):",
        "    with open(LOG, 'a') as fh:",
        "        fh.write('author_test\\n')",
        "    if isinstance(bundle, dict):",
        "        crit = bundle.get('criterion_id')",
        "        comp = bundle.get('component_id')",
        "    else:",
        "        crit = getattr(bundle, 'criterion_id', None)",
        "        comp = getattr(bundle, 'component_id', None)",
        "    if repo_root is not None:",
        "        target = os.path.join(str(repo_root), PATH)",
        "        os.makedirs(os.path.dirname(target), exist_ok=True)",
        "        with open(target, 'w') as fh:",
        "            fh.write(CONTENT)",
        "    return {",
        "        'component_id': comp,",
        "        'criterion_id': crit,",
        "        'model': model,",
        "        'seed': seed,",
        "        'prompt_version': 'v1',",
        "        'cache_hit': False,",
        "        'file': {'path': PATH, 'content': CONTENT},",
        "        'model_call_error': None,",
        "        'repair_attempts': 0,",
        "        'probe_findings': [],",
        "    }",
        "",
    ]
    write(repo_root / "gen" / "test-author" / "test_author.py", "\n".join(author_lines))

    # Fake llm-endpoint, logging every call.
    endpoint_lines = [
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def complete(prompt, model, *, backend=None, **params):",
        "    with open(LOG, 'a') as fh:",
        "        fh.write('complete\\n')",
        "    return {",
        "        'text': 'PASS',",
        "        'model': model,",
        "        'backend': 'fake',",
        "        'model_call_error': None,",
        "    }",
        "",
    ]
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", "\n".join(endpoint_lines))


def record_path(repo_root):
    return Path(repo_root) / "verification" / "capabilities" / CAP_ID / ".provenance.json"


def snapshot(root):
    snap = {}
    for p in Path(root).rglob("*"):
        if p.is_file() or p.is_symlink():
            st = p.lstat()
            try:
                data = p.read_bytes()
            except OSError:
                data = None
            snap[str(p.relative_to(root))] = (data, st.st_mtime_ns, st.st_size)
    return snap


def read_log(log_path):
    if not Path(log_path).exists():
        return []
    return [l for l in Path(log_path).read_text().splitlines() if l.strip()]


PASSING_REPORT = {
    CAP_ID: {
        "overall": "pass",
        "scenarios": [{"id": SCENARIO_ID, "kind": "generated-test", "result": "pass"}],
    }
}


@pytest.fixture
def setup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path)

    # A current record: run once with the fakes and model "m".
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    rp = record_path(repo_root)
    assert rp.is_file()
    record = json.loads(rp.read_text())
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION

    # Vary only the report: a passing one.
    record["capability_scenario_report"] = PASSING_REPORT
    rp.write_text(json.dumps(record, indent=2))

    # Forget the calls made while building the record.
    if log_path.exists():
        log_path.unlink()
    return repo_root, log_path, record


def result_fields(result):
    return {
        "hit": field(result, "hit"),
        "reason": field(result, "reason"),
        "capability_scenario_report": field(result, "capability_scenario_report"),
        "environment_changes": list(field(result, "environment_changes")),
    }


def test_hit_check_and_gates_reuse_record(setup):
    repo_root, log_path, record = setup

    check = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(check, "hit") is True
    assert field(check, "capability_scenario_report") == record["capability_scenario_report"]
    assert field(check, "capability_scenario_report") == PASSING_REPORT

    before = snapshot(repo_root)

    gated = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    assert result_fields(gated) == result_fields(check)

    gated_none = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, None)
    assert result_fields(gated_none) == result_fields(check)

    assert read_log(log_path) == []

    after = snapshot(repo_root)
    assert sorted(after.keys()) == sorted(before.keys())
    for key in before:
        assert after[key] == before[key], key


def test_missing_record_is_a_miss(setup):
    repo_root, _, _ = setup
    record_path(repo_root).unlink()
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is False
    assert field(res, "capability_scenario_report") is None


def test_invalid_json_record_is_a_miss(setup):
    repo_root, _, _ = setup
    record_path(repo_root).write_text("{this is not json")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is False
    assert field(res, "capability_scenario_report") is None


def test_different_gate_version_is_a_miss(setup):
    repo_root, _, record = setup
    record = dict(record)
    record["gate_version"] = "capability_scenario_verifier@0.0.1"
    record_path(repo_root).write_text(json.dumps(record, indent=2))
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is False
    assert field(res, "capability_scenario_report") is None


def test_unknown_capability_raises(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path)

    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.check_capability_provenance("P-NOPE", repo_root)
    with pytest.raises(capability_scenario_verifier.UnknownCapabilityError):
        capability_scenario_verifier.run_capability_gates("P-NOPE", repo_root, "m")