# hotdocs-criterion: sha256:9084c684f54f7212324e15278ea19258ed01458fb1769fc67aaef6047550c7d6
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


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_path():
    return Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"


def plant_fake_driver(repo_root):
    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True, exist_ok=True)
    closed_log = repo_root / "closed.log"
    source = (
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
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "}, "
        + repr("lockfile_sha256") + ": None}\n"
        "\n"
        "\n"
        "class _Session:\n"
        "    def __init__(self, repo_root):\n"
        "        self.value = " + repr("open") + "\n"
        "        self._repo_root = Path(repo_root)\n"
        "\n"
        "    def close(self):\n"
        "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as fh:\n"
        "            fh.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return _Session(repo_root)\n"
    )
    path = driver_dir / "driver_fake.py"
    path.write_text(source)
    return path


def write_product(repo_root, name, product_id, drivers_line):
    product_dir = repo_root / "specs" / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: " + product_id + "\n"
        "title: Product " + product_id + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        + (drivers_line + "\n" if drivers_line else "")
        + "---\n"
        "\n"
        "# Product " + product_id + "\n"
    )
    (product_dir / name).write_text(text)


def expected_python_entry(repo_root):
    adapter = python_adapter_path()
    kind_python = load_module(adapter, "kind_python")
    provisioned = kind_python.provision(repo_root)
    return adapter, provisioned


def test_capability_declaring_fake_driver(tmp_path):
    repo_root = tmp_path
    driver_path = plant_fake_driver(repo_root)
    write_product(repo_root, "x.md", "P-X", "drivers: [fake]")

    env = run_environment.prepare_capability("P-X", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")

        assets = list(field(env, "assets"))
        assert len(assets) == 1
        entry = assets[0]
        adapter, provisioned = expected_python_entry(repo_root)
        assert field(entry, "kind") == "python"
        assert field(entry, "path") == "."
        assert field(entry, "versions") == provisioned["versions"]
        assert field(entry, "lockfile_sha256") == provisioned["lockfile_sha256"]
        assert field(entry, "adapter_sha256") == sha256_of(adapter)

        drivers = list(field(env, "drivers"))
        assert len(drivers) == 1
        drv = drivers[0]
        assert field(drv, "name") == "fake"
        assert field(drv, "versions") == {"fakedrv": "2.0"}
        assert field(drv, "adapter_sha256") == sha256_of(driver_path)
        assert field(drv, "definition_sha256") is None
    finally:
        env.close()


def test_capability_without_product_file_has_no_drivers(tmp_path):
    repo_root = tmp_path
    plant_fake_driver(repo_root)
    write_product(repo_root, "x.md", "P-X", "drivers: [fake]")

    env = run_environment.prepare_capability("P-Y", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert list(field(env, "drivers")) == []
    finally:
        env.close()