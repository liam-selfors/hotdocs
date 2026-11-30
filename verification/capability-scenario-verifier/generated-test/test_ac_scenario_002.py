# hotdocs-criterion: sha256:e1f0879905c05232d3f0a53a5d092a63ef8525e7a16ef6b61cb48686289dfb1e
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_keys(report):
    if isinstance(report, dict):
        return set(report.keys())
    if hasattr(report, "keys"):
        return set(report.keys())
    if hasattr(report, "to_dict"):
        return set(report.to_dict().keys())
    return set(vars(report).keys())


def report_entry(report, key):
    if isinstance(report, dict) or hasattr(report, "__getitem__"):
        return report[key]
    if hasattr(report, "to_dict"):
        return report.to_dict()[key]
    return getattr(report, key)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def plant_kind_python(repo_root):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def plant_fake_llm_endpoint(repo_root, log_path):
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def plant_fake_test_author(repo_root, log_path, rel_path, content):
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('author_test\\n')\n"
        "    return {\n"
        "        \"component_id\": \"\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(rel_path) + ", \"content\": " + repr(content) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )


def component_md(slug, realizes_line, sealed_lines):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [test-team]\n"
    )
    if realizes_line is not None:
        text += realizes_line + "\n"
    text += sealed_lines
    text += "---\n\n# " + slug.capitalize() + "\n\nA fixture component.\n"
    return text


def capability_md(cap_id, title, scenario_id, kind):
    return (
        "---\n"
        "id: " + cap_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + cap_id + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given a fixture capability\n"
        "When its scenario runs\n"
        "Then it holds\n"
        "```\n"
    )


def test_report_keys_only_capabilities_realized_in_blast_radius(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")

    plant_kind_python(repo_root)
    plant_fake_llm_endpoint(repo_root, log_path)
    plant_fake_test_author(
        repo_root,
        log_path,
        "verification/capabilities/P-ZERO-EDIT/generated-test/test_cs_zero_edit_001.py",
        "def test_x():\n    assert True\n",
    )

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md("foo", "realizes: [P-ZERO-EDIT]", "sealed: false\n"),
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")
    write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        component_md("bar", None, "sealed: false\n"),
    )
    write(repo_root / "gen" / "bar" / "bar.py", "VALUE = 2\n")

    write(
        repo_root / "specs" / "product" / "zero-edit.md",
        capability_md("P-ZERO-EDIT", "Zero edit", "CS-ZERO-EDIT-001", "llm-judge"),
    )
    write(
        repo_root / "specs" / "product" / "unrelated.md",
        capability_md("P-UNRELATED", "Unrelated", "CS-UNRELATED-001", "llm-judge"),
    )

    def judge(bundle):
        with open(log_path, "a") as fh:
            fh.write("judge\n")
        return {"result": "pass", "rationale": "ok"}

    def test_author(bundle):
        with open(log_path, "a") as fh:
            fh.write("test_author\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-ZERO-EDIT/generated-test/test_cs_zero_edit_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"], repo_root, judge=judge, test_author=test_author
    )

    assert report_keys(report) == {"P-ZERO-EDIT"}


def test_sealed_component_code_directory_is_its_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")

    rel_path = "verification/capabilities/P-SEALED/generated-test/test_cs_sealed_001.py"
    test_content = (
        "from pathlib import Path\n"
        "\n"
        "import baz_sealed_code\n"
        "\n"
        "\n"
        "def test_cs_sealed_001():\n"
        "    assert baz_sealed_code.VALUE == 42\n"
        "    assert 'pipeline' in Path(baz_sealed_code.__file__).resolve().parts\n"
    )

    plant_kind_python(repo_root)
    plant_fake_llm_endpoint(repo_root, log_path)
    plant_fake_test_author(repo_root, log_path, rel_path, test_content)

    write(
        repo_root / "specs" / "components" / "baz" / "component.md",
        component_md(
            "baz",
            "realizes: [P-SEALED]",
            "sealed: true\nsource_path: pipeline/baz/\n",
        ),
    )
    write(repo_root / "pipeline" / "baz" / "baz_sealed_code.py", "VALUE = 42\n")
    assert not (repo_root / "gen" / "baz").exists()

    write(
        repo_root / "specs" / "product" / "sealed.md",
        capability_md("P-SEALED", "Sealed", "CS-SEALED-001", "generated-test"),
    )

    def judge(bundle):
        with open(log_path, "a") as fh:
            fh.write("judge\n")
        return {"result": "pass", "rationale": "ok"}

    def test_author(bundle):
        with open(log_path, "a") as fh:
            fh.write("test_author\n")
        return {
            "model_call_error": None,
            "file": {"path": rel_path, "content": test_content},
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root, judge=judge, test_author=test_author
    )

    assert report_keys(report) == {"P-SEALED"}
    entry = report_entry(report, "P-SEALED")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-SEALED-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass", scenario
    assert field(entry, "overall") == "pass"