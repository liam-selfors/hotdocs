# hotdocs-criterion: sha256:26d686f2803743ec6e9161822826b86061ec0db346fcc7b61b4c311466372179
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def plant_common(repo_root, log_path):
    # Planted python adapter, so no criterion depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    # Fake test-author, matching author_test(bundle, model, seed=, repo_root=, llm_backend=).
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, \"a\") as fh:\n"
        "        fh.write(\"author_test \" + str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    cid = str(bundle[\"criterion_id\"])\n"
        "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\"),\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/fake/generated-test/\" + name,\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    # Fake llm-endpoint, matching complete(prompt, model, *, backend=None, **params).
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, \"a\") as fh:\n"
        "        fh.write(\"complete\\n\")\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def component_md(cid, title, extra_lines):
    return (
        "---\n"
        "id: " + cid + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        + "".join(line + "\n" for line in extra_lines)
        + "---\n"
        "\n"
        "# " + title + "\n"
    )


def capability_md(pid, title, scenario_id):
    return (
        "---\n"
        "id: " + pid + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + pid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a configured project\n"
        "When the capability is exercised\n"
        "Then it behaves as described\n"
        "```\n"
    )


def test_report_keyed_only_by_capabilities_realized_in_blast_radius(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    plant_common(repo_root, log_path)

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md("comp-foo", "Foo", ["realizes: [P-ZERO-EDIT]", "sealed: false"]),
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        component_md("comp-bar", "Bar", ["sealed: false"]),
    )
    write(repo_root / "gen" / "bar" / "bar.py", "VALUE = 2\n")

    write(
        repo_root / "specs" / "product" / "zero-edit.md",
        capability_md("P-ZERO-EDIT", "Zero Edit", "CS-ZERO-EDIT-001"),
    )
    write(
        repo_root / "specs" / "product" / "unrelated.md",
        capability_md("P-UNRELATED", "Unrelated", "CS-UNRELATED-001"),
    )

    calls = []

    def test_author(bundle):
        calls.append(bundle)
        sid = field(bundle, "scenario_id")
        name = "test_" + str(sid).lower().replace("-", "_") + ".py"
        cap = field(bundle, "capability_id")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/" + str(cap) + "/generated-test/" + name,
                "content": "def test_x():\n    assert True\n",
            },
        }

    def judge(bundle):
        return {"result": "pass", "rationale": "fake judge"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"], repo_root, judge=judge, test_author=test_author
    )

    assert report_keys(report) == {"P-ZERO-EDIT"}


def test_sealed_component_code_directory_is_its_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    plant_common(repo_root, log_path)

    write(
        repo_root / "specs" / "components" / "baz" / "component.md",
        component_md(
            "comp-baz",
            "Baz",
            ["realizes: [P-SEALED]", "sealed: true", "source_path: pipeline/baz/"],
        ),
    )
    module_name = "baz_sealed_marker_mod"
    write(
        repo_root / "pipeline" / "baz" / (module_name + ".py"),
        "VALUE = 42\n",
    )
    assert not (repo_root / "gen" / "baz").exists()

    write(
        repo_root / "specs" / "product" / "sealed.md",
        capability_md("P-SEALED", "Sealed", "CS-SEALED-001"),
    )

    calls = []
    test_content = (
        "import " + module_name + "\n"
        "\n"
        "\n"
        "def test_imports_sealed_code():\n"
        "    assert " + module_name + ".VALUE == 42\n"
    )

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-SEALED/generated-test/test_cs_sealed_001.py",
                "content": test_content,
            },
        }

    def judge(bundle):
        return {"result": "pass", "rationale": "fake judge"}

    sys.modules.pop(module_name, None)
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root, judge=judge, test_author=test_author
    )

    assert calls, "the injected test_author was never called"
    assert report_keys(report) == {"P-SEALED"}
    entry = report_entry(report, "P-SEALED")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-SEALED-001"
    assert field(scenario, "result") == "pass", scenario
    assert field(entry, "overall") == "pass"