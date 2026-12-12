# hotdocs-criterion: sha256:bb115f828368cdac74b5c402c267100ed7b103db86f76676a7afc2a93b596922
import os
import stat
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    if isinstance(value, dict):
        return value[name]
    try:
        return value[name]
    except (TypeError, KeyError, IndexError):
        return getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _plant_wrapper(repo_root):
    pywrap = repo_root / "pywrap"
    pywrap.write_text(
        "#!/bin/sh\n"
        + "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n"
    )
    os.chmod(pywrap, 0o755)
    assert pywrap.stat().st_mode & stat.S_IXUSR


def _plant_python_adapter(repo_root, ok):
    if ok:
        source = (
            "import sys\n"
            "from pathlib import Path\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": str(Path(repo_root) / \"pywrap\")}\n"
        )
    else:
        source = (
            "import sys\n"
            "from pathlib import Path\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _plant_fakes(repo_root):
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    _write(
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


def _plant_corpus(repo_root):
    _write(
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
    _write(repo_root / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")
    _write(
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
        "Given the foo component\n"
        "When the wrapped interpreter runs the test\n"
        "Then the test sees the wrapper\n"
        "```\n",
    )


def _build_repo(repo_root, ok):
    repo_root.mkdir(parents=True, exist_ok=True)
    _plant_wrapper(repo_root)
    _plant_python_adapter(repo_root, ok)
    _plant_fakes(repo_root)
    _plant_corpus(repo_root)


def _make_author(content):
    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }
    return test_author


def _scenario_result(report):
    entry = field(report, CAPABILITY_ID)
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return field(matches[0], "result")


def test_wrapped_interpreter_runs_test_and_failed_provision_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)

    # Case 1: the planted wrapper interpreter runs the generated test.
    repo_ok = tmp_path / "ok"
    _build_repo(repo_ok, ok=True)
    content_ok = (
        "import os\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report_ok = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_ok, judge=None, test_author=_make_author(content_ok)
    )
    assert _scenario_result(report_ok) == "pass"

    # Case 2: the python adapter's provision reports ok False.
    repo_bad = tmp_path / "bad"
    _build_repo(repo_bad, ok=False)
    ran = repo_bad / "ran.txt"
    content_bad = (
        "import os\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    with open(" + repr(str(ran)) + ", \"w\") as handle:\n"
        "        handle.write(\"ran\")\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report_bad = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_bad, judge=None, test_author=_make_author(content_bad)
    )
    assert _scenario_result(report_bad) == "fail"
    assert not ran.exists()