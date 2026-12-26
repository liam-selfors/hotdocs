# hotdocs-criterion: sha256:2eaa760bb6c5e32766973c9a0b8cadbed31ffc93012f6a4d79752457c9655e9c
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, log_path):
    # Planted python kind adapter.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'P-X',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': " + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py") + ",\n"
        "            'content': " + repr("def test_x():\n    assert True\n") + ",\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )

    # A realizing component.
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
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def run():\n"
        "    return 1\n",
    )

    # The capability.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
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


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def _rewrite(repo_root, **changes):
    path = _record_path(repo_root)
    record = json.loads(path.read_text(encoding="utf-8"))
    record.update(changes)
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def test_ac_scenario_018(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    _build_repo(repo_root, log_path)

    # A current record.
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert _record_path(repo_root).is_file()
    assert log_path.is_file()
    assert "CS-X-001" in log_path.read_text(encoding="utf-8")

    current = json.loads(_record_path(repo_root).read_text(encoding="utf-8"))
    assert current["gate_version"] == capability_scenario_verifier.GATE_VERSION

    # 1. Environment failure recorded.
    env_report = {
        "P-X": {
            "overall": "fail",
            "scenarios": [
                {"id": "CS-X-001", "kind": "generated-test", "result": "fail",
                 "reason": "auth: 401 from backend", "environment": True}
            ],
        }
    }
    _rewrite(repo_root, capability_scenario_report=env_report)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment failure recorded"
    assert field(result, "capability_scenario_report") is None

    # 2. Same record, entry without "environment": a failing report is a hit.
    fail_report = {
        "P-X": {
            "overall": "fail",
            "scenarios": [
                {"id": "CS-X-001", "kind": "generated-test", "result": "fail",
                 "reason": "auth: 401 from backend"}
            ],
        }
    }
    _rewrite(repo_root, capability_scenario_report=fail_report)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") == fail_report

    # 3. Same record but an older gate version.
    _rewrite(repo_root, gate_version="capability_scenario_verifier@4.0.0")
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate version differs"