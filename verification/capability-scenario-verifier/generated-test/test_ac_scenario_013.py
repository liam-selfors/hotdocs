# hotdocs-criterion: sha256:e85205b88a4470cfb7ec4df0f767943be5f41ab274d752c627e080974ab6f0fe
import os
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_fixture(repo_root, provision_ok):
    repo_root = Path(repo_root)

    # Component realizing the capability.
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
    _write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # The capability with one generated-test scenario.
    _write(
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
        "Then it sees the wrapper\n"
        "```\n",
    )

    # The planted wrapper interpreter.
    pywrap = repo_root / "pywrap"
    pywrap.write_text(
        "#!/bin/sh\n"
        "HOTDOCS_WRAPPED=1 exec '" + sys.executable + "' \"$@\"\n"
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
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, "
            "\"lockfile_sha256\": None,\n"
            "            \"interpreter\": str(Path(repo_root) / \"pywrap\")}\n"
        )
    else:
        adapter = (
            "import sys\n"
            "from pathlib import Path\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": \"python environment: no lock\", "
            "\"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter)


def _make_test_author(test_content):
    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": test_content,
            },
        }

    return test_author


def _scenario_result(report):
    entry = field(report, CAPABILITY_ID) if isinstance(report, dict) else getattr(report, CAPABILITY_ID)
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matches) == 1, scenarios
    return field(matches[0], "result")


def test_wrapped_interpreter_scenario_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root, provision_ok=True)

    content = (
        "import os\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    assert os.environ.get(" + repr("HOTDOCS_WRAPPED") + ") == " + repr("1") + "\n"
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=_make_test_author(content)
    )

    assert _scenario_result(report) == "pass"


def test_provision_not_ok_fails_and_runs_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root, provision_ok=False)

    ran = repo_root / "ran.txt"
    content = (
        "import os\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_wrapped():\n"
        "    Path(" + repr(str(ran)) + ").write_text(" + repr("ran") + ")\n"
        "    assert os.environ.get(" + repr("HOTDOCS_WRAPPED") + ") == " + repr("1") + "\n"
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=_make_test_author(content)
    )

    assert _scenario_result(report) == "fail"
    assert not ran.exists()