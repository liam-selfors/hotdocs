# hotdocs-criterion: sha256:db7cb5738e88177ccabe1e2c504362e96ee35d1ddb61511d3f7903cbd33e9073
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-X"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root):
    # Planted python kind adapter (test spec).
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A component realizing P-X.
    _write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A widget.\n",
    )
    _write(
        repo_root / "gen" / "widget" / "widget.py",
        "def work():\n    return True\n",
    )

    # The capability with one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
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
        "Given a widget\n"
        "When it works\n"
        "Then it is done\n"
        "```\n",
    )

    # Fake test-author.
    test_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    test_content = "def test_x():\n    assert True\n"
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-widget\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(test_path) + ", \"content\": " + repr(test_content) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    repo_root = tmp_path_factory.mktemp("repo")
    _build_repo(repo_root)
    capability_scenario_verifier.run_capability_gates(
        CAP_ID, repo_root, model="fake-model", seed=0
    )
    rec_path = _record_path(repo_root)
    assert rec_path.is_file(), "run_capability_gates wrote no committed record"
    original = json.loads(rec_path.read_text())
    assert original["gate_version"] == capability_scenario_verifier.GATE_VERSION
    # Sanity: the freshly written record is a hit.
    first = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(first, "hit") is True
    return repo_root, original


def _failing_report(with_environment):
    entry = {
        "id": "CS-X-001",
        "kind": "generated-test",
        "result": "fail",
        "reason": "auth: 401 from backend",
    }
    if with_environment:
        entry["environment"] = True
    return {CAP_ID: {"overall": "fail", "scenarios": [entry]}}


def _write_record(repo_root, original, report, gate_version=None):
    record = dict(original)
    record["capability_scenario_report"] = report
    if gate_version is not None:
        record["gate_version"] = gate_version
    _record_path(repo_root).write_text(json.dumps(record, indent=2))
    return record


def test_environment_failure_entry_is_a_miss(built):
    repo_root, original = built
    _write_record(repo_root, original, _failing_report(with_environment=True))

    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)

    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None


def test_failing_entry_without_environment_is_a_hit(built):
    repo_root, original = built
    report = _failing_report(with_environment=False)
    _write_record(repo_root, original, report)

    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)

    assert field(result, "hit") is True
    assert field(result, "capability_scenario_report") == report


def test_stale_gate_version_is_a_miss(built):
    repo_root, original = built
    _write_record(
        repo_root,
        original,
        _failing_report(with_environment=False),
        gate_version="capability_scenario_verifier@3.0.0",
    )

    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)

    assert field(result, "hit") is False