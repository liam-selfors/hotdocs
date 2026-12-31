# hotdocs-criterion: sha256:37b7c3b1fcb5f171426d2c12cbee87edc64507a773e796a6bd1d951dc9da6231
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


def describe(result):
    try:
        return repr(result.to_dict())
    except Exception:
        return repr(result)


def write_component(repo_root, assets_line=None):
    text = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qa]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
    )
    if assets_line is not None:
        text += assets_line + "\n"
    text += "---\n\n# Qux\n"
    path = repo_root / "specs" / "components" / "qux" / "component.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_code(repo_root, source):
    path = repo_root / "gen" / "qux" / "qux.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)


def write_tests(tests_dir, files):
    tests_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, source in files:
        path = tests_dir / name
        path.write_text(source)
        paths.append(str(path.resolve()))
    return paths


FAKE_KIND_SOURCE = (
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
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    path = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in path.read_text().splitlines():\n"
    "            key, _, value = line.partition('=')\n"
    "            if key.strip() == entry:\n"
    "                return int(value.strip())\n"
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
    "    path = Path(asset_file)\n"
    "    number = int(site['description'].split(':', 1)[0])\n"
    "    lines = path.read_text().splitlines()\n"
    "    key, _, value = lines[number - 1].partition('=')\n"
    "    lines[number - 1] = key + '=' + str(int(value.strip()) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


def write_fake_kind(repo_root):
    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_text("# Asset kind: fake\n\nA fake kind for tests.\n")
    adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(FAKE_KIND_SOURCE)
    table = repo_root / "gen" / "qux" / "data" / "table.txt"
    table.parent.mkdir(parents=True, exist_ok=True)
    table.write_text("a=1\nb=2\n")


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, repr(
            field(environment, "failure_message")
        )
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


QUX_THREE = (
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


def test_three_mutants_one_killed_survivors_in_site_order(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    write_code(repo_root, QUX_THREE)
    tests = write_tests(
        tmp_path / "tests",
        [
            (
                "test_kills_g.py",
                "import qux\n"
                "\n"
                "\n"
                "def test_g():\n"
                "    assert qux.g(1, 2) is True\n",
            )
        ],
    )

    result = run_score(repo_root, tests)
    info = describe(result)

    assert field(result, "mutants") == 3, info
    assert field(result, "killed") == 1, info
    assert field(result, "mutation_score") == 1 / 3, info
    survivors = field(result, "survivors")
    assert len(survivors) == 2, info
    assert survivors[0].startswith("qux.py:"), info
    assert "a // b -> a % b" in survivors[0], info


QUX_TWO = (
    "def f1(a, b):\n"
    "    return a < b\n"
    "\n"
    "\n"
    "def f2(a, b):\n"
    "    return a > b\n"
)


def test_two_functions_each_fully_tested_score_one(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    write_code(repo_root, QUX_TWO)
    tests = write_tests(
        tmp_path / "tests",
        [
            (
                "test_f1.py",
                "import qux\n"
                "\n"
                "\n"
                "def test_f1():\n"
                "    assert qux.f1(1, 2) is True\n"
                "    assert qux.f1(2, 1) is False\n"
                "    assert qux.f1(1, 1) is False\n",
            ),
            (
                "test_f2.py",
                "import qux\n"
                "\n"
                "\n"
                "def test_f2():\n"
                "    assert qux.f2(2, 1) is True\n"
                "    assert qux.f2(1, 2) is False\n"
                "    assert qux.f2(1, 1) is False\n",
            ),
        ],
    )

    result = run_score(repo_root, tests)

    assert field(result, "mutation_score") == 1.0, describe(result)


QUX_NONE = "def qux():\n    return None\n"


def asset_setup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    write_code(repo_root, QUX_NONE)
    write_fake_kind(repo_root)
    return repo_root


def test_asset_sites_weak_suite_scores_half(tmp_path):
    repo_root = asset_setup(tmp_path)
    tests = write_tests(
        tmp_path / "tests",
        [
            (
                "test_table_a.py",
                "import qux\n"
                "\n"
                "\n"
                "def test_a(asset_runner):\n"
                "    assert qux.qux() is None\n"
                "    assert asset_runner('data/table.txt')('a', []) == 1\n",
            )
        ],
    )

    result = run_score(repo_root, tests)

    assert field(result, "mutation_score") == 0.5, describe(result)


def test_asset_sites_full_suite_scores_one(tmp_path):
    repo_root = asset_setup(tmp_path)
    tests = write_tests(
        tmp_path / "tests",
        [
            (
                "test_table_ab.py",
                "import qux\n"
                "\n"
                "\n"
                "def test_ab(asset_runner):\n"
                "    assert qux.qux() is None\n"
                "    assert asset_runner('data/table.txt')('a', []) == 1\n"
                "    assert asset_runner('data/table.txt')('b', []) == 2\n",
            )
        ],
    )

    result = run_score(repo_root, tests)

    assert field(result, "mutation_score") == 1.0, describe(result)