# hotdocs-criterion: sha256:15d354d4eec2bc589e68efb918d3f9d854d5506a5446000c4dbeb7927de211f3
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_fixture(repo_root):
    # Planted python adapter.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Capability.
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
        "Given a thing\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )

    # Realizing component.
    _write(
        repo_root / "specs" / "components" / "x-impl" / "component.md",
        "---\n"
        "id: comp-x-impl\n"
        "title: X Impl\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X Impl\n",
    )
    _write(repo_root / "gen" / "x-impl" / "x_impl.py", "VALUE = 1\n")

    # Fake test-author.
    test_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    test_content = "def test_x():\n    assert True\n"
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    def get(name):\n"
        "        return bundle[name] if isinstance(bundle, dict) else getattr(bundle, name)\n"
        "    try:\n"
        "        component_id = get('component_id')\n"
        "    except (KeyError, AttributeError):\n"
        "        component_id = ''\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': get('criterion_id'),\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(test_path) + ", 'content': " + repr(test_content) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def _rewrite(repo_root, base_record, report, gate_version=None):
    record = dict(base_record)
    record["capability_scenario_report"] = report
    if gate_version is not None:
        record["gate_version"] = gate_version
    _record_path(repo_root).write_text(json.dumps(record))


def test_ac_scenario_018(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    # Produce a committed record carrying the current gate_version and content_hash.
    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, model="claude-sonnet-5", seed=0, llm_backend=None
    )
    record_file = _record_path(repo_root)
    assert record_file.is_file()
    base_record = json.loads(record_file.read_text())
    assert base_record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    assert "content_hash" in base_record

    # 1. Failing report whose only entry is environment-caused: a miss.
    env_report = {
        "P-X": {
            "overall": "fail",
            "scenarios": [
                {
                    "id": "CS-X-001",
                    "kind": "generated-test",
                    "result": "fail",
                    "reason": "auth: 401 from backend",
                    "environment": True,
                }
            ],
        }
    }
    _rewrite(repo_root, base_record, env_report)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None

    # 2. Same record, entry without "environment": a hit carrying the recorded report.
    plain_report = {
        "P-X": {
            "overall": "fail",
            "scenarios": [
                {
                    "id": "CS-X-001",
                    "kind": "generated-test",
                    "result": "fail",
                    "reason": "auth: 401 from backend",
                }
            ],
        }
    }
    _rewrite(repo_root, base_record, plain_report)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is True
    assert field(result, "capability_scenario_report") == plain_report

    # 3. Same record but a stale gate_version: a miss.
    _rewrite(
        repo_root,
        base_record,
        plain_report,
        gate_version="capability_scenario_verifier@3.0.0",
    )
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False