# hotdocs-criterion: sha256:e5f931bebff05b60242e752fadd56a501efb606cf59b374ec2a1bf7b00316ede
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


def _run_environment_module():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


BLOCK_LINE_1 = "def _is_gen(name):"
BLOCK_LINE_2 = "    return name == 'gen'"


def _build(base, copy_line_2, tested_by):
    repo_root = base / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    (comp_dir / "interface").mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    (comp_dir / "interface" / "library.md").write_text(
        "# Library\n"
        + "\n"
        + "Implements: `specs/architecture/loader.md`\n"
    )

    arch_dir = repo_root / "specs" / "architecture"
    arch_dir.mkdir(parents=True)
    (arch_dir / "loader.md").write_text(
        "# Loader\n"
        + "\n"
        + "An implementing component copies the block verbatim between the markers.\n"
        + "\n"
        + "```python shared=finder\n"
        + BLOCK_LINE_1
        + "\n"
        + BLOCK_LINE_2
        + "\n"
        + "```\n"
        + "Tested by: "
        + tested_by
        + "\n"
    )

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(
        "# hotdocs-shared begin finder\n"
        + BLOCK_LINE_1
        + "\n"
        + copy_line_2
        + "\n"
        + "# hotdocs-shared end finder\n"
        + "\n"
        + "\n"
        + "def g(a, b):\n"
        + "    return a < b\n"
    )

    tests_dir = base / "tests"
    tests_dir.mkdir(parents=True)
    test_file = tests_dir / "test_qux_g.py"
    test_file.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_g():\n"
        + "    assert qux.g(1, 2) is True\n"
        + "    assert qux.g(2, 1) is False\n"
    )
    return repo_root, test_file


def _score(base, copy_line_2, tested_by):
    repo_root, test_file = _build(base, copy_line_2, tested_by)
    run_environment = _run_environment_module()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()


def test_matching_copy_not_owned_is_skipped(tmp_path):
    result = _score(tmp_path, BLOCK_LINE_2, "comp-owner")
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1.0
    assert field(result, "shared_sites_skipped") == 1


def test_non_matching_copy_is_mutated(tmp_path):
    result = _score(tmp_path, "    return name != 'gen'", "comp-owner")
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 2
    assert field(result, "shared_sites_skipped") == 0
    assert field(result, "mutation_score") == 0.5


def test_owner_mutates_its_copy(tmp_path):
    result = _score(tmp_path, BLOCK_LINE_2, "comp-qux")
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 2
    assert field(result, "shared_sites_skipped") == 0