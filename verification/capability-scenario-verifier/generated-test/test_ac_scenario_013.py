# hotdocs-criterion: sha256:dbfe0c109b01e621af1914cc61d75331ba89b3ce5772b52960444c8e47a1e2b2
import os
import stat
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, provision_ok):
    # A realizing component, unsealed, with code under gen/foo/.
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
    _write(repo_root / "gen" / "foo" / "foo.py", "def f():\n    return 1\n")

    # The capability with one generated-test scenario.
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
        "Given a wrapped interpreter\n"
        "When the test runs\n"
        "Then it sees HOTDOCS_WRAPPED\n"
        "```\n",
    )

    # The planted wrapper interpreter.
    pywrap = repo_root / "pywrap"
    pywrap.write_text(
        "#!/bin/sh\n"
        + "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n",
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
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter)


def _make_test_author(content):
    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": content},
        }

    return test_author


def _scenario(report, capability_id, scenario_id):
    cap = report[capability_id] if isinstance(report, dict) else getattr(report, capability_id)
    for entry in field(cap, "scenarios"):
        if field(entry, "id") == scenario_id:
            return entry
    raise AssertionError("scenario " + scenario_id + " not in report")


def test_wrapped_interpreter_runs_the_test(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root, provision_ok=True)

    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    assert os.environ.get(\"HOTDOCS_WRAPPED\") == \"1\"\n"
    )
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=_make_test_author(content)
    )
    entry = _scenario(report, "P-X", "CS-X-001")
    assert field(entry, "result") == "pass"


def test_environment_not_ok_fails_without_running(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_WRAPPED", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root, provision_ok=False)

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
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=_make_test_author(content)
    )
    entry = _scenario(report, "P-X", "CS-X-001")
    assert field(entry, "result") == "fail"
    assert not ran.exists()