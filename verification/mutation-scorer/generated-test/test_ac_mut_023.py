# hotdocs-criterion: sha256:e18468c82ff9bf416193ca0020254c023b6cd4b8e1e44544db7d3d398e65f2fd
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_ac_mut_023(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n",
    )
    _write(repo_root / "gen" / "qux" / "qux.py", "def n():\n    return 1 + 1\n")

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_source = (
        "import time\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_wait():\n"
        "    while qux.n() != 2:\n"
        "        time.sleep(0.1)\n"
        "    assert True\n"
    )
    for i in range(20):
        test_source += (
            "\n"
            "\n"
            "def test_pad_" + str(i) + "():\n"
            "    time.sleep(0.5)\n"
        )
    test_file = tests_dir / "test_qux_wait.py"
    _write(test_file, test_source)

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
    assert elapsed < 60, "score took " + repr(elapsed) + " seconds"
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert list(field(result, "survivors")) == []