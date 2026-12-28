# hotdocs-criterion: sha256:5b4bb4a8029aca1f8b6a6680a07291954e3c0f94b17c1a053a5cf34ab77928e1
import sys
from pathlib import Path

import capability_scenario_verifier


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_common(repo_root):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\") if isinstance(bundle, dict) else None,\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(TEST_PATH) + ", \"content\": " + repr(TEST_CONTENT) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** - a thing.\n")
    write(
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
    write(
        repo_root / "gen" / "widget" / "widget.py",
        "def widget():\n    return 1\n",
    )


def scenario_section(scenario_id, kind):
    return (
        "### " + scenario_id + "\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When it is used\n"
        "Then it works\n"
        "```\n"
        "\n"
    )


def write_capability(repo_root, sections):
    write(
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
        "A capability.\n"
        "\n" + "".join(sections),
    )


def find_scenario(scenarios, scenario_id):
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return matches[0]


def test_generated_test_pass_and_llm_judge_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(
        repo_root,
        [scenario_section("CS-X-001", "generated-test"), scenario_section("CS-X-002", "llm-judge")],
    )
    log = tmp_path / "calls.log"

    def fake_test_author(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("test_author\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": TEST_CONTENT},
        }

    def fake_judge(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("judge\n")
        return {"result": "fail", "rationale": "because"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root, judge=fake_judge, test_author=fake_test_author
    )
    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 2

    gen_entry = find_scenario(scenarios, "CS-X-001")
    assert field(gen_entry, "kind") == "generated-test"
    assert not has_field(gen_entry, "rationale")

    judge_entry = find_scenario(scenarios, "CS-X-002")
    assert field(judge_entry, "kind") == "llm-judge"
    assert field(judge_entry, "rationale") == "because"

    assert field(entry, "overall") == "fail"
    calls = log.read_text(encoding="utf-8").splitlines()
    assert "test_author" in calls
    assert "judge" in calls


def test_capability_with_no_scenarios_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(repo_root, [])

    report = capability_scenario_verifier.run_capability_scenarios(["comp-widget"], repo_root)
    entry = capability_entry(report, "P-X")
    assert field(entry, "overall") == "fail"
    assert list(field(entry, "scenarios")) == []


def test_llm_judge_without_judge_is_skipped(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(repo_root, [scenario_section("CS-X-001", "llm-judge")])

    report = capability_scenario_verifier.run_capability_scenarios(["comp-widget"], repo_root, judge=None)
    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    judge_entry = find_scenario(scenarios, "CS-X-001")
    assert field(judge_entry, "result") == "skipped"
    assert field(entry, "overall") == "skipped"