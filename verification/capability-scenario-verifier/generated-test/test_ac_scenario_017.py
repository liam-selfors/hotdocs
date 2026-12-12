# hotdocs-criterion: sha256:eda1813e370095188df49a3d68ddb0d4c07787d44f0ca00ebefb5a266a800c54
import importlib.util
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


PASSING_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
PASSING_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def entry_for(report, pid):
    if isinstance(report, dict):
        return report[pid]
    try:
        return report[pid]
    except Exception:
        return getattr(report, pid)


def has_key(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(tmp_path, kind, gherkin):
    root = tmp_path / "repo"
    root.mkdir()

    write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    write(
        root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n" + gherkin + "\n```\n",
    )

    write(
        root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    write(
        root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(PASSING_PATH) + ", \"content\": " + repr(PASSING_CONTENT) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    write(
        root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )
    return root


def copy_compiler(root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    shutil.copytree(
        live / "pipeline" / "criterion-compiler",
        root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    base = root / "pipeline" / "criterion-compiler"
    path = base / "criterion_compiler.py"
    if not path.is_file():
        path = base / "criterion_compiler" / "__init__.py"
    return load_module(path, "criterion_compiler")


def only_scenario(report):
    cap = entry_for(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 1
    return scenarios[0]


GT_GHERKIN = "Given the system is set up\nWhen it runs\nThen it works"


def test_model_call_error_reason(tmp_path):
    root = build_repo(tmp_path, "generated-test", GT_GHERKIN)
    log = tmp_path / "author.log"

    def test_author(bundle):
        with open(log, "a") as fh:
            fh.write("called\n")
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], root, judge=None, test_author=test_author
    )
    assert log.is_file() and log.read_text().count("called") >= 1
    entry = only_scenario(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "auth: 401 from backend"


def test_compile_error_reason(tmp_path):
    gherkin = "Given a widget is 1\nWhen a wizard appears\nThen result equals 2"
    root = build_repo(tmp_path, "compiled", gherkin)
    compiler = copy_compiler(root)

    parsed = compiler.ParsedCriterion(
        criterion_id="CS-X-001",
        covers="P-X",
        kind="compiled",
        gherkin=gherkin,
        file=str(root / "specs" / "product" / "x.md"),
    )
    expected = compiler.compile_criterion(parsed, surface=None)
    assert field(expected, "status") == "error"
    expected_message = field(expected, "message")
    assert expected_message

    report = capability_scenario_verifier.run_capability_scenarios(["comp-foo"], root)
    entry = only_scenario(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "result") == "fail"
    reason = field(entry, "reason")
    assert isinstance(reason, str) and reason.strip()
    assert reason == expected_message


def test_passing_entry_has_no_reason(tmp_path):
    root = build_repo(tmp_path, "generated-test", GT_GHERKIN)
    log = tmp_path / "author.log"

    def test_author(bundle):
        with open(log, "a") as fh:
            fh.write("called\n")
        return {
            "model_call_error": None,
            "file": {"path": PASSING_PATH, "content": PASSING_CONTENT},
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], root, judge=None, test_author=test_author
    )
    assert log.is_file() and log.read_text().count("called") >= 1
    entry = only_scenario(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "pass"
    if isinstance(entry, dict):
        assert set(entry.keys()) == {"id", "kind", "result"}
    else:
        assert getattr(entry, "reason", None) is None
        assert getattr(entry, "environment", None) is None
        assert getattr(entry, "rationale", None) is None
    assert not (isinstance(entry, dict) and "reason" in entry)