# hotdocs-criterion: sha256:46fc615bd8f8063b24e87d6f271acd9803e9974a2ab20bdc366c15eae216b2ab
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


def _write_component(repo_root, code, assets_line=None):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "---",
        "id: comp-qux",
        "title: Qux",
        "status: draft",
        "owners: [team]",
        "sealed: true",
        "source_path: legacy/qux/",
    ]
    if assets_line is not None:
        lines.append(assets_line)
    lines.append("---")
    lines.append("")
    lines.append("# Qux")
    lines.append("")
    (comp_dir / "component.md").write_text("\n".join(lines))
    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "qux.py").write_text(code)
    return gen_dir


def _write_test(tests_dir, name, source):
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text(source)
    return str(path.resolve())


def _score(repo_root, tests):
    run_environment = _run_environment_module()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


QUX_THREE_SITES = (
    "def g(a, b):\n"
    "    return a < b\n"
    "\n"
    "\n"
    "def h(a, b):\n"
    "    return a // b\n"
    "\n"
    "\n"
    "def m(k, d):\n"
    "    return k in d\n"
    "\n"
    "\n"
    "def do_the_thing(x):\n"
    "    return x\n"
)

TEST_G_ONLY = (
    "import qux\n"
    "\n"
    "\n"
    "def test_g():\n"
    "    assert qux.g(1, 2) is True\n"
    "    assert qux.g(2, 1) is False\n"
    "    assert qux.g(1, 1) is False\n"
)


def test_three_mutants_one_killed_survivors_in_site_order(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root, QUX_THREE_SITES)
    test_file = _write_test(tmp_path / "tests", "test_qux_g.py", TEST_G_ONLY)

    result = _score(repo_root, [test_file])

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 3
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1 / 3
    survivors = field(result, "survivors")
    assert len(survivors) == 2, survivors
    assert survivors[0].startswith("qux.py:"), survivors
    assert "a // b -> a % b" in survivors[0], survivors


QUX_TWO_FUNCS = (
    "def f1(a, b):\n"
    "    return a < b\n"
    "\n"
    "\n"
    "def f2(a, b):\n"
    "    return a > b\n"
)

TEST_F1 = (
    "import qux\n"
    "\n"
    "\n"
    "def test_f1():\n"
    "    assert qux.f1(1, 2) is True\n"
    "    assert qux.f1(2, 1) is False\n"
    "    assert qux.f1(1, 1) is False\n"
)

TEST_F2 = (
    "import qux\n"
    "\n"
    "\n"
    "def test_f2():\n"
    "    assert qux.f2(2, 1) is True\n"
    "    assert qux.f2(1, 2) is False\n"
    "    assert qux.f2(1, 1) is False\n"
)


def test_two_tests_together_kill_every_mutant(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root, QUX_TWO_FUNCS)
    tests_dir = tmp_path / "tests"
    t1 = _write_test(tests_dir, "test_qux_f1.py", TEST_F1)
    t2 = _write_test(tests_dir, "test_qux_f2.py", TEST_F2)

    result = _score(repo_root, [t1, t2])

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


FAKE_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "\n"
    "class AssetError(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def layout_errors(asset_file):\n"
    "    return []\n"
    "\n"
    "\n"
    "def surface(asset_file):\n"
    "    return {'names': []}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'},\n"
    "            'lockfile_sha256': None, 'interpreter': None}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    path = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in path.read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise AssetError('no entry ' + entry)\n"
    "\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    path = Path(asset_file)\n"
    "    n = int(site['description'].split(':')[0])\n"
    "    lines = path.read_text().splitlines()\n"
    "    key, value = lines[n - 1].split('=', 1)\n"
    "    lines[n - 1] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)

QUX_NONE = (
    "def qux():\n"
    "    return None\n"
)

TEST_ASSET_A = (
    "def test_asset_a(asset_runner):\n"
    "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("a") + ", []) == 1\n"
)

TEST_ASSET_A_AND_B = (
    "def test_asset_a_and_b(asset_runner):\n"
    "    run = asset_runner(" + repr("data/table.txt") + ")\n"
    "    assert run(" + repr("a") + ", []) == 1\n"
    "    assert run(" + repr("b") + ", []) == 2\n"
)


def test_asset_sites_count_in_the_one_score(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    gen_dir = _write_component(
        repo_root, QUX_NONE, assets_line="assets: [fake:data/table.txt]"
    )
    (gen_dir / "data").mkdir()
    (gen_dir / "data" / "table.txt").write_text("a=1\nb=2\n")
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake asset kind\n\nA fake kind for tests.\n")
    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_fake.py").write_text(FAKE_ADAPTER)

    t_a = _write_test(tmp_path / "tests_a", "test_qux_asset_a.py", TEST_ASSET_A)
    result_a = _score(repo_root, [t_a])
    assert field(result_a, "mutation_error") is None
    assert field(result_a, "mutation_score") == 0.5

    t_ab = _write_test(tmp_path / "tests_ab", "test_qux_asset_ab.py", TEST_ASSET_A_AND_B)
    result_ab = _score(repo_root, [t_ab])
    assert field(result_ab, "mutation_error") is None
    assert field(result_ab, "mutation_score") == 1.0