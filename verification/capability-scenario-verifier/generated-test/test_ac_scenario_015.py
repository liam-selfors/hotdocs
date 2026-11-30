# hotdocs-criterion: sha256:72ed5cb2fd3b345c6c7e50c66d1b06b2c4eb2edd9a814fb0a3c35302d69238a1
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
)

RUN_ENV_SRC = (
    "import shutil\n"
    "import sys\n"
    "import tempfile\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "class RunEnvironment:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.failure_message = None\n"
    "        self.interpreter = sys.executable\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        d = tempfile.mkdtemp()\n"
    "        (Path(d) / \"hotdocs_run_plugins.py\").write_text(\"\")\n"
    "        self.plugin_dir = d\n"
    "\n"
    "    def pytest_args(self):\n"
    "        return [\"-p\", \"hotdocs_run_plugins\"]\n"
    "\n"
    "    def driver_fixtures(self):\n"
    "        return []\n"
    "\n"
    "    def env_for(self, code_dir):\n"
    "        return {\"HOTDOCS_ASSETS\": \"[]\", \"HOTDOCS_DRIVERS\": \"[]\"}\n"
    "\n"
    "    def close(self):\n"
    "        if self.plugin_dir:\n"
    "            shutil.rmtree(self.plugin_dir, ignore_errors=True)\n"
    "        self.plugin_dir = None\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {\"ok\": self.ok, \"failure_message\": self.failure_message,\n"
    "                \"interpreter\": self.interpreter, \"assets\": self.assets,\n"
    "                \"drivers\": self.drivers, \"plugin_dir\": self.plugin_dir}\n"
    "\n"
    "\n"
    "def prepare(component_id, repo_root):\n"
    "    return RunEnvironment()\n"
    "\n"
    "\n"
    "def prepare_capability(capability_id, repo_root):\n"
    "    return RunEnvironment()\n"
)


def make_author_src(log_path):
    return (
        "import hashlib\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REL = " + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py") + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, \"a\") as f:\n"
        "        f.write(json.dumps(bundle, sort_keys=True, default=str) + \"\\n\")\n"
        "    keys = [\"criterion_text\", \"requirement_text\", \"interface\", \"glossary\", \"testing\"]\n"
        "    payload = json.dumps({k: bundle[k] for k in keys}, sort_keys=True,\n"
        "                         ensure_ascii=False, separators=(\",\", \":\"))\n"
        "    hexd = hashlib.sha256(payload.encode(\"utf-8\")).hexdigest()\n"
        "    content = \"# hotdocs-criterion: sha256:\" + hexd + \"\\n\" + \"def test_x():\\n    assert True\\n\"\n"
        "    target = Path(repo_root) / REL\n"
        "    target.parent.mkdir(parents=True, exist_ok=True)\n"
        "    target.write_text(content, encoding=\"utf-8\")\n"
        "    return {\n"
        "        \"component_id\": bundle[\"component_id\"],\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": REL, \"content\": content},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


def driver_src(name, guidance_text):
    return (
        "FIXTURE = " + repr(name + "_session") + "\n"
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
        "    return {\"test_author\": " + repr(guidance_text) + "}\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, drivers_line, log_path, drivers):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", LLM_ENDPOINT_SRC)
    write(repo_root / "gen" / "run-environment" / "run_environment.py", RUN_ENV_SRC)
    write(repo_root / "gen" / "test-author" / "test_author.py", make_author_src(log_path))
    for name, text in drivers:
        write(repo_root / "gen" / ("driver-" + name) / ("driver_" + name.replace("-", "_") + ".py"),
              driver_src(name, text))

    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")

    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    write(
        repo_root / "specs" / "components" / "widget" / "interface" / "library.md",
        "# Library\n\n```\nwidget() -> int\n```\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "def widget():\n    return 1\n")

    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        + drivers_line + "\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "The widget works.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When it is used\n"
        "Then it returns 1\n"
        "```\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def scenario_entries(result):
    report = field(result, "capability_scenario_report")
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    return field(cap, "scenarios")


def test_testing_guidance_joined_and_hashed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    build_repo(
        repo_root,
        "drivers: [zeta, alpha]",
        log_path,
        [("alpha", "  Use the alpha fixture.  "), ("zeta", "Use zeta.")],
    )

    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, model="fake-model", seed=0, llm_backend=None
    )

    calls = read_log(log_path)
    assert len(calls) == 1
    bundle = calls[0]
    expected_testing = (
        "\n## Test driver: alpha\n\nUse the alpha fixture.\n## Test driver: zeta\n\nUse zeta."
    )
    assert bundle["testing"] == expected_testing

    payload = json.dumps(
        {
            "criterion_text": bundle["criterion_text"],
            "requirement_text": bundle["requirement_text"],
            "interface": bundle["interface"],
            "glossary": bundle["glossary"],
            "testing": expected_testing,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    expected_hex = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    written = repo_root / "verification" / "capabilities" / "P-X" / "generated-test" / "test_cs_x_001.py"
    assert written.is_file()
    first_line = written.read_text(encoding="utf-8").splitlines()[0]
    assert first_line == "# hotdocs-criterion: sha256:" + expected_hex


def test_unknown_driver_fails_without_author_call(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    build_repo(repo_root, "drivers: [nosuch]", log_path, [])

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, model="fake-model", seed=0, llm_backend=None
    )

    entries = scenario_entries(result)
    matching = [e for e in entries if field(e, "id") == "CS-X-001"]
    assert len(matching) == 1
    entry = matching[0]
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "unknown test driver: nosuch"
    assert read_log(log_path) == []