# hotdocs-criterion: sha256:f5173948d67ae2e571a3dc3ebd60e68b462c7f908cb53ae2425603d65c2b274b
import importlib.util
import sys
from pathlib import Path

import pytest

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


BLOCK_LINES = ["def _is_gen(name):", "    return name == 'gen'"]


def _build_fixture(base, owner, copy_return_line):
    repo_root = base / "repo"
    tests_dir = base / "tests"
    tests_dir.mkdir(parents=True)

    comp_dir = repo_root / "specs" / "components" / "qux"
    (comp_dir / "interface").mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    (comp_dir / "interface" / "library.md").write_text(
        "# Library\n"
        "\n"
        "The importable module is `qux`.\n"
        "\n"
        "Implements: `specs/architecture/loader.md`\n"
    )

    arch_dir = repo_root / "specs" / "architecture"
    arch_dir.mkdir(parents=True)
    (arch_dir / "loader.md").write_text(
        "---\n"
        "id: arch-loader\n"
        "title: Loader\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Loader\n"
        "\n"
        "An implementing component copies the block below verbatim between\n"
        "the shared-code markers.\n"
        "\n"
        "```python shared=finder\n"
        + BLOCK_LINES[0]
        + "\n"
        + BLOCK_LINES[1]
        + "\n"
        "```\n"
        "Tested by: " + owner + "\n"
    )

    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(
        "# hotdocs-shared begin finder\n"
        + BLOCK_LINES[0]
        + "\n"
        + copy_return_line
        + "\n"
        "# hotdocs-shared end finder\n"
        "\n"
        "\n"
        "def g(a, b):\n"
        "    return a < b\n"
    )

    test_file = tests_dir / "test_qux_g.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_g():\n"
        "    assert qux.g(1, 2) is True\n"
        "    assert qux.g(2, 1) is False\n"
        "    assert qux.g(1, 1) is False\n"
    )
    return repo_root, [str(test_file.resolve())]


def _score(repo_root, tests):
    run_environment = _load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


def _describe(result):
    names = [
        "mutation_score",
        "mutation_error",
        "faulty_tests",
        "mutants",
        "killed",
        "survivors",
        "shared_sites_skipped",
    ]
    return {name: field(result, name) for name in names}


def test_matching_copy_not_owned_is_skipped(tmp_path):
    repo_root, tests = _build_fixture(
        tmp_path, "comp-owner", "    return name == 'gen'"
    )
    result = _score(repo_root, tests)
    info = _describe(result)
    assert field(result, "mutants") == 1, info
    assert field(result, "killed") == 1, info
    assert field(result, "mutation_score") == pytest.approx(1.0), info
    assert field(result, "shared_sites_skipped") == 1, info


def test_non_matching_copy_is_mutated(tmp_path):
    repo_root, tests = _build_fixture(
        tmp_path, "comp-owner", "    return name != 'gen'"
    )
    result = _score(repo_root, tests)
    info = _describe(result)
    assert field(result, "mutants") == 2, info
    assert field(result, "shared_sites_skipped") == 0, info
    assert field(result, "mutation_score") == pytest.approx(0.5), info


def test_owner_copy_is_mutated(tmp_path):
    repo_root, tests = _build_fixture(
        tmp_path, "comp-qux", "    return name == 'gen'"
    )
    result = _score(repo_root, tests)
    info = _describe(result)
    assert field(result, "mutants") == 2, info
    assert field(result, "shared_sites_skipped") == 0, info