# hotdocs-criterion: sha256:351f7ebe62dae6c9d362680982e0fd7c542403f5a3c06aaca67dbb625de4df78
import os
import stat
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** - a thing.\n")
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A component.\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "X = 1\n")
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Given foo is loaded\n"
        "When X is read\n"
        "Then X is 1\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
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
        "        \"file\": {\n"
        "            \"path\": " + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py") + ",\n"
        "            \"content\": " + repr("def test_x():\n    assert True\n") + ",\n"
        "        },\n"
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


def make_stand_in(base, monkeypatch):
    bin_dir = base / "bin"
    bin_dir.mkdir(parents=True)
    log = bin_dir / "sandbox-exec.log"
    script = bin_dir / "sandbox-exec"
    script.write_text(
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + repr(str(log)) + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = /usr/bin/true ]; then exit 0; fi\n"
        "shift 2\n"
        "exec \"$@\"\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    return log


def make_no_tools(base, monkeypatch):
    empty = base / "empty"
    empty.mkdir(parents=True)
    monkeypatch.setenv("PATH", str(empty) + os.pathsep + os.path.dirname(sys.executable))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")


def get_current_record(repo_root):
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    record = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert record.is_file()


def committed_test(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / "generated-test" / "test_cs_x_001.py"


def scenario_entry(report):
    cap = field(report, "P-X")
    scenarios = field(cap, "scenarios")
    entries = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(entries) == 1
    return entries[0]


def read_lines(log):
    if not log.is_file():
        return []
    return log.read_text(encoding="utf-8").splitlines()


def test_contained_rerun_passes_and_uses_sandbox_exec(tmp_path, monkeypatch):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    build_repo(repo_root)
    log = make_stand_in(base, monkeypatch)
    get_current_record(repo_root)

    test_file = committed_test(repo_root)
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(
        "import os\n"
        "def test_x():\n"
        "    assert os.environ[\"HOTDOCS_CONTAINED\"] == \"1\"\n",
        encoding="utf-8",
    )

    before = len(read_lines(log))
    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)
    after_lines = read_lines(log)

    entry = scenario_entry(report)
    assert field(entry, "result") == "pass"

    new_lines = after_lines[before:]
    non_probe = [line for line in new_lines if not line.rstrip().endswith("/usr/bin/true")]
    assert non_probe, "no non-probe sandbox-exec line written during rerun: " + repr(new_lines)


def test_not_contained_refuses_literal_signal(tmp_path, monkeypatch):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    build_repo(repo_root)
    make_no_tools(base, monkeypatch)
    get_current_record(repo_root)

    test_file = committed_test(repo_root)
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(
        "import os\n"
        "def test_x():\n"
        "    assert False\n"
        "    os.kill(-1, 9)\n",
        encoding="utf-8",
    )

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)
    entry = scenario_entry(report)

    assert field(entry, "result") == "fail"
    assert has_field(entry, "environment")
    assert field(entry, "environment") is True
    expected_prefix = (
        "not run while test runs are not contained: "
        + str(test_file.resolve())
        + ":4: signals PID -1; "
    )
    reason = field(entry, "reason")
    assert isinstance(reason, str)
    assert reason.startswith(expected_prefix), repr(reason)