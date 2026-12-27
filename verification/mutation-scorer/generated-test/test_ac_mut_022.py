# hotdocs-criterion: sha256:13b6bba374989d01d087e8fa04e965921fc216e886305570c217e1869b6e3376
import importlib.util
import sys
import time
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


def _write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def n():\n    return 1 + 1\n")


def _write_test_file(tests_dir):
    tests_dir.mkdir(parents=True)
    path = tests_dir / "test_qux_ready.py"
    path.write_text(
        "import time\n"
        "\n"
        "import pytest\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "@pytest.fixture\n"
        "def ready():\n"
        "    while qux.n() != 2:\n"
        "        time.sleep(0.1)\n"
        "    return True\n"
        "\n"
        "\n"
        "def test_n(ready):\n"
        "    assert qux.n() >= 0\n"
    )
    return path


def test_ac_mut_022_hanging_fixture_mutant_is_killed(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)
    test_file = _write_test_file(tmp_path / "tests")

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        started = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        elapsed = time.monotonic() - started
    finally:
        environment.close()

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert elapsed < 120, "score took " + repr(elapsed) + " seconds"
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []