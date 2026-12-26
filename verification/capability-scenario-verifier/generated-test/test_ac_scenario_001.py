# hotdocs-criterion: sha256:cbb4268e7421f35dc3b683c34f5505271783d09f11acb1b0aa79ca1e45ea46e3
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def fake_test_author_module_source():
    return (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\"),\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/\" + name,\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


def fake_llm_endpoint_module_source():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )


def component_md(slug):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )


def capability_md():
    return (
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [test-team]\n"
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
        "```\n"
    )


def build_repo(repo_root):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)
    write(repo_root / "gen" / "test-author" / "test_author.py", fake_test_author_module_source())
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", fake_llm_endpoint_module_source())
    for slug in ("alpha", "beta"):
        write(repo_root / "specs" / "components" / slug / "component.md", component_md(slug))
        write(repo_root / "gen" / slug / (slug + ".py"),
              "def value():\n    return " + repr(slug) + "\n")
    write(repo_root / "specs" / "product" / "x.md", capability_md())


def test_ac_scenario_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    run_log = tmp_path / "test_ran.log"
    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(run_log)) + ", \"a\") as f:\n"
        "        f.write(\"ran\\n\")\n"
        "    assert True\n"
    )

    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": test_content,
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha", "comp-beta"], repo_root, judge=None, test_author=test_author
    )

    # the fake test_author was dispatched for the one scenario
    assert len(calls) == 1
    assert field(calls[0], "scenario_id") == "CS-X-001"

    # the scenario's test was actually run
    assert run_log.is_file(), "the authored test was never run"
    assert run_log.read_text(encoding="utf-8").splitlines() == ["ran"]

    # keyed by the capability's P-id, never by either component
    keys = set(report.keys()) if isinstance(report, dict) else set(vars(report).keys())
    assert keys == {"P-X"}
    assert "comp-alpha" not in keys and "comp-beta" not in keys
    assert "alpha" not in keys and "beta" not in keys

    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    assert field(entry, "overall") == "pass"
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass"