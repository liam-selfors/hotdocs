# hotdocs-criterion: sha256:46d2d1c7b52291a4678175ef6bb2fa39a9400f4d9b4bb3fb3bcaa5900e2b677a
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
    "    return {'generator': 'fake generator guidance',\n"
    "            'test_author': 'fake test author guidance'}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    raise ValueError('bad site')\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    number = int(site['description'].split(':', 1)[0])\n"
    "    path = Path(asset_file)\n"
    "    lines = path.read_text().splitlines()\n"
    "    key, value = lines[number - 1].split('=', 1)\n"
    "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


def build_fixture(tmp_path):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n"
    )

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nA fake kind for tests.\n")

    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_fake.py").write_text(FAKE_ADAPTER)

    code_dir = repo_root / "gen" / "qux"
    (code_dir / "data").mkdir(parents=True)
    (code_dir / "qux.py").write_text("def a(x):\n    return x\n")
    (code_dir / "data" / "table.txt").write_text("a=1\nb=2\n")

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_passing.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_a_returns_its_argument():\n"
        "    assert qux.a(3) == 3\n"
    )
    return repo_root, test_file


def test_ac_mut_005_adapter_strength_sites_failure(tmp_path):
    repo_root, test_file = build_fixture(tmp_path)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )

        assert field(result, "mutation_score") is None
        assert (
            field(result, "mutation_error")
            == "fake adapter failed: ValueError: bad site"
        )
    finally:
        environment.close()