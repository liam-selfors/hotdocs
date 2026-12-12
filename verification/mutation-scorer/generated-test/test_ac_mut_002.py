# hotdocs-criterion: sha256:71ef30306739a6c59c8f054dbe5c7cc647a22eed0d42ba8b919e4183b889026c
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
    "    return dict(names=[])\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return dict(ok=True, reason='', versions=dict(fake='1.0'),\n"
    "                lockfile_sha256=None, interpreter=None)\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return dict(generator='fake generator', test_author='fake test author')\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    asset_file = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in asset_file.read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise AssetError('no entry ' + repr(entry))\n"
    "\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [dict(description='1: a'), dict(description='2: b')]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    asset_file = Path(asset_file)\n"
    "    index = int(site['description'].split(':')[0]) - 1\n"
    "    lines = asset_file.read_text().splitlines()\n"
    "    key, value = lines[index].split('=', 1)\n"
    "    lines[index] = key + '=' + str(int(value) + 1)\n"
    "    asset_file.write_text('\\n'.join(lines) + '\\n')\n"
)


def make_repo(tmp_path, code, fake=False):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    lines = [
        "---",
        "id: comp-qux",
        "title: Qux",
        "status: draft",
        "owners: [qux-team]",
        "sealed: true",
        "source_path: legacy/qux/",
    ]
    if fake:
        lines.append("assets: [fake:data/table.txt]")
    lines += ["---", "", "# Qux", ""]
    (comp_dir / "component.md").write_text("\n".join(lines))
    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(code)
    if fake:
        arch = repo_root / "specs" / "architecture"
        arch.mkdir(parents=True)
        (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nAny text.\n")
        kind_dir = repo_root / "gen" / "kind-fake"
        kind_dir.mkdir(parents=True)
        (kind_dir / "kind_fake.py").write_text(FAKE_ADAPTER)
        (gen_dir / "data").mkdir()
        (gen_dir / "data" / "table.txt").write_text("a=1\nb=2\n")
    return repo_root


def write_tests(tmp_path, files):
    test_dir = tmp_path / "tests"
    test_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, content in files:
        p = test_dir / name
        p.write_text(content)
        paths.append(str(p.resolve()))
    return paths


def run_score(repo_root, tests):
    run_environment = _run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


QUX_ONE = (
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
    "    assert qux.g(2, 2) is False\n"
    "    assert qux.g(3, 2) is False\n"
)


def test_one_of_three_killed_with_survivors_in_site_order(tmp_path):
    repo_root = make_repo(tmp_path, QUX_ONE)
    tests = write_tests(tmp_path, [("test_qux_g.py", TEST_G_ONLY)])
    result = run_score(repo_root, tests)

    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 3
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1 / 3
    survivors = field(result, "survivors")
    assert len(survivors) == 2
    assert survivors[0].startswith("qux.py:")
    assert "a // b -> a % b" in survivors[0]


QUX_TWO = (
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
    "    assert qux.f1(2, 2) is False\n"
    "    assert qux.f1(3, 2) is False\n"
)

TEST_F2 = (
    "import qux\n"
    "\n"
    "\n"
    "def test_f2():\n"
    "    assert qux.f2(3, 2) is True\n"
    "    assert qux.f2(2, 2) is False\n"
    "    assert qux.f2(1, 2) is False\n"
)


def test_two_tests_together_kill_every_mutant(tmp_path):
    repo_root = make_repo(tmp_path, QUX_TWO)
    tests = write_tests(
        tmp_path, [("test_qux_f1.py", TEST_F1), ("test_qux_f2.py", TEST_F2)]
    )
    result = run_score(repo_root, tests)

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


QUX_NONE = (
    "def qux():\n"
    "    return None\n"
)

TEST_ASSET_A = (
    "def test_asset_a(asset_runner):\n"
    "    assert asset_runner('data/table.txt')('a', []) == 1\n"
)

TEST_ASSET_AB = (
    "def test_asset_ab(asset_runner):\n"
    "    assert asset_runner('data/table.txt')('a', []) == 1\n"
    "    assert asset_runner('data/table.txt')('b', []) == 2\n"
)


def test_asset_sites_score_half_then_full(tmp_path):
    repo_a = make_repo(tmp_path / "half", QUX_NONE, fake=True)
    tests_a = write_tests(tmp_path / "half", [("test_asset_a.py", TEST_ASSET_A)])
    result_a = run_score(repo_a, tests_a)

    assert field(result_a, "mutation_error") is None
    assert field(result_a, "mutation_score") == 0.5

    repo_b = make_repo(tmp_path / "full", QUX_NONE, fake=True)
    tests_b = write_tests(tmp_path / "full", [("test_asset_ab.py", TEST_ASSET_AB)])
    result_b = run_score(repo_b, tests_b)

    assert field(result_b, "mutation_error") is None
    assert field(result_b, "mutation_score") == 1.0