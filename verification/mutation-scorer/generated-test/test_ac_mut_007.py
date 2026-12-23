# hotdocs-criterion: sha256:c770d461d849998968c51faf0fd4d1aa1c4beba780baa545b931f33e85a8d04d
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


MATCHING_RETURN = "    return name == 'gen'"
DIFFERING_RETURN = "    return name != 'gen'"


def _build_fixture(base, copy_return_line, tested_by):
    repo_root = base / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    iface = comp_dir / "interface"
    iface.mkdir()
    (iface / "library.md").write_text(
        "# Library\n"
        + "\n"
        + "Implements: `specs/architecture/loader.md`\n"
    )

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    fence = "`" * 3
    (arch / "loader.md").write_text(
        "---\n"
        + "id: arch-loader\n"
        + "title: Loader\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "---\n"
        + "\n"
        + "# Loader\n"
        + "\n"
        + "An implementing component copies the block below verbatim between\n"
        + "the hotdocs-shared markers.\n"
        + "\n"
        + fence + "python shared=finder\n"
        + "def _is_gen(name):\n"
        + "    return name == 'gen'\n"
        + fence + "\n"
        + "Tested by: " + tested_by + "\n"
    )

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    qux_lines = [
        "# hotdocs-shared begin finder",
        "def _is_gen(name):",
        copy_return_line,
        "# hotdocs-shared end finder",
        "",
        "",
        "def g(a, b):",
        "    return a < b",
    ]
    (code_dir / "qux.py").write_text("\n".join(qux_lines) + "\n")

    tests_dir = base / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_g.py"
    test_file.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_g():\n"
        + "    assert qux.g(1, 2) is True\n"
        + "    assert qux.g(2, 1) is False\n"
        + "    assert qux.g(1, 1) is False\n"
    )
    return repo_root, test_file


def _score(repo_root, test_file):
    run_environment = _load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], env
        )
    finally:
        env.close()


def test_matching_copy_not_owned_is_skipped(tmp_path):
    repo_root, test_file = _build_fixture(tmp_path, MATCHING_RETURN, "comp-owner")
    result = _score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1.0
    assert field(result, "shared_sites_skipped") == 1


def test_non_matching_copy_is_mutated(tmp_path):
    repo_root, test_file = _build_fixture(tmp_path, DIFFERING_RETURN, "comp-owner")
    result = _score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 2
    assert field(result, "shared_sites_skipped") == 0
    assert field(result, "mutation_score") == pytest.approx(0.5)


def test_owner_copy_is_mutated(tmp_path):
    repo_root, test_file = _build_fixture(tmp_path, MATCHING_RETURN, "comp-qux")
    result = _score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 2
    assert field(result, "shared_sites_skipped") == 0