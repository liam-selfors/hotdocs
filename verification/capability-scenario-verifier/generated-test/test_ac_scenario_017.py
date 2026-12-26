# hotdocs-criterion: sha256:81ecbd9347378e84be4f2fb54b9a03a88b361df035e838f0c3c549b7fc9cc900
import importlib.util
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    return dict(vars(value))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path, kind, gherkin):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"

    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # A realizing component, unsealed, with its code under gen/foo/.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def answer():\n    return 42\n")

    # The capability, with one scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [test-team]\n"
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
        + gherkin + "\n"
        "```\n",
    )

    # Fake test-author and llm-endpoint modules, per the fixtures doc.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': None,\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/test_cs_x_001.py',\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )
    return repo_root


def copy_real_compiler(repo_root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    assert src.is_dir(), "real criterion-compiler not found at " + str(src)
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def only_entry(report):
    capability = field(report, "P-X")
    scenarios = list(field(capability, "scenarios"))
    assert len(scenarios) == 1, scenarios
    return scenarios[0]


def test_model_call_error_reason_is_category_and_message(tmp_path):
    gherkin = "Given the system is ready\nWhen a user acts\nThen it works"
    repo_root = build_repo(tmp_path, "generated-test", gherkin)
    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=test_author
    )

    assert calls, "injected test_author was never called"
    entry = only_entry(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "auth: 401 from backend"


def test_compile_error_reason_is_compile_message(tmp_path):
    gherkin = "Given a wizard appears\nWhen the spell is cast\nThen the castle glows"
    repo_root = build_repo(tmp_path, "compiled", gherkin)
    compiler_dir = copy_real_compiler(repo_root)

    flat = compiler_dir / "criterion_compiler.py"
    path = flat if flat.is_file() else compiler_dir / "criterion_compiler" / "__init__.py"
    compiler = load_module(path, "criterion_compiler_ac_scenario_017")
    parsed = compiler.ParsedCriterion(
        criterion_id="CS-X-001",
        covers="P-X",
        kind="compiled",
        gherkin=gherkin,
        file="specs/product/x.md",
    )
    expected = compiler.compile_criterion(parsed, surface=None)
    assert field(expected, "status") == "error"
    expected_message = field(expected, "message")
    assert isinstance(expected_message, str) and expected_message.strip()

    report = capability_scenario_verifier.run_capability_scenarios(["comp-foo"], repo_root)

    entry = only_entry(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "compiled"
    assert field(entry, "result") == "fail"
    reason = field(entry, "reason")
    assert isinstance(reason, str) and reason.strip()
    assert reason == expected_message


def test_passing_generated_test_entry_has_exactly_id_kind_result(tmp_path):
    gherkin = "Given the system is ready\nWhen a user acts\nThen it works"
    repo_root = build_repo(tmp_path, "generated-test", gherkin)
    calls = []

    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=test_author
    )

    assert calls, "injected test_author was never called"
    entry = as_dict(only_entry(report))
    assert entry == {"id": "CS-X-001", "kind": "generated-test", "result": "pass"}
    assert "reason" not in entry