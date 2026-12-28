# hotdocs-criterion: sha256:1356cd0fcbd3e9061eff01b5a98740dbae7a4a3dc88817637747cd46f6ebaee7
import sys
from pathlib import Path

import capability_scenario_verifier


PASS_SOURCE = "def test_x():\n    assert True\n"
FAIL_SOURCE = "def test_x():\n    assert False\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt_field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, compiler_source, provision_ok=True):
    repo_root = Path(repo_root)
    log = repo_root / "fake_calls.log"

    # Realizing component.
    write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    write(repo_root / "gen" / "x" / "x.py", "def value():\n    return 1\n")

    # Capability with one compiled scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a thing is 1\n"
        "When nothing happens\n"
        "Then result equals 1\n"
        "```\n",
    )

    # Planted python adapter.
    if provision_ok:
        provision_body = (
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, "
            "\"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    else:
        provision_body = (
            "    return {\"ok\": False, \"reason\": \"python environment: no lock\", "
            "\"versions\": {},\n"
            "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
        )
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n" + provision_body,
    )

    # Fake criterion compiler.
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
        "    return {\"status\": \"compiled\", \"source\": " + repr(compiler_source) + "}\n",
    )

    # Fake test-author and llm-endpoint (must never be used).
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log)) + ", \"a\") as fh:\n"
        "        fh.write(\"author_test\\n\")\n"
        "    return {\"component_id\": None, \"criterion_id\": bundle[\"criterion_id\"],\n"
        "            \"model\": model, \"seed\": seed, \"prompt_version\": \"v1\",\n"
        "            \"cache_hit\": False,\n"
        "            \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                     \"content\": " + repr(PASS_SOURCE) + "},\n"
        "            \"model_call_error\": None, \"repair_attempts\": 0, \"probe_findings\": []}\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(" + repr(str(log)) + ", \"a\") as fh:\n"
        "        fh.write(\"complete\\n\")\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    committed = (
        repo_root / "verification" / "capabilities" / "P-X" / "compiled" / "test_cs_x_001.py"
    )
    write(committed, "# old")
    return committed


def scenario_entry(report, scenario_id):
    cap = field(report, "P-X") if not isinstance(report, dict) else report["P-X"]
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return cap, matches[0]


def test_compiled_scenario_passes_and_committed_file_untouched(tmp_path):
    committed = build_repo(tmp_path, PASS_SOURCE)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", tmp_path)

    cap, entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "pass"
    assert field(cap, "overall") == "pass"
    assert committed.read_text(encoding="utf-8") == "# old"


def test_compiled_scenario_fails_when_source_fails(tmp_path):
    build_repo(tmp_path, FAIL_SOURCE)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", tmp_path)

    _cap, entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail"


def test_compiled_scenario_fails_with_environment_when_provision_not_ok(tmp_path):
    build_repo(tmp_path, PASS_SOURCE, provision_ok=False)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", tmp_path)

    _cap, entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail"
    assert opt_field(entry, "environment") is True