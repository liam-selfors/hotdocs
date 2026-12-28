# hotdocs-criterion: sha256:5ae3049d5c8b33e69f1e6ac8d8589e65e44a9c545cb4e43c5dfb70246311aa84
import hashlib
import importlib.util
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_path():
    return Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"


def plant_fake_driver(repo_root):
    d = repo_root / "gen" / "driver-fake"
    d.mkdir(parents=True, exist_ok=True)
    log_name = "closed.log"
    src = (
        "from pathlib import Path\n"
        "\n"
        "NAME = " + repr("fake") + "\n"
        "FIXTURE = " + repr("fake_session") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("")
        + ", " + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "}, "
        + repr("lockfile_sha256") + ": None}\n"
        "\n"
        "\n"
        "class _Session:\n"
        "    def __init__(self, repo_root):\n"
        "        self.value = " + repr("open") + "\n"
        "        self._repo_root = Path(repo_root)\n"
        "\n"
        "    def close(self):\n"
        "        with open(self._repo_root / " + repr(log_name) + ", " + repr("a") + ") as fh:\n"
        "            fh.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return _Session(repo_root)\n"
    )
    path = d / "driver_fake.py"
    path.write_text(src)
    return path


def plant_product(repo_root):
    d = repo_root / "specs" / "product"
    d.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# X\n"
    )
    (d / "x.md").write_text(text)


def assert_python_only(env, repo_root):
    assets = list(field(env, "assets"))
    assert len(assets) == 1, assets
    entry = assets[0]
    adapter = python_adapter_path()
    kind_python = load_module(adapter, "kind_python")
    expected = kind_python.provision(repo_root)
    assert field(entry, "kind") == "python"
    assert field(entry, "path") == "."
    assert field(entry, "definition_sha256") is None
    assert field(entry, "adapter_sha256") == sha(adapter)
    assert field(entry, "versions") == field(expected, "versions")
    assert field(entry, "lockfile_sha256") == field(expected, "lockfile_sha256")


def test_capability_with_fake_driver(tmp_path):
    repo_root = tmp_path
    plant_fake_driver(repo_root)
    plant_product(repo_root)

    env = run_environment.prepare_capability("P-X", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert_python_only(env, repo_root)
        drivers = list(field(env, "drivers"))
        assert len(drivers) == 1, drivers
        assert field(drivers[0], "name") == "fake"
        assert field(drivers[0], "versions") == {"fakedrv": "2.0"}
    finally:
        env.close()


def test_capability_without_product_file_has_no_drivers(tmp_path):
    repo_root = tmp_path
    env = run_environment.prepare_capability("P-Y", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert list(field(env, "drivers")) == []
    finally:
        env.close()


def test_capability_unmatched_id_ignores_other_product_files(tmp_path):
    repo_root = tmp_path
    plant_fake_driver(repo_root)
    plant_product(repo_root)

    env = run_environment.prepare_capability("P-Y", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert list(field(env, "drivers")) == []
    finally:
        env.close()