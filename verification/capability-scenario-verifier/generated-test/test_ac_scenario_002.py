# hotdocs-criterion: sha256:f250c8b7fa7f66a60af3f3fed6b792d42dcd51bc7942ab7ab09af9de45579937
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_keys(report):
    if isinstance(report, dict):
        return sorted(report.keys())
    if hasattr(report, "keys"):
        return sorted(report.keys())
    return sorted(k for k in vars(report).keys() if not k.startswith("_"))


def report_entry(report, key):
    if isinstance(report, dict):
        return report[key]
    if hasattr(report, "__getitem__"):
        return report[key]
    return getattr(report, key)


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
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    scenario_id = bundle[\"criterion_id\"]\n"
        "    capability_id = \"P-\" + scenario_id[len(\"CS-\"):].rsplit(\"-\", 1)[0]\n"
        "    name = \"test_\" + scenario_id.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": None,\n"
        "        \"criterion_id\": scenario_id,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/\" + capability_id + \"/generated-test/\" + name,\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def component_md(slug, extra_lines):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        + "".join(line + "\n" for line in extra_lines)
        + "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )


def capability_md(capability_id, scenario_id, kind):
    return (
        "---\n"
        "id: " + capability_id + "\n"
        "title: " + capability_id + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# " + capability_id + "\n"
        "\n"
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + capability_id + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a fixture\n"
        "When it runs\n"
        "Then it works\n"
        "```\n"
    )


def test_report_keyed_only_by_capabilities_realized_in_blast_radius(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md("foo", ["realizes: [P-ZERO-EDIT]", "sealed: false"]),
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        component_md("bar", ["sealed: false"]),
    )
    write(repo_root / "gen" / "bar" / "bar.py", "VALUE = 2\n")

    write(
        repo_root / "specs" / "product" / "zero-edit.md",
        capability_md("P-ZERO-EDIT", "CS-ZERO-EDIT-001", "llm-judge"),
    )
    write(
        repo_root / "specs" / "product" / "unrelated.md",
        capability_md("P-UNRELATED", "CS-UNRELATED-001", "llm-judge"),
    )

    judged = []

    def judge(bundle):
        judged.append(bundle)
        return {"result": "pass", "rationale": "fixture judge"}

    def test_author(bundle):
        scenario_id = bundle["scenario_id"]
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/" + bundle["capability_id"]
                + "/generated-test/test_" + scenario_id.lower().replace("-", "_") + ".py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"], repo_root, judge=judge, test_author=test_author
    )

    assert report_keys(report) == ["P-ZERO-EDIT"]


def test_sealed_component_code_directory_is_its_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)

    write(
        repo_root / "specs" / "components" / "baz" / "component.md",
        component_md(
            "baz",
            ["realizes: [P-SEALED]", "sealed: true", "source_path: pipeline/baz/"],
        ),
    )
    write(repo_root / "pipeline" / "baz" / "baz.py", "VALUE = 42\n")
    assert not (repo_root / "gen" / "baz").exists()

    write(
        repo_root / "specs" / "product" / "sealed.md",
        capability_md("P-SEALED", "CS-SEALED-001", "generated-test"),
    )

    test_content = (
        "import baz\n"
        "\n"
        "\n"
        "def test_imports_sealed_code():\n"
        "    assert baz.VALUE == 42\n"
    )

    def test_author(bundle):
        scenario_id = bundle["scenario_id"]
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-SEALED/generated-test/test_"
                + scenario_id.lower().replace("-", "_") + ".py",
                "content": test_content,
            },
        }

    def judge(bundle):
        return {"result": "pass", "rationale": "unused"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root, judge=judge, test_author=test_author
    )

    assert report_keys(report) == ["P-SEALED"]
    entry = report_entry(report, "P-SEALED")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-SEALED-001"
    assert field(scenario, "result") == "pass", scenario
    assert field(entry, "overall") == "pass"