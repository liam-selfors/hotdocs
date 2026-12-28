# hotdocs-criterion: sha256:171ae3cd055c9782252db62d1877a0b1f35c0828e1cc167618704df93f0a6784
import os
import sys
from pathlib import Path

import capability_scenario_verifier


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, provision_ok):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n    return 1\n",
    )
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a wrapped interpreter\n"
        "When the scenario runs\n"
        "Then it passes\n"
        "```\n",
    )

    # The planted wrapper interpreter.
    pywrap = repo_root / "pywrap"
    pywrap.write_text(
        "#!/bin/sh\n"
        "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n",
        encoding="utf-8",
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

    # Small fakes for test-author and llm-endpoint, never called here.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    return {\"component_id\": None, \"criterion_id\": bundle[\"criterion_id\"],\n"
        "            \"model\": model, \"seed\": seed, \"prompt_version\": \"v1\",\n"
        "            \"cache_hit\": False,\n"
        "            \"file\": {\"path\": " + repr(TEST_PATH) + ",\n"
        "                     \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "            \"model_call_error\": None, \"repair_attempts\": 0,\n"
        "            \"probe_findings\": []}\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def make_test_author(content, log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }

    return test_author


def scenario_result(report, scenario_id):
    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(entry, "scenarios")
    matching = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matching) == 1, scenarios
    return field(matching[0], "result")


def test_wrapped_interpreter_runs_the_generated_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, provision_ok=True)
    log_path = tmp_path / "author.log"

    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=make_test_author(content, log_path)
    )

    assert log_path.is_file()
    assert scenario_result(report, "CS-X-001") == "pass"


def test_provision_not_ok_fails_and_runs_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, provision_ok=False)
    log_path = tmp_path / "author.log"

    ran = repo_root / "ran.txt"
    content = (
        "import os\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    Path(" + repr(str(ran)) + ").write_text(\"ran\")\n"
        "    Path(\"ran.txt\").write_text(\"ran\")\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=make_test_author(content, log_path)
    )

    assert scenario_result(report, "CS-X-001") == "fail"
    assert not ran.exists()