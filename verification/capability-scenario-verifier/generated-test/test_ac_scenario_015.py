# hotdocs-criterion: sha256:8152fed554dea3d5d1c6de3f73f164f91d71c8da83cce280308e4eb41e113b6c
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


SCENARIO_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
RECORD_PATH = "verification/capabilities/P-X/.provenance.json"
EXPECTED_TESTING = (
    "\n## Test driver: alpha\n\nUse the alpha fixture."
    "\n## Test driver: zeta\n\nUse zeta."
)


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


def make_author_src(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(bundle, default=str) + '\\n')\n"
        "    sid = bundle['criterion_id']\n"
        "    _ = bundle['criterion_text']\n"
        "    path = 'verification/capabilities/P-X/generated-test/test_' + sid.lower().replace('-', '_') + '.py'\n"
        "    content = 'def test_x():\\n    assert True\\n'\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / path\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(content, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id'),\n"
        "        'criterion_id': sid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': path, 'content': content},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {'text': 'ok', 'model': model, 'backend': 'fake', 'model_call_error': None}\n"
)


RUN_ENV_SRC = (
    "import json\n"
    "import shutil\n"
    "import sys\n"
    "import tempfile\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "class _Env:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.failure_message = None\n"
    "        self.interpreter = sys.executable\n"
    "        d = tempfile.mkdtemp()\n"
    "        Path(d, 'hotdocs_run_plugins.py').write_text('', encoding='utf-8')\n"
    "        self.plugin_dir = d\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + '0' * 64,\n"
    "                        'versions': {'python': '3'}, 'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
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
    "        if self.plugin_dir:\n"
    "            shutil.rmtree(self.plugin_dir, ignore_errors=True)\n"
    "        self.plugin_dir = None\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'failure_message': self.failure_message,\n"
    "                'interpreter': self.interpreter, 'assets': self.assets,\n"
    "                'drivers': self.drivers, 'plugin_dir': self.plugin_dir}\n"
    "\n"
    "\n"
    "def prepare(component_id, repo_root):\n"
    "    return _Env()\n"
    "\n"
    "\n"
    "def prepare_capability(capability_id, repo_root):\n"
    "    return _Env()\n"
)


def driver_src(fixture, guidance_text):
    return (
        "FIXTURE = " + repr(fixture) + "\n"
        "\n"
        "\n"
        "class _Session:\n"
        "    def close(self):\n"
        "        pass\n"
        "\n"
        "\n"
        "def open_session(repo_root, tmp_path):\n"
        "    return _Session()\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'test_author': " + repr(guidance_text) + "}\n"
    )


def make_repo(tmp_path, drivers_line, plant_drivers):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "author.log"

    write(repo / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo / "gen" / "test-author" / "test_author.py", make_author_src(log))
    write(repo / "gen" / "llm-endpoint" / "llm_endpoint.py", LLM_ENDPOINT_SRC)
    write(repo / "gen" / "run-environment" / "run_environment.py", RUN_ENV_SRC)

    if plant_drivers:
        write(repo / "gen" / "driver-alpha" / "driver_alpha.py",
              driver_src("alpha_session", "  Use the alpha fixture.  "))
        write(repo / "gen" / "driver-zeta" / "driver_zeta.py",
              driver_src("zeta_session", "Use zeta."))

    write(
        repo / "specs" / "components" / "widget" / "component.md",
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
        repo / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n\n```\nrun() -> int\n```\n",
    )
    write(repo / "gen" / "widget" / "widget.py", "def run():\n    return 1\n")

    write(
        repo / "specs" / "product" / "x.md",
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
    write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")
    return repo, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def criterion_hash(bundle, testing):
    data = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary")}
    data["testing"] = testing
    payload = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def run(repo):
    return capability_scenario_verifier.run_capability_gates("P-X", repo, "m")


def first_run_bundle(tmp_path):
    repo, log = make_repo(tmp_path, "[zeta, alpha]", True)
    run(repo)
    calls = read_log(log)
    assert len(calls) == 1
    return repo, log, calls[0]


def commit_test_and_reset(repo, log, header_hex):
    record = repo / RECORD_PATH
    if record.exists():
        record.unlink()
    write(
        repo / SCENARIO_PATH,
        "# hotdocs-criterion: sha256:" + header_hex + "\n"
        "def test_x():\n    assert True\n",
    )
    log.write_text("", encoding="utf-8")


def test_testing_text_joins_sorted_driver_guidance(tmp_path):
    repo, log, bundle = first_run_bundle(tmp_path)
    assert bundle["testing"] == EXPECTED_TESTING


def test_current_committed_test_is_reused(tmp_path):
    repo, log, bundle = first_run_bundle(tmp_path)
    assert bundle["testing"] == EXPECTED_TESTING
    commit_test_and_reset(repo, log, criterion_hash(bundle, bundle["testing"]))
    run(repo)
    assert read_log(log) == []


def test_committed_test_hashing_empty_testing_is_reauthored(tmp_path):
    repo, log, bundle = first_run_bundle(tmp_path)
    commit_test_and_reset(repo, log, criterion_hash(bundle, ""))
    run(repo)
    assert len(read_log(log)) == 1


def test_unknown_driver_fails_scenario_without_authoring(tmp_path):
    repo, log = make_repo(tmp_path, "[nosuch]", False)
    result = run(repo)
    report = field(result, "capability_scenario_report")
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "result") == "fail"
    assert field(scenario, "reason") == "unknown test driver: nosuch"
    assert read_log(log) == []