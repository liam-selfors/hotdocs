# hotdocs-criterion: sha256:5298074307166285ec31ad0463c744f661bae116a02bedf778ce8b21f668ec38
"""AC-SCENARIO-001: a capability whose realizes-set includes both blast-radius
components runs its one generated-test scenario, and the report is keyed by
the capability's P-id, never by a component, with overall "pass"."""

import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_mapping(report):
    if isinstance(report, dict):
        return report
    if hasattr(report, "to_dict"):
        return report.to_dict()
    return dict(report)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_component(repo_root, slug):
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "gen" / slug / (slug + ".py"),
        "def value():\n    return 1\n",
    )


def build_capability(repo_root):
    write(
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
        "A fixture capability.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value of one\n"
        "When the value is read\n"
        "Then it is one\n"
        "```\n",
    )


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


def plant_fake_dependencies(repo_root):
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def test_ac_scenario_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author_calls.log"
    ran_marker = tmp_path / "scenario_test_ran.log"

    build_component(repo_root, "alpha")
    build_component(repo_root, "beta")
    build_capability(repo_root)
    plant_python_adapter(repo_root)
    plant_fake_dependencies(repo_root)

    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(ran_marker)) + ", \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(\"ran\\n\")\n"
        "    assert True\n"
    )

    def fake_test_author(bundle):
        sid = bundle.get("scenario_id") if isinstance(bundle, dict) else getattr(bundle, "scenario_id", None)
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(str(sid) + "\n")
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
    report = as_mapping(report)

    # Keyed by the capability's P-id, never by either component.
    keys = list(report.keys())
    assert keys == ["P-X"], keys
    for comp in ("comp-alpha", "comp-beta", "alpha", "beta"):
        assert comp not in report

    entry = report["P-X"]
    assert field(entry, "overall") == "pass"

    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass"

    # The fake test_author was dispatched exactly once, for this scenario.
    assert author_log.is_file()
    calls = [line for line in author_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(calls) == 1
    assert calls[0] == "CS-X-001"

    # The scenario's test was actually run, not merely produced.
    assert ran_marker.is_file()
    assert "ran" in ran_marker.read_text(encoding="utf-8")