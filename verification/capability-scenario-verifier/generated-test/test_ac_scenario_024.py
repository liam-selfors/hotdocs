# hotdocs-criterion: sha256:3a4f5b7d6722c1014649f40a10f7a5de588d6487a6402abbcfbedac8cfd6fcf7
import json
import os
import stat
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def build_repo(repo_root):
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
        "# Foo\n"
        "\n"
        "A component realizing P-X.\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "X = 1\n")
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
        "Given the foo component\n"
        "When its value is read\n"
        "Then it is one\n"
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
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\n"
        "            \"path\": " + repr(TEST_REL) + ",\n"
        "            \"content\": " + repr("def test_x():\n    assert True\n") + ",\n"
        "        },\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def install_stand_in(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = bin_dir / "sandbox-exec"
    script.write_text(
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + repr(str(log)) + "\n"
        "for last; do :; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    return log


def no_tool(tmp_path, monkeypatch):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty) + os.pathsep + os.path.dirname(sys.executable))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")


def prepare(tmp_path, monkeypatch, test_lines):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    build_repo(repo_root)
    log = install_stand_in(tmp_path, monkeypatch)
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    record = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert record.is_file()
    json.loads(record.read_text(encoding="utf-8"))
    test_file = repo_root / TEST_REL
    write(test_file, "\n".join(test_lines) + "\n")
    return repo_root, log, test_file


def scenario_entry(report):
    capability = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(capability, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matches) == 1
    return matches[0]


def get(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def test_contained_rerun_runs_with_prefix_and_flag(tmp_path, monkeypatch):
    repo_root, log, _ = prepare(
        tmp_path,
        monkeypatch,
        [
            "import os",
            "",
            "",
            "def test_x():",
            "    assert os.environ[\"HOTDOCS_CONTAINED\"] == \"1\"",
        ],
    )
    before = log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry = scenario_entry(report)
    assert field(entry, "result") == "pass", entry
    after = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    new_lines = after[len(before):]
    non_probe = [line for line in new_lines if not line.rstrip().endswith("/usr/bin/true")]
    assert non_probe, new_lines


def test_uncontained_rerun_refuses_literal_signal(tmp_path, monkeypatch):
    repo_root, _, test_file = prepare(
        tmp_path,
        monkeypatch,
        ["import os", "def test_x():", "    assert False", "    os.kill(-1, 9)"],
    )
    no_tool(tmp_path, monkeypatch)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    entry = scenario_entry(report)
    assert field(entry, "result") == "fail", entry
    assert get(entry, "environment") is True, entry
    expected = (
        "not run while test runs are not contained: "
        + str(test_file.resolve())
        + ":4: signals PID -1; "
    )
    reason = get(entry, "reason")
    assert isinstance(reason, str), entry
    assert reason.startswith(expected), reason