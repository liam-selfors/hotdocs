"""Run environment: provisions asset kinds and test drivers, writes the pytest plugin."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

_PLUGIN = '''"""hotdocs run plugin: asset_runner and test driver fixtures."""
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


def _load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def asset_runner():
    entries = json.loads(os.environ.get("HOTDOCS_ASSETS", "[]"))

    def run(path):
        for entry in entries:
            if entry["path"] == path:
                return _load(entry["adapter"]).asset_runner(Path(entry["file"]))
        declared = ", ".join(entry["path"] for entry in entries) or "none"
        raise KeyError(
            "asset_runner: %r is not a declared asset (declared: %s)" % (path, declared)
        )

    return run


def _copy_screenshots(request, tmp_path):
    target_root = os.environ.get("HOTDOCS_SCREENSHOTS")
    if not target_root:
        return
    try:
        target = Path(target_root) / Path(str(request.path)).stem
        if target.exists():
            shutil.rmtree(target)
    except Exception:
        return
    for png in sorted((tmp_path / "screenshots").glob("*.png")):
        try:
            target.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(png, target / png.name)
        except Exception:
            pass


def _driver_fixture(entry):
    def driver(request, tmp_path):
        module = _load(entry["adapter"])
        session = module.open_session(Path(entry["repo_root"]), tmp_path)
        try:
            yield session
        finally:
            session.close()
            _copy_screenshots(request, tmp_path)

    return pytest.fixture(name=entry["fixture"])(driver)


for _entry in json.loads(os.environ.get("HOTDOCS_DRIVERS", "[]")):
    globals()["_hotdocs_driver_" + _entry["name"].replace("-", "_")] = _driver_fixture(_entry)
'''

_MARKER = "HOTDOCS_FIXTURE_ERROR "

_IMPORT_SCRIPT = (
    "import importlib, json, sys\n"
    "for name in sys.argv[1:]:\n"
    "    try:\n"
    "        importlib.import_module('hotdocs_fixtures.' + name)\n"
    "    except Exception as exc:\n"
    "        print('" + _MARKER + "' + json.dumps([name, type(exc).__name__, str(exc)]))\n"
    "        break\n"
)


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root() -> Path:
    here = Path(__file__).resolve().parent
    for directory in [here, *here.parents]:
        if directory.name == "gen":
            return directory.parent
    return here.parent


def _find_adapter(repo_root: Path, prefix: str, name: str) -> Path | None:
    rel = Path("gen") / f"{prefix}-{name}" / f"{prefix}_{name.replace('-', '_')}.py"
    for root in (repo_root, _tool_root()):
        candidate = root / rel
        if candidate.is_file():
            return candidate
    return None


def _hash_if(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _load_module(path: Path):
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _provision(label: str, adapter: Path | None, repo_root: Path, unknown: str):
    """Returns (report, module, failure_message)."""
    if adapter is None:
        return None, None, unknown
    try:
        module = _load_module(adapter)
        report = module.provision(repo_root)
    except Exception as exc:
        return None, None, f"{label} adapter failed: {type(exc).__name__}: {exc}"
    if not _get(report, "ok"):
        return report, module, _get(report, "reason")
    return report, module, None


def _frontmatter(path: Path) -> list[str]:
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    out = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        out.append(line)
    return out


def _list_line(lines: list[str], key: str) -> list[str]:
    for line in lines:
        if line.startswith(key + ":"):
            inner = line[line.index("[") + 1 : line.index("]")]
            return [item.strip() for item in inner.split(",") if item.strip()]
    return []


@dataclass
class RunEnvironment:
    ok: bool
    failure_message: str | None
    interpreter: str | None
    assets: list
    drivers: list
    plugin_dir: str | None
    _repo_root: Path | None = field(default=None, repr=False, compare=False)
    _slug: str | None = field(default=None, repr=False, compare=False)
    _asset_adapters: list = field(default_factory=list, repr=False, compare=False)
    _driver_entries: list = field(default_factory=list, repr=False, compare=False)

    def pytest_args(self) -> list[str]:
        return ["-p", "hotdocs_run_plugins"]

    def driver_fixtures(self) -> list[str]:
        return [entry["fixture"] for entry in self._driver_entries]

    def env_for(self, code_dir: Path) -> dict[str, str]:
        base = Path(code_dir).absolute()
        repo_root = self._repo_root.absolute()
        assets = [
            {"path": path, "file": str(base / path), "adapter": str(Path(adapter).absolute())}
            for path, adapter in self._asset_adapters
        ]
        drivers = [
            {
                "name": entry["name"],
                "fixture": entry["fixture"],
                "adapter": str(Path(entry["adapter"]).absolute()),
                "repo_root": str(repo_root),
            }
            for entry in self._driver_entries
        ]
        env = {
            "HOTDOCS_ASSETS": json.dumps(assets),
            "HOTDOCS_DRIVERS": json.dumps(drivers),
        }
        if self._slug is not None and Path(code_dir).resolve() == (
            self._repo_root / "gen" / self._slug
        ).resolve():
            env["HOTDOCS_SCREENSHOTS"] = str(repo_root / ".hotdocs" / "screenshots" / self._slug)
        return env

    def close(self) -> None:
        if self.plugin_dir is not None:
            shutil.rmtree(self.plugin_dir, ignore_errors=True)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "failure_message": self.failure_message,
            "interpreter": self.interpreter,
            "assets": self.assets,
            "drivers": self.drivers,
            "plugin_dir": self.plugin_dir,
        }


def _install_fixtures(plugin_dir: Path, interpreter: str, slug: str, files: list[Path]):
    if not files:
        return None
    prefix = f"fixture specs/components/{slug}/acceptance/fixtures/"
    for file in files:
        if not file.stem.isidentifier():
            return f"{prefix}{file.name}: name is not an identifier"
    package = plugin_dir / "hotdocs_fixtures"
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    for file in files:
        (package / file.name).write_bytes(file.read_bytes())
    env = dict(os.environ)
    env["PYTHONPATH"] = str(plugin_dir)
    proc = subprocess.run(
        [interpreter, "-B", "-c", _IMPORT_SCRIPT, *[file.stem for file in files]],
        cwd=str(plugin_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    for line in proc.stdout.splitlines():
        if line.startswith(_MARKER):
            name, exc_type, message = json.loads(line[len(_MARKER):])
            return f"{prefix}{name}.py failed to import: {exc_type}: {message}"
    return None


def _prepare(repo_root, slug, assets, driver_names, fixture_files) -> RunEnvironment:
    repo_root = Path(repo_root)
    reports: dict = {}
    failure = None

    kinds = list(dict.fromkeys(["python", *[kind for kind, _ in assets]]))
    for kind in kinds:
        report, _, failure = _provision(
            kind, _find_adapter(repo_root, "kind", kind), repo_root, f"unknown asset kind: {kind}"
        )
        reports[kind] = report
        if failure is not None:
            break

    driver_reports: dict = {}
    driver_modules: dict = {}
    drivers_sorted = sorted(driver_names)
    if failure is None:
        for name in drivers_sorted:
            report, module, failure = _provision(
                name,
                _find_adapter(repo_root, "driver", name),
                repo_root,
                f"unknown test driver: {name}",
            )
            driver_reports[name] = report
            driver_modules[name] = module
            if failure is not None:
                break

    asset_entries = []
    for kind, path in [("python", "."), *assets]:
        report = reports.get(kind)
        asset_entries.append(
            {
                "kind": kind,
                "path": path,
                "definition_sha256": _hash_if(
                    repo_root / "specs" / "architecture" / f"asset-kind-{kind}.md"
                ),
                "adapter_sha256": _hash_if(_find_adapter(repo_root, "kind", kind)),
                "versions": dict(_get(report, "versions") or {}),
                "lockfile_sha256": _get(report, "lockfile_sha256"),
            }
        )

    driver_entries = []
    for name in drivers_sorted:
        report = driver_reports.get(name)
        driver_entries.append(
            {
                "name": name,
                "definition_sha256": _hash_if(
                    repo_root / "specs" / "architecture" / f"test-driver-{name}.md"
                ),
                "adapter_sha256": _hash_if(_find_adapter(repo_root, "driver", name)),
                "versions": dict(_get(report, "versions") or {}),
                "lockfile_sha256": _get(report, "lockfile_sha256"),
            }
        )

    if failure is not None:
        return RunEnvironment(False, failure, None, asset_entries, driver_entries, None,
                              repo_root, slug)

    interpreter = _get(reports["python"], "interpreter")
    plugin_dir = Path(tempfile.mkdtemp())
    (plugin_dir / "hotdocs_run_plugins.py").write_text(_PLUGIN, encoding="utf-8")
    failure = _install_fixtures(plugin_dir, interpreter, slug, fixture_files)
    if failure is not None:
        shutil.rmtree(plugin_dir, ignore_errors=True)
        return RunEnvironment(False, failure, None, asset_entries, driver_entries, None,
                              repo_root, slug)

    return RunEnvironment(
        True,
        None,
        interpreter,
        asset_entries,
        driver_entries,
        str(plugin_dir),
        repo_root,
        slug,
        [(path, _find_adapter(repo_root, "kind", kind)) for kind, path in assets],
        [
            {
                "name": name,
                "fixture": driver_modules[name].FIXTURE,
                "adapter": _find_adapter(repo_root, "driver", name),
            }
            for name in drivers_sorted
        ],
    )


def prepare(component_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(repo_root)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    component_dir = repo_root / "specs" / "components" / slug
    lines = _frontmatter(component_dir / "component.md")
    assets = []
    for item in _list_line(lines, "assets"):
        kind, _, path = item.partition(":")
        assets.append((kind.strip(), path.strip()))
    drivers = _list_line(lines, "drivers")
    fixture_files = sorted(
        p for p in (component_dir / "acceptance" / "fixtures").glob("*.py") if p.is_file()
    )
    return _prepare(repo_root, slug, assets, drivers, fixture_files)


def prepare_capability(capability_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(repo_root)
    drivers: list[str] = []
    for doc in sorted((repo_root / "specs" / "product").glob("*.md")):
        lines = _frontmatter(doc)
        if any(line.startswith("id:") and line[3:].strip() == capability_id for line in lines):
            drivers = _list_line(lines, "drivers")
            break
    return _prepare(repo_root, None, [], drivers, [])
