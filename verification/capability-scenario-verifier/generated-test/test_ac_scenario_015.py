# hotdocs-criterion: sha256:cc74e62a4ef01b9bc8006692948377700c4c4e0fb7b7705b8c84425423a692ca
import hashlib
import json
import os
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def driver_adapter(name, text):
    return (
        "FIXTURE = " + repr(name + "_session") + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {\"test_author\": " + repr(text) + "}\n"
        "\n"
        "\n"
        "class _Session:\n"
        "    def close(self):\n"
        "        pass\n"
        "\n"
        "\n"
        "def open_session(repo_root, tmp_path):\n"
        "    return _Session()\n"
    )


def build(repo, drivers, plant_adapters):
    log = repo / "author.log"
    write(repo / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)
    write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    write(
        repo / "specs" / "components" / "foo" / "component.md",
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
    write(
        repo / "specs" / "components" / "foo" / "interface" / "library.md",
        "# Library\n\n```\nvalue() -> int\n```\n",
    )
    write(repo / "gen" / "foo" / "foo.py", "def value():\n    return 1\n")
    write(
        repo / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "drivers: [" + ", ".join(drivers) + "]\n"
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
        "Given a foo\n"
        "When value is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    if plant_adapters:
        write(repo / "gen" / "driver-alpha" / "driver_alpha.py",
              driver_adapter("alpha", "  Use the alpha fixture.  "))
        write(repo / "gen" / "driver-zeta" / "driver_zeta.py",
              driver_adapter("zeta", "Use zeta."))
    write(
        repo / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as f:\n"
        "        f.write(json.dumps(dict(bundle), default=str) + \"\\n\")\n"
        "    return {\"model_call_error\": None, \"file\": {\"path\": "
        + repr(TEST_PATH) + ", \"content\": \"def test_x():\\n    assert True\\n\"}}\n",
    )
    write(
        repo / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    return log


def calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def header_hash(bundle, testing):
    data = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary")}
    data["testing"] = testing
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scenario_entry(result):
    report = field(result, "capability_scenario_report")
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    return next(s for s in scenarios if field(s, "id") == "CS-X-001")


EXPECTED_TESTING = "\n## Test driver: alpha\n\nUse the alpha fixture.\n## Test driver: zeta\n\nUse zeta."


def test_ac_scenario_015(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    # 1. testing text built from the sorted drivers' guidance
    repo_a = tmp_path / "a"
    log_a = build(repo_a, ["zeta", "alpha"], True)
    capability_scenario_verifier.run_capability_gates("P-X", repo_a, "m")
    recorded = calls(log_a)
    assert len(recorded) == 1
    bundle = recorded[0]
    assert bundle["testing"] == EXPECTED_TESTING

    # 2. a current committed test is reused: author never called
    repo_b = tmp_path / "b"
    log_b = build(repo_b, ["zeta", "alpha"], True)
    write(
        repo_b / TEST_PATH,
        "# hotdocs-criterion: sha256:" + header_hash(bundle, EXPECTED_TESTING) + "\n"
        "def test_x():\n    assert True\n",
    )
    capability_scenario_verifier.run_capability_gates("P-X", repo_b, "m")
    assert calls(log_b) == []

    # 3. header hashing testing "" is not current: author called once
    repo_c = tmp_path / "c"
    log_c = build(repo_c, ["zeta", "alpha"], True)
    write(
        repo_c / TEST_PATH,
        "# hotdocs-criterion: sha256:" + header_hash(bundle, "") + "\n"
        "def test_x():\n    assert True\n",
    )
    capability_scenario_verifier.run_capability_gates("P-X", repo_c, "m")
    assert len(calls(log_c)) == 1

    # 4. an unknown driver fails the scenario without calling the author
    repo_d = tmp_path / "d"
    log_d = build(repo_d, ["nosuch"], False)
    result = capability_scenario_verifier.run_capability_gates("P-X", repo_d, "m")
    entry = scenario_entry(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "unknown test driver: nosuch"
    assert calls(log_d) == []