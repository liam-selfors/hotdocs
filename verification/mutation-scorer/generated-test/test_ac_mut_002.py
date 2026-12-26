# hotdocs-criterion: sha256:8b726da65809054983f0274180fe7c76c90137081cea12940387b3b7a217b3c8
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def write_component(repo_root, assets_line=None):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
    )
    if assets_line is not None:
        text = text + assets_line + "\n"
    text = text + "---\n\n# Qux\n"
    (comp_dir / "component.md").write_text(text)


def write_code(repo_root, source):
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True, exist_ok=True)
    (code_dir / "qux.py").write_text(source)


def write_test(directory, name, source):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(source)
    return str(path.resolve())


FAKE_ADAPTER = '''from pathlib import Path

KIND = "fake"


class AssetError(Exception):
    pass


def layout_errors(asset_file):
    return []


def surface(asset_file):
    return {"names": []}


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None, "interpreter": None}


def guidance():
    return {"generator": "fake generator guidance", "test_author": "fake test author guidance"}


def asset_runner(asset_file):
    path = Path(asset_file)

    def run(entry, args):
        for line in path.read_text().splitlines():
            if line.startswith(entry + "="):
                return int(line[len(entry) + 1:])
        raise AssetError("no entry " + entry)

    return run


def strength_sites(asset_file):
    return [{"description": "1: a"}, {"description": "2: b"}]


def apply_site(asset_file, site):
    path = Path(asset_file)
    lines = path.read_text().splitlines()
    index = int(site["description"].split(":")[0]) - 1
    key, value = lines[index].split("=", 1)
    lines[index] = key + "=" + str(int(value) + 1)
    path.write_text("\\n".join(lines) + "\\n")
'''


def write_fake_kind(repo_root):
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake asset kind\n\nA fake kind for tests.\n")
    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_fake.py").write_text(FAKE_ADAPTER)
    data_dir = repo_root / "gen" / "qux" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def test_one_kill_of_three_mutants_with_survivors_in_site_order(tmp_path):
    repo_root = tmp_path / "repo"
    write_component(repo_root)
    write_code(
        repo_root,
        "def g(a, b):\n"
        + "    return a < b\n"
        + "\n"
        + "\n"
        + "def h(a, b):\n"
        + "    return a // b\n"
        + "\n"
        + "\n"
        + "def m(k, d):\n"
        + "    return k in d\n"
        + "\n"
        + "\n"
        + "def do_the_thing(x):\n"
        + "    return x\n",
    )
    test_path = write_test(
        tmp_path / "tests",
        "test_qux_g.py",
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_g():\n"
        + "    assert qux.g(1, 2) is True\n",
    )

    result = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 3
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1 / 3
    survivors = field(result, "survivors")
    assert len(survivors) == 2
    assert survivors[0].startswith("qux.py:")
    assert "a // b -> a % b" in survivors[0]


def test_two_fully_testing_tests_score_one(tmp_path):
    repo_root = tmp_path / "repo"
    write_component(repo_root)
    write_code(
        repo_root,
        "def f1(a, b):\n"
        + "    return a == b\n"
        + "\n"
        + "\n"
        + "def f2(a, b):\n"
        + "    return a > b\n",
    )
    tests_dir = tmp_path / "tests"
    test_f1 = write_test(
        tests_dir,
        "test_qux_f1.py",
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_f1():\n"
        + "    assert qux.f1(1, 1) is True\n"
        + "    assert qux.f1(1, 2) is False\n",
    )
    test_f2 = write_test(
        tests_dir,
        "test_qux_f2.py",
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_f2():\n"
        + "    assert qux.f2(2, 1) is True\n"
        + "    assert qux.f2(1, 1) is False\n",
    )

    result = run_score(repo_root, [test_f1, test_f2])

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_asset_sites_count_in_the_score(tmp_path):
    code = "def qux():\n    return None\n"

    # Only line "a" is tested: the "b" mutant survives.
    repo_one = tmp_path / "repo_one"
    write_component(repo_one, "assets: [fake:data/table.txt]")
    write_code(repo_one, code)
    write_fake_kind(repo_one)
    test_one = write_test(
        tmp_path / "tests_one",
        "test_qux_asset_a.py",
        "def test_a(asset_runner):\n"
        + "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("a") + ", []) == 1\n",
    )

    result_one = run_score(repo_one, [test_one])

    assert field(result_one, "mutation_error") is None
    assert field(result_one, "mutation_score") == 0.5

    # Both lines tested: both mutants are killed.
    repo_two = tmp_path / "repo_two"
    write_component(repo_two, "assets: [fake:data/table.txt]")
    write_code(repo_two, code)
    write_fake_kind(repo_two)
    test_two = write_test(
        tmp_path / "tests_two",
        "test_qux_asset_ab.py",
        "def test_ab(asset_runner):\n"
        + "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("a") + ", []) == 1\n"
        + "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("b") + ", []) == 2\n",
    )

    result_two = run_score(repo_two, [test_two])

    assert field(result_two, "mutation_error") is None
    assert field(result_two, "mutation_score") == 1.0