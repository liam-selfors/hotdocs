# hotdocs-criterion: sha256:9023931ca70f1d3066763a1fbe9b29674116e489c656fcf6d1ab1d080bc0e6fa
"""AC-SCENARIO-015: the `testing` field of the criterion bundle built for a
capability's generated-test scenario, and its role in test reuse.

The bundle carrying `testing` is the one `test-author`'s `author_test`
receives, from the `test_author` callable that `run_capability_gates` builds
itself (R-SCENARIO-007) and hands to `run_capability_scenarios`. So the
"author backend" here is a fake `test-author` module planted under the
temporary repo_root. It logs every bundle it receives to a file the test
controls.
"""
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


EXPECTED_TESTING = (
    "\n## Test driver: alpha\n\nUse the alpha fixture."
    "\n## Test driver: zeta\n\nUse zeta."
)
TEST_REL_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_test_author_source(log_path):
    lines = [
        "import json",
        "from pathlib import Path",
        "",
        "LOG_PATH = " + repr(str(log_path)),
        "TEST_REL_PATH = " + repr(TEST_REL_PATH),
        "TEST_BODY = " + repr(TEST_BODY),
        "",
        "",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):",
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(dict(bundle), default=str) + '\\n')",
        "    if repo_root is not None:",
        "        target = Path(repo_root) / TEST_REL_PATH",
        "        target.parent.mkdir(parents=True, exist_ok=True)",
        "        target.write_text(TEST_BODY, encoding='utf-8')",
        "    return {",
        "        'component_id': bundle['component_id'] if 'component_id' in bundle else None,",
        "        'criterion_id': bundle['criterion_id'],",
        "        'model': model,",
        "        'seed': seed,",
        "        'prompt_version': 'v1',",
        "        'cache_hit': False,",
        "        'file': {'path': TEST_REL_PATH, 'content': TEST_BODY},",
        "        'model_call_error': None,",
        "        'repair_attempts': 0,",
        "        'probe_findings': [],",
        "    }",
        "",
    ]
    return "\n".join(lines)


def _fake_llm_endpoint_source():
    lines = [
        "def complete(prompt, model, *, backend=None, **params):",
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',",
        "            'model_call_error': None}",
        "",
    ]
    return "\n".join(lines)


def _fake_run_environment_source():
    lines = [
        "import os",
        "import shutil",
        "import sys",
        "import tempfile",
        "",
        "",
        "class _Env:",
        "    def __init__(self):",
        "        self.ok = True",
        "        self.failure_message = None",
        "        self.interpreter = sys.executable",
        "        self.assets = []",
        "        self.drivers = []",
        "        d = tempfile.mkdtemp()",
        "        with open(os.path.join(d, 'hotdocs_run_plugins.py'), 'w') as fh:",
        "            fh.write('')",
        "        self.plugin_dir = d",
        "",
        "    def pytest_args(self):",
        "        return ['-p', 'hotdocs_run_plugins']",
        "",
        "    def driver_fixtures(self):",
        "        return []",
        "",
        "    def env_for(self, code_dir):",
        "        return {'HOTDOCS_ASSETS': '[]', 'HOTDOCS_DRIVERS': '[]'}",
        "",
        "    def close(self):",
        "        if self.plugin_dir:",
        "            shutil.rmtree(self.plugin_dir, ignore_errors=True)",
        "        self.plugin_dir = None",
        "",
        "    def to_dict(self):",
        "        return {'ok': self.ok, 'failure_message': self.failure_message,",
        "                'interpreter': self.interpreter, 'assets': self.assets,",
        "                'drivers': self.drivers, 'plugin_dir': self.plugin_dir}",
        "",
        "",
        "def prepare(component_id, repo_root):",
        "    return _Env()",
        "",
        "",
        "def prepare_capability(capability_id, repo_root):",
        "    return _Env()",
        "",
    ]
    return "\n".join(lines)


def _kind_python_source():
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def _driver_source(guidance_text):
    return (
        "def guidance():\n"
        "    return {\"test_author\": " + repr(guidance_text) + "}\n"
    )


def build_repo(root, drivers_line, plant_drivers=True):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    log_path = root / "author_calls.log"

    _write(root / "gen" / "kind-python" / "kind_python.py", _kind_python_source())
    _write(root / "gen" / "test-author" / "test_author.py", _fake_test_author_source(log_path))
    _write(root / "gen" / "llm-endpoint" / "llm_endpoint.py", _fake_llm_endpoint_source())
    _write(root / "gen" / "run-environment" / "run_environment.py", _fake_run_environment_source())

    if plant_drivers:
        _write(root / "gen" / "driver-alpha" / "driver_alpha.py",
               _driver_source("  Use the alpha fixture.  "))
        _write(root / "gen" / "driver-zeta" / "driver_zeta.py",
               _driver_source("Use zeta."))

    _write(root / "specs" / "glossary.md",
           "# Glossary\n\n- **Widget** \u2014 a thing the system makes.\n")

    _write(
        root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "drivers: " + drivers_line + "\n"
        "---\n"
        "\n"
        "# X capability\n"
        "\n"
        "The system makes widgets.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget count of 1\n"
        "When nothing happens\n"
        "Then the widget count is 1\n"
        "```\n",
    )

    _write(
        root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X component\n"
        "\n"
        "Makes widgets.\n",
    )
    _write(
        root / "specs" / "components" / "x" / "interface" / "library.md",
        "# Library\n\n```\nwidget_count() -> int\n```\n",
    )
    _write(root / "gen" / "x" / "x.py", "def widget_count():\n    return 1\n")
    return root, log_path


def read_calls(log_path):
    log_path = Path(log_path)
    if not log_path.is_file():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def run_gates(repo_root):
    return capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, model="fake-model", seed=0, llm_backend=None
    )


def scenario_entry(result):
    report = field(result, "capability_scenario_report")
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matches) == 1, scenarios
    return matches[0]


def header_for(bundle, testing):
    payload = {
        "criterion_text": bundle["criterion_text"],
        "requirement_text": bundle["requirement_text"],
        "interface": bundle["interface"],
        "glossary": bundle["glossary"],
        "testing": testing,
    }
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def probe_bundle(tmp_path):
    root, log_path = build_repo(tmp_path / "probe", "[zeta, alpha]")
    run_gates(root)
    calls = read_calls(log_path)
    assert len(calls) == 1, calls
    return calls[0]


def test_testing_joins_sorted_driver_guidance(tmp_path):
    root, log_path = build_repo(tmp_path / "repo", "[zeta, alpha]")
    run_gates(root)
    calls = read_calls(log_path)
    assert len(calls) == 1, calls
    assert calls[0]["testing"] == EXPECTED_TESTING


def test_current_committed_test_is_reused_without_calling_author(tmp_path):
    bundle = probe_bundle(tmp_path)

    root, log_path = build_repo(tmp_path / "reuse", "[zeta, alpha]")
    _write(root / TEST_REL_PATH, header_for(bundle, EXPECTED_TESTING) + "\n" + TEST_BODY)

    run_gates(root)
    assert read_calls(log_path) == []


def test_committed_test_hashing_empty_testing_is_not_current(tmp_path):
    bundle = probe_bundle(tmp_path)

    root, log_path = build_repo(tmp_path / "stale", "[zeta, alpha]")
    _write(root / TEST_REL_PATH, header_for(bundle, "") + "\n" + TEST_BODY)

    run_gates(root)
    assert len(read_calls(log_path)) == 1


def test_unknown_driver_fails_scenario_without_calling_author(tmp_path):
    root, log_path = build_repo(tmp_path / "nosuch", "[nosuch]", plant_drivers=False)
    assert not (root / "gen" / "driver-nosuch").exists()

    result = run_gates(root)
    entry = scenario_entry(result)
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "unknown test driver: nosuch"
    assert read_calls(log_path) == []