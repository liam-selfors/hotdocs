# hotdocs-criterion: sha256:bf902ac9fe71524c28e944f8c3fb3a0c979de0ffa7317ebc9f91a9159459fff0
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


def _run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _build(tmp_path, copy_line, owner):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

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
    iface = comp_dir / "interface"
    iface.mkdir()
    (iface / "library.md").write_text(
        "# Library\n"
        + "\n"
        + "Implements: `specs/architecture/loader.md`\n"
    )

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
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
        + "An implementing component copies the block verbatim between the markers.\n"
        + "\n"
        + "```python shared=finder\n"
        + "def _is_gen(name):\n"
        + "    return name == 'gen'\n"
        + "```\n"
        + "Tested by: " + owner + "\n"
    )

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(
        "# hotdocs-shared begin finder\n"
        + "def _is_gen(name):\n"
        + copy_line + "\n"
        + "# hotdocs-shared end finder\n"
        + "\n"
        + "\n"
        + "def g(a, b):\n"
        + "    return a < b\n"
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_g.py"
    test_file.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_g():\n"
        + "    assert qux.g(1, 2) is True\n"
        + "    assert qux.g(2, 1) is False\n"
    )
    return repo_root, [str(test_file.resolve())]


def _score(tmp_path, copy_line, owner):
    repo_root, tests = _build(tmp_path, copy_line, owner)
    run_environment = _run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


def _describe(result):
    return (
        "mutation_error="
        + repr(field(result, "mutation_error"))
        + " survivors="
        + repr(field(result, "survivors"))
    )


def test_matching_copy_not_owned_is_skipped(tmp_path):
    result = _score(tmp_path, "    return name == 'gen'", "comp-owner")
    assert field(result, "mutants") == 1, _describe(result)
    assert field(result, "killed") == 1, _describe(result)
    assert field(result, "mutation_score") == 1.0, _describe(result)
    assert field(result, "shared_sites_skipped") == 1, _describe(result)


def test_non_matching_copy_is_mutated(tmp_path):
    result = _score(tmp_path, "    return name != 'gen'", "comp-owner")
    assert field(result, "mutants") == 2, _describe(result)
    assert field(result, "shared_sites_skipped") == 0, _describe(result)
    assert field(result, "mutation_score") == 0.5, _describe(result)


def test_owner_copy_is_mutated(tmp_path):
    result = _score(tmp_path, "    return name == 'gen'", "comp-qux")
    assert field(result, "mutants") == 2, _describe(result)
    assert field(result, "shared_sites_skipped") == 0, _describe(result)