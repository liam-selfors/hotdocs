# hotdocs-criterion: sha256:7321224189152da05e093fb3c209d5bf67c9f2c301697eaebd305d387cacd8d2
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_test_author_source(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    criterion_id = bundle['criterion_id']\n"
        "    name = 'test_' + criterion_id.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id', 'P-X') if isinstance(bundle, dict) else 'P-X',\n"
        "        'criterion_id': criterion_id,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': 'verification/capabilities/P-X/generated-test/' + name,\n"
        "            'content': " + repr("def test_x():\n    assert True\n") + ",\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _fake_llm_endpoint_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"

    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)
    _write(repo_root / "gen" / "test-author" / "test_author.py",
           _fake_test_author_source(log_path))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
           _fake_llm_endpoint_source(log_path))

    _write(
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
    _write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When foo runs\n"
        "Then it returns 1\n"
        "```\n",
    )
    return repo_root, log_path


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def test_ac_scenario_018_environment_failure_recorded_is_a_miss(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)

    # Get a current record.
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert log_path.is_file()
    assert "author_test CS-X-001" in log_path.read_text(encoding="utf-8")

    record_path = _record_path(repo_root)
    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION

    sanity = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(sanity, "hit") is True

    # 1. Failing report whose only entry is an environment failure.
    env_entry = {
        "id": "CS-X-001",
        "kind": "generated-test",
        "result": "fail",
        "reason": "auth: 401 from backend",
        "environment": True,
    }
    record_env = dict(record)
    record_env["capability_scenario_report"] = {
        "P-X": {"overall": "fail", "scenarios": [dict(env_entry)]}
    }
    record_path.write_text(json.dumps(record_env, indent=2), encoding="utf-8")

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment failure recorded"
    assert field(result, "capability_scenario_report") is None

    # 2. The same record whose entry has no "environment" key.
    plain_entry = dict(env_entry)
    del plain_entry["environment"]
    failing_report = {"P-X": {"overall": "fail", "scenarios": [plain_entry]}}
    record_plain = dict(record)
    record_plain["capability_scenario_report"] = failing_report
    record_path.write_text(json.dumps(record_plain, indent=2), encoding="utf-8")

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") == failing_report

    # 3. The same record but an older gate_version.
    record_old = dict(record_plain)
    record_old["gate_version"] = "capability_scenario_verifier@4.0.0"
    record_path.write_text(json.dumps(record_old, indent=2), encoding="utf-8")

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate version differs"
    assert field(result, "capability_scenario_report") is None

    # Gate version is checked before the environment failure, too.
    record_old_env = dict(record_env)
    record_old_env["gate_version"] = "capability_scenario_verifier@4.0.0"
    record_path.write_text(json.dumps(record_old_env, indent=2), encoding="utf-8")

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate version differs"