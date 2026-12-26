# hotdocs-criterion: sha256:5a4104c34875ecbddb76ad26a719e1d017d2fc9148da32d68257e974f9f5364e
import os
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_wrapper(repo_root):
    wrapper = repo_root / "pywrap"
    wrapper.write_text(
        "#!/bin/sh\n"
        + "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n",
        encoding="utf-8",
    )
    os.chmod(wrapper, 0o755)


def _plant_adapter(repo_root, ok):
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
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _build_fixture(repo_root, ok):
    _plant_wrapper(repo_root)
    _plant_adapter(repo_root, ok)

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
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n    return 1\n",
    )

    _write(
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
        "When the test runs\n"
        "Then it sees HOTDOCS_WRAPPED\n"
        "```\n",
    )

    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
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
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _make_test_author(log_path, content):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }

    return test_author


def _scenario_result(report, scenario_id):
    entry = field(report, "P-X") if not isinstance(report, dict) else report["P-X"]
    scenarios = field(entry, "scenarios")
    for s in scenarios:
        if field(s, "id") == scenario_id:
            return field(s, "result")
    raise AssertionError("scenario " + scenario_id + " not in report: " + repr(report))


def test_wrapped_interpreter_runs_the_test(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root, ok=True)

    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    log_path = tmp_path / "author.log"
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None,
        test_author=_make_test_author(log_path, content),
    )

    assert _scenario_result(report, "CS-X-001") == "pass"


def test_failed_provision_runs_no_test(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root, ok=False)

    ran = repo_root / "ran.txt"
    content = (
        "import os\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    Path(" + repr(str(ran)) + ").write_text(\"ran\")\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    log_path = tmp_path / "author.log"
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None,
        test_author=_make_test_author(log_path, content),
    )

    assert _scenario_result(report, "CS-X-001") == "fail"
    assert not ran.exists()