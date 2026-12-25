# hotdocs-criterion: sha256:d2df7d5cc98935951872aacf0d3c49ce8ddd9bb9ddbd4966a4e228e86bd36833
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


FAKE_ADAPTER = "\n".join(
    [
        "from pathlib import Path",
        "",
        "KIND = " + repr("fake"),
        "",
        "",
        "class AssetError(Exception):",
        "    pass",
        "",
        "",
        "def layout_errors(asset_file):",
        "    return []",
        "",
        "",
        "def surface(asset_file):",
        "    return " + repr({"names": []}),
        "",
        "",
        "def provision(repo_root):",
        "    return "
        + repr(
            {
                "ok": True,
                "reason": "",
                "versions": {"fake": "1.0"},
                "lockfile_sha256": None,
                "interpreter": None,
            }
        ),
        "",
        "",
        "def guidance():",
        "    return " + repr({"generator": "fake", "test_author": "fake"}),
        "",
        "",
        "def asset_runner(asset_file):",
        "    path = Path(asset_file)",
        "",
        "    def run(entry, args):",
        "        for line in path.read_text().splitlines():",
        "            if line.startswith(entry + " + repr("=") + "):",
        "                return int(line[len(entry) + 1:])",
        "        raise AssetError(" + repr("no such entry") + ")",
        "",
        "    return run",
        "",
        "",
        "def strength_sites(asset_file):",
        "    return " + repr([{"description": "1: a"}, {"description": "2: b"}]),
        "",
        "",
        "def apply_site(asset_file, site):",
        "    path = Path(asset_file)",
        "    number = int(site[" + repr("description") + "].split(" + repr(":") + ", 1)[0])",
        "    lines = path.read_text().splitlines()",
        "    key, value = lines[number - 1].split(" + repr("=") + ", 1)",
        "    lines[number - 1] = key + " + repr("=") + " + str(int(value) + 1)",
        "    path.write_text(" + repr("\n") + ".join(lines) + " + repr("\n") + ")",
        "",
    ]
)


def build_repo(root, code, assets_line=None):
    comp = root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    front = [
        "---",
        "id: comp-qux",
        "title: Qux",
        "status: draft",
        "owners: [qux-team]",
        "sealed: true",
        "source_path: legacy/qux/",
    ]
    if assets_line is not None:
        front.append(assets_line)
    front.append("---")
    (comp / "component.md").write_text("\n".join(front) + "\n\n# Qux\n")
    gen = root / "gen" / "qux"
    gen.mkdir(parents=True)
    (gen / "qux.py").write_text(code)
    return root


def add_fake_kind(root):
    arch = root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nA fake kind for tests.\n")
    kind_dir = root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_fake.py").write_text(FAKE_ADAPTER)
    data = root / "gen" / "qux" / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "table.txt").write_text("a=1\nb=2\n")


def write_test(directory, name, source):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(source)
    return str(path.resolve())


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


def test_three_mutants_one_killed(tmp_path):
    code = "\n".join(
        [
            "def g(a, b):",
            "    return a < b",
            "",
            "",
            "def h(a, b):",
            "    return a // b",
            "",
            "",
            "def m(k, d):",
            "    return k in d",
            "",
            "",
            "def do_the_thing(x):",
            "    return x",
            "",
        ]
    )
    repo_root = build_repo(tmp_path / "repo", code)
    test_source = "\n".join(
        [
            "import qux",
            "",
            "",
            "def test_g():",
            "    assert qux.g(1, 2) is True",
            "    assert qux.g(2, 1) is False",
            "",
        ]
    )
    test_file = write_test(tmp_path / "tests", "test_qux_g_only.py", test_source)

    result = run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutants") == 3
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1 / 3
    survivors = field(result, "survivors")
    assert len(survivors) == 2
    assert survivors[0].startswith("qux.py:")
    assert "a // b -> a % b" in survivors[0]


def test_two_functions_fully_tested_score_one(tmp_path):
    code = "\n".join(
        [
            "def f1(a, b):",
            "    return a == b",
            "",
            "",
            "def f2(a, b):",
            "    return a > b",
            "",
        ]
    )
    repo_root = build_repo(tmp_path / "repo", code)
    test_one = "\n".join(
        [
            "import qux",
            "",
            "",
            "def test_f1():",
            "    assert qux.f1(1, 1) is True",
            "    assert qux.f1(1, 2) is False",
            "",
        ]
    )
    test_two = "\n".join(
        [
            "import qux",
            "",
            "",
            "def test_f2():",
            "    assert qux.f2(2, 1) is True",
            "    assert qux.f2(1, 1) is False",
            "",
        ]
    )
    tests_dir = tmp_path / "tests"
    first = write_test(tests_dir, "test_qux_f1_full.py", test_one)
    second = write_test(tests_dir, "test_qux_f2_full.py", test_two)

    result = run_score(repo_root, [first, second])

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutation_score") == 1.0


QUX_NONE = "\n".join(["def qux():", "    return None", ""])


def test_asset_sites_half_killed(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo", QUX_NONE, assets_line="assets: [fake:data/table.txt]"
    )
    add_fake_kind(repo_root)
    test_source = "\n".join(
        [
            "def test_table_a(asset_runner):",
            "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("a") + ", []) == 1",
            "",
        ]
    )
    test_file = write_test(tmp_path / "tests", "test_qux_table_a.py", test_source)

    result = run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutation_score") == 0.5


def test_asset_sites_all_killed(tmp_path):
    repo_root = build_repo(
        tmp_path / "repo", QUX_NONE, assets_line="assets: [fake:data/table.txt]"
    )
    add_fake_kind(repo_root)
    test_source = "\n".join(
        [
            "def test_table_a_and_b(asset_runner):",
            "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("a") + ", []) == 1",
            "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("b") + ", []) == 2",
            "",
        ]
    )
    test_file = write_test(tmp_path / "tests", "test_qux_table_ab.py", test_source)

    result = run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutation_score") == 1.0