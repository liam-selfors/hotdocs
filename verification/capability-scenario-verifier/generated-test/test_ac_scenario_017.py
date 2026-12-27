# hotdocs-criterion: sha256:d547eb95b33e60158f14fe36cee5002cffa7b232cfc78f6880495e25a9ccdb68
import importlib.util
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, kind, gherkin_lines):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)

    # A realizing component, not sealed, with its code under gen/widget/.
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
        "# Widget\n"
        "\n"
        "A widget.\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", "def value():\n    return 1\n")

    # The capability with one scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A capability.\n"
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

    # Fake test-author and llm-endpoint modules at the documented paths.
    log_path = repo_root / "fake_calls.log"
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as fh:\n"
        "        fh.write(\"author_test \" + str(bundle[\"criterion_id\"]) + \"\\n\")\n"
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
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def scenario_entries(report, capability_id="P-X"):
    cap = report[capability_id]
    return list(field(cap, "scenarios"))


def live_tree():
    return (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]


def copy_real_compiler(repo_root):
    src = live_tree() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def test_model_call_error_from_test_author_fails_with_category_and_message(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(
        repo_root,
        "generated-test",
        ["Given a widget", "When it is used", "Then it works"],
    )
    log_path = tmp_path / "injected.log"

    def test_author(bundle):
        with open(log_path, "a") as fh:
            fh.write("called\n")
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-widget"], repo_root, test_author=test_author
    )

    assert log_path.is_file() and log_path.read_text().count("called") >= 1
    entries = scenario_entries(report)
    assert len(entries) == 1
    entry = entries[0]
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "auth: 401 from backend"


def test_compiled_scenario_rejected_by_compiler_fails_with_compile_message(tmp_path):
    repo_root = tmp_path / "repo"
    gherkin_lines = [
        "Given a wizard appears suddenly",
        "When a wizard appears",
        "Then the spell equals 5",
    ]
    build_repo(repo_root, "compiled", gherkin_lines)
    compiler_dir = copy_real_compiler(repo_root)

    # Compute the compile error the real compiler gives for this Gherkin.
    flat = compiler_dir / "criterion_compiler.py"
    path = flat if flat.is_file() else compiler_dir / "criterion_compiler" / "__init__.py"
    compiler = load_module(path, "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id="CS-X-001",
        covers="P-X",
        kind="compiled",
        gherkin="".join(line + "\n" for line in gherkin_lines),
        file="specs/product/x.md",
    )
    compiled = compiler.compile_criterion(parsed, surface=None)
    assert field(compiled, "status") == "error"
    expected_message = field(compiled, "message")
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
    assert isinstance(reason, str)
    assert reason.strip() != ""
    assert reason == expected_message


def test_passing_generated_test_entry_is_exactly_id_kind_result(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(
        repo_root,
        "generated-test",
        ["Given a widget", "When it is used", "Then it works"],
    )
    log_path = tmp_path / "injected.log"

    def test_author(bundle):
        with open(log_path, "a") as fh:
            fh.write("called\n")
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

    assert log_path.is_file() and log_path.read_text().count("called") >= 1
    entries = scenario_entries(report)
    assert len(entries) == 1
    entry = entries[0]
    if isinstance(entry, dict):
        assert entry == {"id": "CS-X-001", "kind": "generated-test", "result": "pass"}
    else:
        assert field(entry, "id") == "CS-X-001"
        assert field(entry, "kind") == "generated-test"
        assert field(entry, "result") == "pass"
        assert getattr(entry, "reason", None) is None
        assert getattr(entry, "environment", None) is None
        assert getattr(entry, "rationale", None) is None
    assert "reason" not in (entry if isinstance(entry, dict) else {})