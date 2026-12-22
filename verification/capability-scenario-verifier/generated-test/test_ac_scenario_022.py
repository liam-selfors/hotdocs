# hotdocs-criterion: sha256:113791287a453c83aa0321b24b684b229d8b405201ec31e3050ece8452d07ffb
import os
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


PASS_SOURCE = "def test_x():\n    assert True\n"
FAIL_SOURCE = "def test_x():\n    assert False\n"


def build_repo(tmp_path, source, provision_ok=True):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "forbidden_calls.log"

    # A realizing component, not sealed, with code under gen/foo/.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")

    # The capability, with one compiled scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a value is 1\n"
        "When it runs\n"
        "Then result equals 1\n"
        "```\n",
    )

    # The planted python adapter.
    if provision_ok:
        adapter = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    else:
        adapter = (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter)

    # The fake criterion compiler.
    compiled = {"status": "compiled", "source": source}
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "class ParsedCriterion:\n"
        "    def __init__(self, criterion_id=None, covers=None, kind=None, gherkin=None, file=None):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "\n"
        "def compile_criterion(parsed, surface=None):\n"
        "    return dict(" + repr(compiled) + ")\n",
    )

    # Fakes that must never be loaded or called.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as fh:\n"
        "        fh.write(\"author_test\\n\")\n"
        "    return {\"component_id\": None, \"criterion_id\": bundle[\"criterion_id\"],\n"
        "            \"model\": model, \"seed\": seed, \"prompt_version\": \"v1\",\n"
        "            \"cache_hit\": False,\n"
        "            \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                     \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "            \"model_call_error\": None, \"repair_attempts\": 0, \"probe_findings\": []}\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as fh:\n"
        "        fh.write(\"complete\\n\")\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    # The committed compiled test, which must not be touched.
    committed = repo_root / "verification" / "capabilities" / "P-X" / "compiled" / "test_cs_x_001.py"
    write(committed, "# old")

    return repo_root, committed, log_path


def scenario_entry(report, scenario_id):
    cap = field(report, "P-X")
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return cap, matches[0]


def test_rerun_compiled_scenario_passes_and_leaves_committed_file(tmp_path):
    repo_root, committed, log_path = build_repo(tmp_path, PASS_SOURCE)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    assert isinstance(report, dict) and list(report.keys()) == ["P-X"] or not isinstance(report, dict)
    cap, entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "pass", entry
    assert field(cap, "overall") == "pass", cap
    assert opt(entry, "environment") is None
    assert committed.read_text(encoding="utf-8") == "# old"
    assert not (repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json").exists()
    assert not log_path.exists()


def test_rerun_compiled_scenario_failing_source_fails(tmp_path):
    repo_root, committed, log_path = build_repo(tmp_path, FAIL_SOURCE)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    cap, entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail", entry
    assert field(cap, "overall") == "fail", cap
    assert opt(entry, "environment") is None
    assert committed.read_text(encoding="utf-8") == "# old"
    assert not log_path.exists()


def test_rerun_compiled_scenario_environment_failure(tmp_path):
    repo_root, committed, log_path = build_repo(tmp_path, PASS_SOURCE, provision_ok=False)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    cap, entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail", entry
    assert opt(entry, "environment") is True, entry
    assert field(cap, "overall") == "fail", cap
    assert committed.read_text(encoding="utf-8") == "# old"
    assert not log_path.exists()