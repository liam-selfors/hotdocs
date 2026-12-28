# hotdocs-criterion: sha256:7d5e9355467310823321a9d3bff82d0a412b1061e1e872f1ee6712689fa3f37e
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_fixture(root, comparison, tested_by):
    repo_root = root / "repo"
    repo_root.mkdir(parents=True)

    component_md = "\n".join([
        "---",
        "id: comp-qux",
        "title: Qux",
        "status: draft",
        "owners: [pipeline-team]",
        "sealed: true",
        "source_path: legacy/qux/",
        "---",
        "",
        "# Qux",
        "",
    ])
    write(repo_root / "specs" / "components" / "qux" / "component.md", component_md)

    library_md = "\n".join([
        "# Library",
        "",
        "The importable module is `qux` (`gen/qux/qux.py`).",
        "",
        "Implements: `specs/architecture/loader.md`",
        "",
    ])
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        library_md,
    )

    fence = "`" * 3
    loader_md = "\n".join([
        "---",
        "id: arch-loader",
        "title: Loader",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "---",
        "",
        "# Loader",
        "",
        "An implementing component copies the block below verbatim between",
        "the hotdocs-shared markers.",
        "",
        fence + "python shared=finder",
        "def _is_gen(name):",
        "    return name == 'gen'",
        fence,
        "Tested by: " + tested_by,
        "",
    ])
    write(repo_root / "specs" / "architecture" / "loader.md", loader_md)

    qux_py = "\n".join([
        "# hotdocs-shared begin finder",
        "def _is_gen(name):",
        "    return name " + comparison + " 'gen'",
        "# hotdocs-shared end finder",
        "",
        "",
        "def g(a, b):",
        "    return a < b",
        "",
    ])
    write(repo_root / "gen" / "qux" / "qux.py", qux_py)

    tests_dir = root / "tests"
    tests_dir.mkdir(parents=True)
    test_file = tests_dir / "test_qux_g.py"
    test_src = "\n".join([
        "import qux",
        "",
        "",
        "def test_g_orders():",
        "    assert qux.g(1, 2) is True",
        "    assert qux.g(2, 2) is False",
        "",
    ])
    test_file.write_text(test_src)

    return repo_root, test_file


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()


def test_matching_copy_not_owned_is_skipped(tmp_path):
    repo_root, test_file = build_fixture(tmp_path, "==", "comp-owner")
    result = run_score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 1
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1.0
    assert field(result, "shared_sites_skipped") == 1


def test_non_matching_copy_is_mutated(tmp_path):
    repo_root, test_file = build_fixture(tmp_path, "!=", "comp-owner")
    result = run_score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 2
    assert field(result, "shared_sites_skipped") == 0
    assert field(result, "mutation_score") == 0.5


def test_owner_mutates_every_site(tmp_path):
    repo_root, test_file = build_fixture(tmp_path, "==", "comp-qux")
    result = run_score(repo_root, test_file)
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 2
    assert field(result, "shared_sites_skipped") == 0