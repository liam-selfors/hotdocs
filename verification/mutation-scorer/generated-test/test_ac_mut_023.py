# hotdocs-criterion: sha256:647b8e0e602094cc14e52c7c85e6e116fdbe93ec727a5fe5bf5191f9e3e491b4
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


def _write_fixture(tmp_path):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def n():\n    return 1 + 1\n")

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    source = (
        "import time\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "def test_wait():\n"
        + "    while qux.n() != 2:\n"
        + "        time.sleep(0.1)\n"
        + "    assert True\n"
    )
    for i in range(10):
        source += (
            "\n"
            + "\n"
            + "def test_pad_" + str(i) + "():\n"
            + "    time.sleep(0.4)\n"
        )
    test_file = tests_dir / "test_qux_wait.py"
    test_file.write_text(source)
    return repo_root, test_file


def test_ac_mut_023_test_own_limit_kills_hanging_mutant_fast(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")

    repo_root, test_file = _write_fixture(tmp_path)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True

        start = time.monotonic()
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        elapsed = time.monotonic() - start
    finally:
        environment.close()

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert elapsed < 25, "score took " + repr(elapsed) + " seconds"
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []