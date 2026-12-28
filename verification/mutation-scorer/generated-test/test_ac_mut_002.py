# hotdocs-criterion: sha256:734bd3714b4e70a491492ff83b40b34a289fd946376cea085ed90cadcaa10a7d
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


def _component_md(assets_line):
    text = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
    )
    if assets_line:
        text = text + assets_line + "\n"
    text = text + "---\n\n# Qux\n"
    return text


def _make_repo(root, code, assets_line=None):
    comp = root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(_component_md(assets_line))
    gen = root / "gen" / "qux"
    gen.mkdir(parents=True)
    (gen / "qux.py").write_text(code)
    return root


def _write_tests(directory, files):
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, body in files:
        p = directory / name
        p.write_text(body)
        paths.append(str(p.resolve()))
    return paths


def _score(repo_root, tests):
    run_environment = _run_environment()
    env = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(env, "ok"), field(env, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, env)
    finally:
        env.close()


FAKE_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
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
    "    return {'generator': 'fake', 'test_author': 'fake'}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    asset_file = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in asset_file.read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise KeyError(entry)\n"
    "\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    asset_file = Path(asset_file)\n"
    "    number = int(site['description'].split(':')[0])\n"
    "    lines = asset_file.read_text().splitlines()\n"
    "    key, value = lines[number - 1].split('=', 1)\n"
    "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
    "    asset_file.write_text('\\n'.join(lines) + '\\n')\n"
)


def _make_fake_repo(root):
    _make_repo(root, "def qux():\n    return None\n",
               "assets: [fake:data/table.txt]")
    arch = root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nA fake kind for tests.\n")
    kind_dir = root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_fake.py").write_text(FAKE_ADAPTER)
    data = root / "gen" / "qux" / "data"
    data.mkdir(parents=True)
    (data / "table.txt").write_text("a=1\nb=2\n")
    return root


def test_three_mutants_one_killed_survivors_in_site_order(tmp_path):
    code = (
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
    repo_root = _make_repo(tmp_path / "repo", code)
    tests = _write_tests(tmp_path / "tests", [
        ("test_qux_g.py",
         "import qux\n"
         "\n"
         "\n"
         "def test_g():\n"
         "    assert qux.g(1, 2) is True\n"
         "    assert qux.g(2, 1) is False\n"),
    ])
    result = _score(repo_root, tests)
    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutants") == 3
    assert field(result, "killed") == 1
    assert field(result, "mutation_score") == 1 / 3
    survivors = field(result, "survivors")
    assert len(survivors) == 2, survivors
    assert survivors[0].startswith("qux.py:"), survivors
    assert "a // b -> a % b" in survivors[0], survivors


def test_two_functions_fully_tested_score_one(tmp_path):
    code = (
        "def f1(a, b):\n"
        "    return a < b\n"
        "\n"
        "\n"
        "def f2(a, b):\n"
        "    return a > b\n"
    )
    repo_root = _make_repo(tmp_path / "repo", code)
    tests = _write_tests(tmp_path / "tests", [
        ("test_qux_f1.py",
         "import qux\n"
         "\n"
         "\n"
         "def test_f1():\n"
         "    assert qux.f1(1, 2) is True\n"
         "    assert qux.f1(1, 1) is False\n"
         "    assert qux.f1(2, 1) is False\n"),
        ("test_qux_f2.py",
         "import qux\n"
         "\n"
         "\n"
         "def test_f2():\n"
         "    assert qux.f2(2, 1) is True\n"
         "    assert qux.f2(1, 1) is False\n"
         "    assert qux.f2(1, 2) is False\n"),
    ])
    result = _score(repo_root, tests)
    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutation_score") == 1.0


def test_asset_sites_count_in_the_score(tmp_path):
    repo_root = _make_fake_repo(tmp_path / "repo_a")
    tests = _write_tests(tmp_path / "tests_a", [
        ("test_qux_asset_a.py",
         "def test_a(asset_runner):\n"
         "    assert asset_runner('data/table.txt')('a', []) == 1\n"),
    ])
    result = _score(repo_root, tests)
    assert field(result, "mutation_error") is None, field(result, "mutation_error")
    assert field(result, "mutation_score") == 0.5

    repo_root_b = _make_fake_repo(tmp_path / "repo_b")
    tests_b = _write_tests(tmp_path / "tests_b", [
        ("test_qux_asset_ab.py",
         "def test_ab(asset_runner):\n"
         "    assert asset_runner('data/table.txt')('a', []) == 1\n"
         "    assert asset_runner('data/table.txt')('b', []) == 2\n"),
    ])
    result_b = _score(repo_root_b, tests_b)
    assert field(result_b, "mutation_error") is None, field(result_b, "mutation_error")
    assert field(result_b, "mutation_score") == 1.0