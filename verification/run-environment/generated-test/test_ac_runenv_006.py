# hotdocs-criterion: sha256:9c59d5d35b5b304b9d5aedbf4fe3074e520d14f56cd6b1afc2db8ee50e2444b1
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
        "        self._root = Path(repo_root)\n"
        "\n"
        "    def close(self):\n"
        "        with open(self._root / " + repr("closed.log") + ", " + repr("a") + ") as f:\n"
        "            f.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return _Session(repo_root)\n"
    )
    path = d / "driver_fake.py"
    path.write_text(src)
    return path


def write_product(repo_root, name, text):
    p = repo_root / "specs" / "product" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def check_python_entry(env, repo_root):
    assets = list(field(env, "assets"))
    assert len(assets) == 1
    entry = assets[0]
    assert field(entry, "kind") == "python"
    assert field(entry, "path") == "."
    adapter = python_adapter_path()
    kp = load_module(adapter, "kind_python")
    expected = kp.provision(repo_root)
    assert field(entry, "versions") == expected["versions"]
    assert field(entry, "lockfile_sha256") == expected["lockfile_sha256"]
    assert field(entry, "adapter_sha256") == sha(adapter)
    assert field(entry, "definition_sha256") is None


def test_capability_with_fake_driver(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    driver_path = plant_fake_driver(repo_root)
    write_product(
        repo_root,
        "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# X\n",
    )
    env = run_environment.prepare_capability("P-X", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        check_python_entry(env, repo_root)
        drivers = list(field(env, "drivers"))
        assert len(drivers) == 1
        d = drivers[0]
        assert field(d, "name") == "fake"
        assert field(d, "versions") == {"fakedrv": "2.0"}
        assert field(d, "lockfile_sha256") is None
        assert field(d, "definition_sha256") is None
        assert field(d, "adapter_sha256") == sha(driver_path)
    finally:
        env.close()


def test_capability_without_product_file(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_driver(repo_root)
    write_product(
        repo_root,
        "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# X\n",
    )
    env = run_environment.prepare_capability("P-Y", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert list(field(env, "drivers")) == []
    finally:
        env.close()