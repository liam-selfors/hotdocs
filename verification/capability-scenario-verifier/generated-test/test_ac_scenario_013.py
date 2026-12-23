# hotdocs-criterion: sha256:48a255f46f0822d56b8de3f223d78d122f704de10c3f2fd1f0730c6fb53fe195
import os
import stat
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ADAPTER_OK = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": str(Path(repo_root) / \"pywrap\")}\n"
)

ADAPTER_NOT_OK = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
    "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
)

FAKE_LLM_ENDPOINT = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
    "            \"model_call_error\": None}\n"
)

FAKE_TEST_AUTHOR = (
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
    "    }\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, adapter_source):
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
    write(repo_root / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")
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
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the wrapped interpreter\n"
        "When the test runs\n"
        "Then it sees HOTDOCS_WRAPPED\n"
        "```\n",
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_source)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT)
    write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR)

    pywrap = repo_root / "pywrap"
    pywrap.write_text(
        "#!/bin/sh\n"
        "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n",
        encoding="utf-8",
    )
    os.chmod(pywrap, 0o755)
    assert pywrap.stat().st_mode & stat.S_IXUSR


def make_test_author(content):
    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }

    return test_author


def scenario_result(report):
    entry = field(report, CAPABILITY_ID) if isinstance(report, dict) else report[CAPABILITY_ID]
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return field(matches[0], "result")


def test_wrapped_interpreter_runs_the_test(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root, ADAPTER_OK)

    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=make_test_author(content)
    )
    assert scenario_result(report) == "pass"


def test_provision_not_ok_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root, ADAPTER_NOT_OK)

    ran = repo_root / "ran.txt"
    content = (
        "import os\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    Path(" + repr(str(ran)) + ").write_text(\"ran\")\n"
        "    Path(\"ran.txt\").write_text(\"ran\")\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=make_test_author(content)
    )
    assert scenario_result(report) == "fail"
    assert not ran.exists()