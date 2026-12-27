# hotdocs-criterion: sha256:37036f9192f05e09d8c7fa97674eccbcb13dba78217cae4947aa76a975c72586
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_mapping(report):
    if isinstance(report, dict):
        return report
    if hasattr(report, "keys") and hasattr(report, "__getitem__"):
        return {k: report[k] for k in report.keys()}
    if hasattr(report, "to_dict"):
        return report.to_dict()
    return dict(report)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_python_adapter(repo_root):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def plant_component(repo_root, slug, capability_id):
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [" + capability_id + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n",
    )
    module_name = slug.replace("-", "_")
    write(
        repo_root / "gen" / slug / (module_name + ".py"),
        "def value():\n    return " + repr(slug) + "\n",
    )


def plant_capability(repo_root):
    write(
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
        "Given both components are assembled\n"
        "When the capability is exercised\n"
        "Then it works\n"
        "```\n",
    )


def plant_fake_dependencies(repo_root, author_log):
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(author_log)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write('module ' + str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': None,\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': 'verification/capabilities/P-X/generated-test/test_cs_x_001.py',\n"
        "            'content': 'def test_x():\\n    assert True\\n',\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def test_ac_scenario_001_result_keyed_by_capability(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author.log"
    run_log = tmp_path / "run.log"

    plant_python_adapter(repo_root)
    plant_component(repo_root, "alpha", "P-X")
    plant_component(repo_root, "beta", "P-X")
    plant_capability(repo_root)
    plant_fake_dependencies(repo_root, author_log)

    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(run_log)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write('ran\\n')\n"
        "    assert True\n"
    )

    def fake_test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as f:
            f.write("injected " + json.dumps(bundle.get("scenario_id")) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": test_content,
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha", "comp-beta"], repo_root, judge=None, test_author=fake_test_author
    )
    mapping = as_mapping(report)

    # Keyed by the capability's P-id, never by either component.
    assert set(mapping.keys()) == {"P-X"}
    for comp_key in ("comp-alpha", "comp-beta", "alpha", "beta"):
        assert comp_key not in mapping

    entry = mapping["P-X"]
    assert field(entry, "overall") == "pass"

    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass"

    # The injected test_author was dispatched for the scenario.
    assert author_log.is_file()
    assert "injected" in author_log.read_text(encoding="utf-8")

    # The scenario's test was actually run.
    assert run_log.is_file(), "the scenario's generated test was never run"
    assert run_log.read_text(encoding="utf-8").count("ran") >= 1