# hotdocs-criterion: sha256:bd1608eb9258955c86d72304ae9595c96cb9d8beb12216b18918ccb1212601da
import os
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def build_repo(repo_root, provision_ok):
    repo_root.mkdir(parents=True, exist_ok=True)

    # A realizing, unsealed component with code under gen/<slug>/.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # The capability with one generated-test scenario.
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
        "Given a wrapped interpreter\n"
        "When the scenario test runs\n"
        "Then it sees HOTDOCS_WRAPPED set to 1\n"
        "```\n",
    )

    # The planted wrapper interpreter.
    pywrap = write(
        repo_root / "pywrap",
        "#!/bin/sh\n"
        + "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n",
    )
    os.chmod(pywrap, 0o755)

    # The planted python adapter.
    if provision_ok:
        adapter = (
            "import sys\n"
            "from pathlib import Path\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": str(Path(repo_root) / \"pywrap\")}\n"
        )
    else:
        adapter = (
            "import sys\n"
            "from pathlib import Path\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter)

    # Small fake dependency modules, matching their documented shapes.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(TEST_PATH) + ",\n"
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
    return repo_root


def make_test_author(content):
    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }
    return test_author


def scenario_result(report):
    entry = report[CAPABILITY_ID] if isinstance(report, dict) else getattr(report, CAPABILITY_ID)
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return field(matches[0], "result")


def test_wrapped_interpreter_runs_generated_test_and_passes(tmp_path):
    repo_root = build_repo(tmp_path / "repo_ok", provision_ok=True)
    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_test_author(content)
    )
    assert scenario_result(report) == "pass"


def test_failed_provision_runs_no_test_and_fails(tmp_path):
    repo_root = build_repo(tmp_path / "repo_bad", provision_ok=False)
    ran = repo_root / "ran.txt"
    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    with open(" + repr(str(ran)) + ", \"w\") as fh:\n"
        "        fh.write(\"ran\\n\")\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_test_author(content)
    )
    assert scenario_result(report) == "fail"
    assert not ran.exists()