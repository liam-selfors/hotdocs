# hotdocs-criterion: sha256:867365eb755e42ee7655405561cad678679252f93f63d05ec75e068274e57fe8
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _plant_kind_python(repo_root):
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def _plant_fake_test_author_module(repo_root):
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id') if isinstance(bundle, dict) else None,\n"
        "        'criterion_id': bundle.get('criterion_id') if isinstance(bundle, dict) else None,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/test_cs_x_001.py',\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )


def _plant_fake_llm_endpoint_module(repo_root):
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def _component(repo_root, slug):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n",
    )
    module_name = slug.replace("-", "_")
    _write(
        repo_root / "gen" / slug / (module_name + ".py"),
        "def value():\n    return 1\n",
    )


def _capability(repo_root):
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
        "A fixture capability.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the system is assembled\n"
        "When the capability is exercised\n"
        "Then it works\n"
        "```\n",
    )


def test_generated_test_scenario_runs_and_result_keyed_by_capability(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    _plant_kind_python(repo_root)
    _plant_fake_test_author_module(repo_root)
    _plant_fake_llm_endpoint_module(repo_root)
    _component(repo_root, "alpha")
    _component(repo_root, "beta")
    _capability(repo_root)

    call_log = tmp_path / "test_author_calls.log"
    ran_marker = tmp_path / "scenario_test_ran.txt"

    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(ran_marker)) + ", 'w') as fh:\n"
        "        fh.write('ran')\n"
        "    assert True\n"
    )

    def fake_test_author(bundle):
        scenario_id = bundle.get("scenario_id") if isinstance(bundle, dict) else getattr(bundle, "scenario_id", None)
        with open(call_log, "a") as fh:
            fh.write(json.dumps({"scenario_id": scenario_id}) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": test_content,
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha", "comp-beta"], repo_root, test_author=fake_test_author
    )

    # The fake test_author was called exactly once, for the one scenario.
    assert call_log.is_file(), "test_author was never called"
    calls = [json.loads(line) for line in call_log.read_text().splitlines() if line.strip()]
    assert len(calls) == 1
    assert calls[0]["scenario_id"] == "CS-X-001"

    # The scenario's test was actually run.
    assert ran_marker.is_file(), "the authored scenario test was not run"
    assert ran_marker.read_text() == "ran"

    # Keyed by the capability's P-id, never by either component.
    keys = set(report.keys()) if isinstance(report, dict) else set(vars(report).keys())
    assert keys == {"P-X"}
    for forbidden in ("comp-alpha", "comp-beta", "alpha", "beta"):
        assert forbidden not in keys

    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    assert field(entry, "overall") == "pass"

    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass"