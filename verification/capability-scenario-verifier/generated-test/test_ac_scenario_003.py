# hotdocs-criterion: sha256:9134df123eceeaa9e829dc82c63f96fe10d565bf5e8283e6da38b95b9e681392
"""AC-SCENARIO-003: per-scenario report entries, rationale only on llm-judge,
overall aggregation, empty-scenario capability fails, judge-less llm-judge skips."""

import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return getattr(value, name, None) is not None


def capability_entry(report, capability_id):
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def plant_common(repo_root):
    # The python adapter every synthetic repo_root plants.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    # Fake test-author module, real signature and full TestAuthoringResult shape.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[" + repr("criterion_id") + "]\n"
        "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': " + repr("P-X") + ",\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': " + repr("v1") + ",\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/' + name,\n"
        "                 'content': " + repr("def test_x():\n    assert True\n") + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    # Fake llm-endpoint module, real signature and full ModelResponse shape.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': " + repr('{"result": "pass", "rationale": "ok"}') + ",\n"
        "            'model': model, 'backend': " + repr("fake") + ",\n"
        "            'model_call_error': None}\n",
    )


def plant_component(repo_root, slug, capability_id):
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug + " component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + capability_id + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug + "\n"
        "\n"
        "A fixture component.\n",
    )
    module = slug.replace("-", "_")
    write(
        repo_root / "gen" / slug / (module + ".py"),
        "def value():\n    return 1\n",
    )


def scenario_section(scenario_id, capability_id, kind):
    return (
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + capability_id + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given the system is assembled\n"
        "When a user uses it\n"
        "Then it works\n"
        "```\n"
        "\n"
    )


def plant_capability(repo_root, name, capability_id, sections):
    write(
        repo_root / "specs" / "product" / (name + ".md"),
        "---\n"
        "id: " + capability_id + "\n"
        "title: " + name + " capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# " + name + "\n"
        "\n"
        "A fixture capability.\n"
        "\n"
        + "".join(sections),
    )


def find_scenario(scenarios, scenario_id):
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return matches[0]


def test_mixed_scenarios_rationale_only_on_judge_and_overall_fail(tmp_path):
    repo_root = tmp_path / "repo"
    plant_common(repo_root)
    plant_component(repo_root, "foo", "P-X")
    plant_capability(
        repo_root,
        "x",
        "P-X",
        [
            scenario_section("CS-X-001", "P-X", "generated-test"),
            scenario_section("CS-X-002", "P-X", "llm-judge"),
        ],
    )

    log = tmp_path / "calls.log"

    def test_author(bundle):
        with open(log, "a") as fh:
            fh.write("test_author " + str(bundle["scenario_id"]) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    def judge(bundle):
        with open(log, "a") as fh:
            fh.write("judge " + str(bundle["scenario_id"]) + "\n")
        return {"result": "fail", "rationale": "because"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=judge, test_author=test_author
    )

    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 2

    generated = find_scenario(scenarios, "CS-X-001")
    judged = find_scenario(scenarios, "CS-X-002")

    assert field(generated, "kind") == "generated-test"
    assert field(generated, "result") == "pass"
    assert not has_field(generated, "rationale")

    assert field(judged, "kind") == "llm-judge"
    assert field(judged, "result") == "fail"
    assert field(judged, "rationale") == "because"

    assert field(entry, "overall") == "fail"

    calls = log.read_text().splitlines()
    assert "test_author CS-X-001" in calls
    assert "judge CS-X-002" in calls


def test_capability_without_scenarios_fails_with_empty_list(tmp_path):
    repo_root = tmp_path / "repo"
    plant_common(repo_root)
    plant_component(repo_root, "bar", "P-EMPTY")
    plant_capability(repo_root, "empty", "P-EMPTY", [])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-bar"], repo_root
    )

    entry = capability_entry(report, "P-EMPTY")
    assert list(field(entry, "scenarios")) == []
    assert field(entry, "overall") == "fail"


def test_llm_judge_only_without_judge_is_skipped(tmp_path):
    repo_root = tmp_path / "repo"
    plant_common(repo_root)
    plant_component(repo_root, "baz", "P-JUDGE")
    plant_capability(
        repo_root,
        "judge-only",
        "P-JUDGE",
        [scenario_section("CS-JUDGE-001", "P-JUDGE", "llm-judge")],
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root
    )

    entry = capability_entry(report, "P-JUDGE")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    only = scenarios[0]
    assert field(only, "id") == "CS-JUDGE-001"
    assert field(only, "kind") == "llm-judge"
    assert field(only, "result") == "skipped"
    assert field(entry, "overall") == "skipped"