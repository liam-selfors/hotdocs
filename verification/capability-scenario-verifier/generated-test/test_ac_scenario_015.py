# hotdocs-criterion: sha256:413903e489e4e964dbbee2a2b5f21e70f74d40e64a88da66edc4e23ea914c523
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


EXPECTED_TESTING = (
    "\n## Test driver: alpha\n\nUse the alpha fixture."
    "\n## Test driver: zeta\n\nUse zeta."
)
COMMITTED_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_test_author_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(dict(bundle), default=str) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(COMMITTED_REL) + ", 'content': " + repr(TEST_BODY) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _fake_llm_endpoint_source():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake', 'model_call_error': None}\n"
    )


def _fake_run_environment_source():
    return (
        "import json\n"
        "import shutil\n"
        "import sys\n"
        "import tempfile\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "class RunEnvironment:\n"
        "    def __init__(self, plugin_dir):\n"
        "        self.ok = True\n"
        "        self.failure_message = None\n"
        "        self.interpreter = sys.executable\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.plugin_dir = plugin_dir\n"
        "\n"
        "    def pytest_args(self):\n"
        "        return ['-p', 'hotdocs_run_plugins']\n"
        "\n"
        "    def driver_fixtures(self):\n"
        "        return []\n"
        "\n"
        "    def env_for(self, code_dir):\n"
        "        return {'HOTDOCS_ASSETS': '[]', 'HOTDOCS_DRIVERS': '[]'}\n"
        "\n"
        "    def close(self):\n"
        "        if self.plugin_dir:\n"
        "            shutil.rmtree(self.plugin_dir, ignore_errors=True)\n"
        "            self.plugin_dir = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'failure_message': self.failure_message,\n"
        "                'interpreter': self.interpreter, 'assets': self.assets,\n"
        "                'drivers': self.drivers, 'plugin_dir': self.plugin_dir}\n"
        "\n"
        "\n"
        "def _make():\n"
        "    d = tempfile.mkdtemp()\n"
        "    Path(d, 'hotdocs_run_plugins.py').write_text('', encoding='utf-8')\n"
        "    return RunEnvironment(d)\n"
        "\n"
        "\n"
        "def prepare(component_id, repo_root):\n"
        "    return _make()\n"
        "\n"
        "\n"
        "def prepare_capability(capability_id, repo_root):\n"
        "    return _make()\n"
    )


def _driver_source(name, text):
    return (
        "FIXTURE = " + repr(name + "_driver") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'test_author': " + repr(text) + "}\n"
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


def _build_repo(repo_root, log_path, drivers_line, plant_drivers=True):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", _fake_test_author_source(log_path))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _fake_llm_endpoint_source())
    _write(repo_root / "gen" / "run-environment" / "run_environment.py", _fake_run_environment_source())

    if plant_drivers:
        _write(
            repo_root / "gen" / "driver-alpha" / "driver_alpha.py",
            _driver_source("alpha", "  Use the alpha fixture.  "),
        )
        _write(
            repo_root / "gen" / "driver-zeta" / "driver_zeta.py",
            _driver_source("zeta", "Use zeta."),
        )

    _write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** - a thing.\n")

    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "drivers: " + drivers_line + "\n"
        "---\n"
        "\n"
        "# X capability\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    _write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    _write(
        repo_root / "specs" / "components" / "x" / "interface" / "library.md",
        "# Library\n\n```\nrun() -> int\n```\n",
    )
    _write(repo_root / "gen" / "x" / "x.py", "def run():\n    return 1\n")
    return repo_root


def _run(repo_root):
    return capability_scenario_verifier.run_capability_gates(
        "P-X", Path(repo_root), "fake-model", 0, None
    )


def _read_log(log_path):
    log_path = Path(log_path)
    if not log_path.is_file():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _recorded_bundle(tmp_path):
    log = tmp_path / "log_first.jsonl"
    repo = _build_repo(tmp_path / "repo_first", log, "[zeta, alpha]")
    _run(repo)
    calls = _read_log(log)
    assert len(calls) == 1, calls
    return calls[0]


def _hash_header(bundle, testing):
    payload = {
        "criterion_text": bundle["criterion_text"],
        "requirement_text": bundle["requirement_text"],
        "interface": bundle["interface"],
        "glossary": bundle["glossary"],
        "testing": testing,
    }
    data = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(data.encode("utf-8")).hexdigest()


def test_bundle_testing_joins_sorted_stripped_driver_guidance(tmp_path):
    bundle = _recorded_bundle(tmp_path)
    assert bundle["testing"] == EXPECTED_TESTING


def test_current_committed_test_is_reused(tmp_path):
    bundle = _recorded_bundle(tmp_path)
    log = tmp_path / "log_reuse.jsonl"
    repo = _build_repo(tmp_path / "repo_reuse", log, "[zeta, alpha]")
    _write(repo / COMMITTED_REL, _hash_header(bundle, EXPECTED_TESTING) + "\n" + TEST_BODY)
    _run(repo)
    assert _read_log(log) == []


def test_header_hashing_empty_testing_is_stale(tmp_path):
    bundle = _recorded_bundle(tmp_path)
    log = tmp_path / "log_stale.jsonl"
    repo = _build_repo(tmp_path / "repo_stale", log, "[zeta, alpha]")
    _write(repo / COMMITTED_REL, _hash_header(bundle, "") + "\n" + TEST_BODY)
    _run(repo)
    assert len(_read_log(log)) == 1


def test_unknown_driver_fails_scenario_without_authoring(tmp_path):
    log = tmp_path / "log_unknown.jsonl"
    repo = _build_repo(tmp_path / "repo_unknown", log, "[nosuch]", plant_drivers=False)
    result = _run(repo)
    report = field(result, "capability_scenario_report")
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, scenarios
    scenario = matching[0]
    assert field(scenario, "result") == "fail"
    assert field(scenario, "reason") == "unknown test driver: nosuch"
    assert _read_log(log) == []