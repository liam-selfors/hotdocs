# hotdocs-criterion: sha256:7e1291edac4b0a64290031046162082c65ada05d3238f3a9fb47f07cff23d090
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
PASSING_BODY = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


FAKE_RUN_ENVIRONMENT_SRC = (
    "import json\n"
    "import shutil\n"
    "import sys\n"
    "import tempfile\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "class RunEnvironment:\n"
    "    def __init__(self):\n"
    "        plug = tempfile.mkdtemp()\n"
    "        (Path(plug) / 'hotdocs_run_plugins.py').write_text('', encoding='utf-8')\n"
    "        self.ok = True\n"
    "        self.failure_message = None\n"
    "        self.interpreter = sys.executable\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.plugin_dir = plug\n"
    "\n"
    "    def pytest_args(self):\n"
    "        return ['-p', 'hotdocs_run_plugins']\n"
    "\n"
    "    def driver_fixtures(self):\n"
    "        return []\n"
    "\n"
    "    def env_for(self, code_dir):\n"
    "        return {'HOTDOCS_ASSETS': json.dumps([]), 'HOTDOCS_DRIVERS': json.dumps([])}\n"
    "\n"
    "    def close(self):\n"
    "        if self.plugin_dir is not None:\n"
    "            shutil.rmtree(self.plugin_dir, ignore_errors=True)\n"
    "            self.plugin_dir = None\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'failure_message': self.failure_message,\n"
    "                'interpreter': self.interpreter, 'assets': self.assets,\n"
    "                'drivers': self.drivers, 'plugin_dir': self.plugin_dir}\n"
    "\n"
    "\n"
    "def prepare(component_id, repo_root):\n"
    "    return RunEnvironment()\n"
    "\n"
    "\n"
    "def prepare_capability(capability_id, repo_root):\n"
    "    return RunEnvironment()\n"
)


FAKE_LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
)


def fake_author_src(log_path):
    return (
        "import json\n"
        "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(dict(bundle), sort_keys=True, default=str) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(SCENARIO_PATH) + ", 'content': " + repr(PASSING_BODY) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def driver_src(name, text):
    return (
        "FIXTURE = " + repr(name + "_session") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {\"test_author\": " + repr(text) + "}\n"
    )


def build_repo(repo_root, log_path, drivers_line, plant_drivers=True):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo_root / "gen" / "run-environment" / "run_environment.py", FAKE_RUN_ENVIRONMENT_SRC)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT_SRC)
    write(repo_root / "gen" / "test-author" / "test_author.py", fake_author_src(log_path))
    if plant_drivers:
        write(repo_root / "gen" / "driver-alpha" / "driver_alpha.py",
              driver_src("alpha", "  Use the alpha fixture.  "))
        write(repo_root / "gen" / "driver-zeta" / "driver_zeta.py",
              driver_src("zeta", "Use zeta."))

    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")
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
        "# Library\n\n```\nping() -> int\n```\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "def ping():\n    return 1\n")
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
        "The widget answers ping.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When ping is called\n"
        "Then it returns 1\n"
        "```\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def header_hash(bundle, testing):
    payload = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary")}
    payload["testing"] = testing
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scenario_entry(result):
    report = field(result, "capability_scenario_report")
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    return scenarios[0]


EXPECTED_TESTING = (
    "\n## Test driver: alpha\n\nUse the alpha fixture.\n## Test driver: zeta\n\nUse zeta."
)


def test_ac_scenario_015(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()

    # 1. testing assembled from sorted drivers' guidance
    repo1 = tmp_path / "repo1"
    log1 = logs / "author1.jsonl"
    build_repo(repo1, log1, "[zeta, alpha]")
    capability_scenario_verifier.run_capability_gates("P-X", repo1, "m")
    calls = read_log(log1)
    assert len(calls) == 1
    bundle = calls[0]
    assert bundle["testing"] == EXPECTED_TESTING

    # 2. committed test whose header hashes that testing: author never called
    repo2 = tmp_path / "repo2"
    log2 = logs / "author2.jsonl"
    build_repo(repo2, log2, "[zeta, alpha]")
    write(
        repo2 / SCENARIO_PATH,
        "# hotdocs-criterion: sha256:" + header_hash(bundle, EXPECTED_TESTING) + "\n" + PASSING_BODY,
    )
    capability_scenario_verifier.run_capability_gates("P-X", repo2, "m")
    assert read_log(log2) == []

    # 3. committed test whose header hashes testing "": author called once
    repo3 = tmp_path / "repo3"
    log3 = logs / "author3.jsonl"
    build_repo(repo3, log3, "[zeta, alpha]")
    write(
        repo3 / SCENARIO_PATH,
        "# hotdocs-criterion: sha256:" + header_hash(bundle, "") + "\n" + PASSING_BODY,
    )
    capability_scenario_verifier.run_capability_gates("P-X", repo3, "m")
    assert len(read_log(log3)) == 1

    # 4. unknown driver: scenario fails, author never called
    repo4 = tmp_path / "repo4"
    log4 = logs / "author4.jsonl"
    build_repo(repo4, log4, "[nosuch]", plant_drivers=False)
    result = capability_scenario_verifier.run_capability_gates("P-X", repo4, "m")
    entry = scenario_entry(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "unknown test driver: nosuch"
    assert read_log(log4) == []