# hotdocs-criterion: sha256:26039fdbc4f5e34bdfeaf5e3ac9eb6cc40d55724466cbdf2d8ad10bbf3659a08
import importlib.util
import sys
from pathlib import Path

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _write_fixture(tmp_path):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    component_md = (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    (comp_dir / "component.md").write_text(component_md, encoding="utf-8")

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    code = "def a(x):\n    return x + 1\n\n\ndef b(x):\n    return x * 2\n"
    (code_dir / "qux.py").write_text(code, encoding="utf-8")

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_src = (
        "import time\n"
        + "\n"
        + "import pytest\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "@pytest.fixture(scope=" + repr("module") + ")\n"
        + "def slow():\n"
        + "    time.sleep(2.5)\n"
        + "    return 1\n"
        + "\n"
        + "\n"
        + "def test_a(slow):\n"
        + "    assert isinstance(qux.a(1), int)\n"
        + "\n"
        + "\n"
        + "def test_b(slow):\n"
        + "    assert isinstance(qux.b(3), int)\n"
    )
    test_file = tests_dir / "test_qux_slow.py"
    test_file.write_text(test_src, encoding="utf-8")
    return repo_root, test_file


def test_ac_mut_021_module_fixture_setup_not_counted_in_test_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")

    repo_root, test_file = _write_fixture(tmp_path)

    run_environment = _load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutants") == 2
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 0.5
    assert list(field(result, "survivors")) == ["qux.py:2: x + 1 -> x - 1"]