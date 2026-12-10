"""Provision a component's or capability's asset kinds and test drivers.

Writes the pytest plugin that gives every run the ``asset_runner`` fixture
and each declared driver's fixture (specs/architecture/run-environment.md).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PLUGIN_NAME = "hotdocs_run_plugins"

PLUGIN_SOURCE = '''"""Pytest plugin written by run-environment for one verification."""

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


def _load(adapter):
    spec = importlib.util.spec_from_file_location(Path(adapter).stem, adapter)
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
            f"asset_runner: {path!r} is not a declared asset (declared: {declared})"
        )

    return run


def _keep_screenshots(request, tmp_path):
    target = os.environ.get("HOTDOCS_SCREENSHOTS")
    if not target:
        return
    try:
        destination = Path(target) / request.path.stem
        shutil.rmtree(destination, ignore_errors=True)
        destination.mkdir(parents=True, exist_ok=True)
        for png in sorted((tmp_path / "screenshots").glob("*.png")):
            try:
                shutil.copy2(png, destination / png.name)
            except OSError:
                pass
    except OSError:
        pass


def _driver_fixture(entry):
    @pytest.fixture(name=entry["fixture"])
    def _fixture(request, tmp_path):
        module = _load(entry["adapter"])
        session = module.open_session(Path(entry["repo_root"]), tmp_path)
        yield session
        session.close()
        _keep_screenshots(request, tmp_path)

    return _fixture


for _index, _entry in enumerate(json.loads(os.environ.get("HOTDOCS_DRIVERS", "[]"))):
    globals()["_hotdocs_driver_fixture_%d" % _index] = _driver_fixture(_entry)
'''


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(
        (parent.parent for parent in here.parents if parent.name == "gen"),
        here.parent.parent,
    )


def _find(repo_root: Path, folder: str, filename: str):
    for root in (repo_root, _tool_root()):
        candidate = root / "gen" / folder / filename
        if candidate.exists():
            return candidate
    return None


def _hash(path):
    if path is None or not path.exists():
        return None
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _frontmatter(path: Path) -> list[str]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            return lines[1:index]
    return []


def _list_line(lines: list[str], key: str) -> list[str]:
    for line in lines:
        if line.startswith(key + ":"):
            inner = line[line.index("[") + 1 : line.index("]")]
            return [item.strip() for item in inner.split(",") if item.strip()]
    return []


def _scalar(lines: list[str], key: str):
    for line in lines:
        if line.startswith(key + ":"):
            return line[len(key) + 1 :].strip().strip("'\"")
    return None


def _load_adapter(path: Path):
    name = path.stem
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _provision(name: str, adapter: Path, repo_root: Path):
    """Return (ok, module, report, failure_message)."""
    try:
        module = _load_adapter(adapter)
        report = module.provision(repo_root)
    except Exception as exc:
        return False, None, None, f"{name} adapter failed: {type(exc).__name__}: {exc}"
    if not _get(report, "ok"):
        return False, module, report, _get(report, "reason")
    return True, module, report, None


def _versions(report) -> dict:
    return dict(_get(report, "versions") or {})


@dataclass
class RunEnvironment:
    ok: bool
    failure_message: str | None
    interpreter: str | None
    assets: list
    drivers: list
    plugin_dir: str | None
    _asset_files: list = field(default_factory=list, repr=False)
    _driver_entries: list = field(default_factory=list, repr=False)
    _fixtures: list = field(default_factory=list, repr=False)
    _repo_root: str | None = field(default=None, repr=False)
    _slug: str | None = field(default=None, repr=False)

    def pytest_args(self) -> list[str]:
        return ["-p", PLUGIN_NAME]

    def driver_fixtures(self) -> list[str]:
        return list(self._fixtures)

    def env_for(self, code_dir: Path) -> dict[str, str]:
        code_dir = Path(code_dir)
        env = {
            "HOTDOCS_ASSETS": json.dumps(
                [
                    {
                        "path": path,
                        "file": str((code_dir / path).absolute()),
                        "adapter": adapter,
                    }
                    for path, adapter in self._asset_files
                ]
            ),
            "HOTDOCS_DRIVERS": json.dumps(self._driver_entries),
        }
        if self._slug is not None:
            root = Path(self._repo_root)
            if code_dir.resolve() == (root / "gen" / self._slug).resolve():
                env["HOTDOCS_SCREENSHOTS"] = str(
                    root.resolve() / ".hotdocs" / "screenshots" / self._slug
                )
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


def _prepare(repo_root, declared_assets, declared_drivers, slug) -> RunEnvironment:
    repo_root = Path(repo_root)
    architecture = repo_root / "specs" / "architecture"

    kinds = list(dict.fromkeys(["python"] + [kind for kind, _ in declared_assets]))
    kind_adapters = {
        kind: _find(repo_root, f"kind-{kind}", f"kind_{kind.replace('-', '_')}.py")
        for kind in kinds
    }
    drivers = sorted(declared_drivers)
    driver_adapters = {
        name: _find(repo_root, f"driver-{name}", f"driver_{name.replace('-', '_')}.py")
        for name in drivers
    }

    ok = True
    failure = None
    kind_reports = {}
    for kind in kinds:
        adapter = kind_adapters[kind]
        if adapter is None:
            ok, failure = False, f"unknown asset kind: {kind}"
            break
        ok, _, kind_reports[kind], failure = _provision(kind, adapter, repo_root)
        if not ok:
            break

    driver_reports = {}
    fixtures = []
    if ok:
        for name in drivers:
            adapter = driver_adapters[name]
            if adapter is None:
                ok, failure = False, f"unknown test driver: {name}"
                break
            ok, module, driver_reports[name], failure = _provision(name, adapter, repo_root)
            if not ok:
                break
            fixtures.append(module.FIXTURE)

    assets = [
        {
            "kind": kind,
            "path": path,
            "definition_sha256": _hash(architecture / f"asset-kind-{kind}.md"),
            "adapter_sha256": _hash(kind_adapters[kind]),
            "versions": _versions(kind_reports.get(kind)),
            "lockfile_sha256": _get(kind_reports.get(kind), "lockfile_sha256"),
        }
        for kind, path in [("python", ".")] + declared_assets
    ]
    driver_entries = [
        {
            "name": name,
            "definition_sha256": _hash(architecture / f"test-driver-{name}.md"),
            "adapter_sha256": _hash(driver_adapters[name]),
            "versions": _versions(driver_reports.get(name)),
            "lockfile_sha256": _get(driver_reports.get(name), "lockfile_sha256"),
        }
        for name in drivers
    ]

    if not ok:
        return RunEnvironment(
            ok=False,
            failure_message=failure,
            interpreter=None,
            assets=assets,
            drivers=driver_entries,
            plugin_dir=None,
        )

    plugin_dir = tempfile.mkdtemp()
    (Path(plugin_dir) / f"{PLUGIN_NAME}.py").write_text(PLUGIN_SOURCE, encoding="utf-8")
    absolute_root = str(repo_root.resolve())
    return RunEnvironment(
        ok=True,
        failure_message=None,
        interpreter=_get(kind_reports["python"], "interpreter"),
        assets=assets,
        drivers=driver_entries,
        plugin_dir=plugin_dir,
        _asset_files=[
            (path, str(kind_adapters[kind].absolute())) for kind, path in declared_assets
        ],
        _driver_entries=[
            {
                "name": name,
                "fixture": fixture,
                "adapter": str(driver_adapters[name].absolute()),
                "repo_root": absolute_root,
            }
            for name, fixture in zip(drivers, fixtures)
        ],
        _fixtures=fixtures,
        _repo_root=str(repo_root),
        _slug=slug,
    )


def prepare(component_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(repo_root)
    slug = component_id.removeprefix("comp-")
    lines = _frontmatter(repo_root / "specs" / "components" / slug / "component.md")
    declared_assets = [
        tuple(item.split(":", 1)) for item in _list_line(lines, "assets")
    ]
    return _prepare(repo_root, declared_assets, _list_line(lines, "drivers"), slug)


def prepare_capability(capability_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(repo_root)
    drivers = []
    for path in sorted((repo_root / "specs" / "product").glob("*.md")):
        lines = _frontmatter(path)
        if _scalar(lines, "id") == capability_id:
            drivers = _list_line(lines, "drivers")
            break
    return _prepare(repo_root, [], drivers, None)
