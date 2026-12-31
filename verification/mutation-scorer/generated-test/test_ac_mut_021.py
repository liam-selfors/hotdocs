# hotdocs-criterion: sha256:b935f02ba3662196a65e8ff6a966e8ce979ca53dcde604855e3816a3c571c891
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


QUX_SOURCE = "def a(x):\n    return x + 1\n\n\ndef b(x):\n    return x * 2\n"

TEST_SOURCE = (
    "import time\n"
    "\n"
    "import pytest\n"
    "\n"
    "import qux\n"
    "\n"
    "\n"
    "@pytest.fixture(scope=\"module\")\n"
    "def slow():\n"
    "    time.sleep(2.5)\n"
    "    return 1\n"
    "\n"
    "\n"
    "def test_a(slow):\n"
    "    assert isinstance(qux.a(1), int)\n"
    "\n"
    "\n"
    "def test_b(slow):\n"
    "    assert isinstance(qux.b(3), int)\n"
)


def _write_fixture(tmp_path):
    repo_root = tmp_path / "repo"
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
    (code_dir / "qux.py").write_text(QUX_SOURCE)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_slow_fixture.py"
    test_file.write_text(TEST_SOURCE)
    return repo_root, test_file.resolve()


def test_ac_mut_021_fixture_setup_does_not_count_against_test_limit(tmp_path, monkeypatch):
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
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file)], environment
        )

        assert field(result, "mutation_error") is None
        assert field(result, "mutants") == 2
        assert field(result, "killed") == 1
        assert field(result, "mutation_score") == 0.5
        assert list(field(result, "survivors")) == ["qux.py:2: x + 1 -> x - 1"]
    finally:
        environment.close()