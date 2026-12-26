# hotdocs-criterion: sha256:5e5d9e796d74b78748c33700bafc3a065d04e2b9e77203906bfcba2433d1deea
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_ID = "CS-X-001"
CAPABILITY_ID = "P-X"
TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"
EXPECTED_TESTING = (
    "\n## Test driver: alpha\n\nUse the alpha fixture."
    "\n## Test driver: zeta\n\nUse zeta."
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def driver_source(name, text):
    return (
        "FIXTURE = " + repr(name + "_session") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("test_author") + ": " + repr(text) + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {}, 'lockfile_sha256': None}\n"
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


def build_repo(repo_root, log_path, drivers_line, plant_drivers=True):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    # planted python kind adapter
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # glossary
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")

    # realizing component
    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n\n```\nrun() -> int\n```\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "def run():\n    return 1\n")

    # capability
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "drivers: " + drivers_line + "\n"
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
        "Given a widget\n"
        "When it runs\n"
        "Then it returns one\n"
        "```\n",
    )

    if plant_drivers:
        write(
            repo_root / "gen" / "driver-alpha" / "driver_alpha.py",
            driver_source("alpha", "  Use the alpha fixture.  "),
        )
        write(
            repo_root / "gen" / "driver-zeta" / "driver_zeta.py",
            driver_source("zeta", "Use zeta."),
        )

    # fake test-author recording the bundle it receives
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(dict(bundle), default=str) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(TEST_REL) + ", 'content': " + repr(TEST_BODY) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # fake llm-endpoint
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )
    return repo_root


def read_log(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def header_for(bundle, testing):
    keyed = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary")}
    keyed["testing"] = testing
    text = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def run(repo_root):
    return capability_scenario_verifier.run_capability_gates(CAPABILITY_ID, Path(repo_root), "m")


def scenario_entry(result):
    report = field(result, "capability_scenario_report")
    cap = report[CAPABILITY_ID] if isinstance(report, dict) else getattr(report, CAPABILITY_ID)
    scenarios = field(cap, "scenarios")
    for s in scenarios:
        if field(s, "id") == SCENARIO_ID:
            return s
    raise AssertionError("scenario not in report: " + repr(scenarios))


def test_ac_scenario_015(tmp_path):
    # 1. testing is built from the sorted drivers' guidance
    log1 = tmp_path / "author1.log"
    repo1 = build_repo(tmp_path / "repo1", log1, "[zeta, alpha]")
    run(repo1)
    calls = read_log(log1)
    assert len(calls) == 1, calls
    bundle = calls[0]
    assert bundle["testing"] == EXPECTED_TESTING

    # 2. a current committed test is reused: author never called
    log2 = tmp_path / "author2.log"
    repo2 = build_repo(tmp_path / "repo2", log2, "[zeta, alpha]")
    write(repo2 / TEST_REL, header_for(bundle, bundle["testing"]) + "\n" + TEST_BODY)
    run(repo2)
    assert read_log(log2) == []

    # 3. a committed test whose header hashes testing "" is not current
    log3 = tmp_path / "author3.log"
    repo3 = build_repo(tmp_path / "repo3", log3, "[zeta, alpha]")
    write(repo3 / TEST_REL, header_for(bundle, "") + "\n" + TEST_BODY)
    run(repo3)
    assert len(read_log(log3)) == 1

    # 4. an unknown driver fails the scenario without authoring
    log4 = tmp_path / "author4.log"
    repo4 = build_repo(tmp_path / "repo4", log4, "[nosuch]", plant_drivers=False)
    result = run(repo4)
    entry = scenario_entry(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "unknown test driver: nosuch"
    assert read_log(log4) == []