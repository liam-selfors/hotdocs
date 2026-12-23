# hotdocs-criterion: sha256:e53e33c717503408030d83f7ebcd1719acad0b7a580873a0dc5c9c3813d262cc
import importlib.util
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    return dict(vars(value))


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

FAKE_TEST_AUTHOR_SOURCE = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    return {\n"
    "        \"component_id\": None,\n"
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
    "    }\n"
)

FAKE_LLM_ENDPOINT_SOURCE = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
    "            \"model_call_error\": None}\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, kind, gherkin_lines):
    # Component realizing P-X.
    write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "def widget():\n    return 1\n")

    # Capability with one scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + "".join(line + "\n" for line in gherkin_lines)
        + "```\n",
    )

    # Planted python kind adapter.
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # Fake dependencies.
    write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR_SOURCE)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT_SOURCE)


def copy_real_compiler(repo_root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    flat = dst / "criterion_compiler.py"
    return flat if flat.is_file() else dst / "criterion_compiler" / "__init__.py"


def scenario_entries(report):
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    return list(field(cap, "scenarios"))


def test_model_call_error_reason(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(
        repo_root,
        "generated-test",
        ["Given a widget", "When it runs", "Then it works"],
    )
    log = tmp_path / "author.log"

    def test_author(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root, test_author=test_author
    )
    entries = scenario_entries(report)
    assert len(entries) == 1
    entry = entries[0]
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "auth: 401 from backend"
    assert log.is_file() and log.read_text(encoding="utf-8").count("called") >= 1


def test_compile_error_reason(tmp_path):
    repo_root = tmp_path / "repo"
    gherkin_lines = [
        "Given a wizard appears",
        "When a wizard appears",
        "Then a wizard appears",
    ]
    build_repo(repo_root, "compiled", gherkin_lines)
    compiler_path = copy_real_compiler(repo_root)

    compiler = load_module(compiler_path, "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id="CS-X-001",
        covers="P-X",
        kind="compiled",
        gherkin="".join(line + "\n" for line in gherkin_lines),
        file="specs/product/x.md",
    )
    expected = compiler.compile_criterion(parsed, surface=None)
    assert expected["status"] == "error"
    expected_message = expected["message"]
    assert isinstance(expected_message, str) and expected_message.strip()

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root
    )
    entries = scenario_entries(report)
    assert len(entries) == 1
    entry = entries[0]
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "compiled"
    assert field(entry, "result") == "fail"
    reason = field(entry, "reason")
    assert isinstance(reason, str) and reason.strip()
    assert reason == expected_message


def test_passing_entry_has_exact_keys(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(
        repo_root,
        "generated-test",
        ["Given a widget", "When it runs", "Then it works"],
    )

    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root, test_author=test_author
    )
    entries = scenario_entries(report)
    assert len(entries) == 1
    entry = as_dict(entries[0])
    assert entry == {"id": "CS-X-001", "kind": "generated-test", "result": "pass"}
    assert "reason" not in entry