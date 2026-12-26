# Library

One module file, `test_probe.py`, never a package.

```
probe(test_source: str, criterion_bundle, module_name: str | list[str], *,
      timeout: float = 60.0, interpreter: str | None = None,
      assets: list[str] | None = None, drivers: list[str] | None = None) -> ProbeReport
GATE_VERSION: str  # "test-probe@1.7.0"
```

`interpreter` is the Python that runs the component's tests, the
`interpreter` the `python` adapter's `provision` reports
(`specs/architecture/asset-kinds.md`); `None` means `sys.executable`.
`assets` is the `path` of each asset the component declares, such as
`["static/app.js"]`, or `None` when the caller does not know them.
`drivers` is the fixture name of each test driver the component
declares, such as `["browser"]` (`specs/architecture/test-drivers.md`).

`criterion_bundle` is a `CriterionBundle` or a mapping with its keys
(`spec-bundle-assembler`'s `interface/data/CriterionBundle.md`); only
`dependency_interfaces` and `fixtures` are read: the first a dict from
component id to that component's `interface/` text, the second a dict
from shared fixture name to its Python text (`R-PROBE-010`), each with
dual dict-or-attribute access, a missing key meaning `{}`.
`module_name` is the importable name of the component's module, such as
`slugify`, or a list of such names, such as a capability scenario's
realizing modules `["slugify", "url_tools"]`; a string is read as a
one-name list, and every name below means each name of that list.

## How a probe runs

The checks run in this order, each giving only these kinds:

1. syntax (`R-PROBE-001`): `syntax_error`; on one, nothing else runs;
2. pyflakes (`R-PROBE-002`): `undefined_name` only; every other pyflakes
   message, such as an unused import, gives no finding of any kind;
3. imports (`R-PROBE-003`): `unknown_import`, message
   `cannot import '<part>'`, `<part>` the import's first dotted part;
4. fake arity (`R-PROBE-004`): `fake_signature_mismatch`;
5. the stub run (`R-PROBE-005`): `collection_error`, `test_bug`,
   `probe_timeout`, `vacuous`.

The stub run happens only when checks 1 to 4 found no `error`; otherwise
`tests_run` and `tests_reached` are `0`. An import resolves when its
first dotted part is a name of `module_name` (the stub answers every name), a
standard-library module, or anything `importlib.util.find_spec` finds,
such as `pytest`: in the probing process when `interpreter` is `None`,
else in one subprocess of `interpreter`, the current environment kept,
that checks every remaining part. A `testcase` **reached** the code
under test exactly when its `failure` or `error` message contains
`HotdocsProbeStubReached` (`R-PROBE-005`). A timed-out run
gives exactly one finding, `probe_timeout`: its report is not read. A file
pytest cannot collect appears in `report.xml` as a `testcase` with an
`error` whose `message` is `collection failure`; it is no test, and gives
exactly one finding, `collection_error`, with `tests_run` `0`. The
one temporary directory is made by `tempfile.mkdtemp()` with no
arguments.

## The stub run

The stub run executes, in a fresh temporary directory holding only the
test file (named `test_probe_target.py`), one stub module per name
of `module_name` (`<name>.py`, each with the source below), the
asset plugin `hotdocs_probe_assets.py` (`R-PROBE-007`) and, when the
bundle's `fixtures` is not empty, the package `hotdocs_fixtures/`
(`R-PROBE-010`):

```
<interpreter> -m pytest -q -p no:cacheprovider --noconftest
    -p hotdocs_probe_assets --junitxml=<tmp>/report.xml test_probe_target.py
```

with `PYTHONPATH` set to that directory alone, the current directory
set to it, `HOTDOCS_PROBE_ASSETS` set to `json.dumps(assets)` when
`assets` is not `None` and removed from the environment otherwise, and
`HOTDOCS_PROBE_DRIVERS` set to `json.dumps(drivers or [])`. Each `testcase` element of `report.xml` is one test; a
`failure` or `error` child carries a `message` attribute, which for a
failure begins with the exception's type name, possibly module-qualified
(`NameError: ...`, `slugify.HotdocsProbeStubReached: ...`).

The stub module's source is exactly:

```python
class HotdocsProbeStubReached(BaseException):
    pass


class _Stub:
    def __init__(self, name):
        self._name = name

    def __call__(self, *args, **kwargs):
        raise HotdocsProbeStubReached(self._name)

    def __getattr__(self, name):
        return _Stub(self._name + "." + name)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _Stub(name)
```

The asset plugin's source is exactly:

```python
import json
import os

import pytest


class HotdocsProbeStubReached(BaseException):
    pass


class HotdocsProbeUndeclaredAsset(KeyError):
    pass


def _reached(*args, **kwargs):
    raise HotdocsProbeStubReached("asset_runner")


def _declared(path):
    listed = os.environ.get("HOTDOCS_PROBE_ASSETS")
    if listed is not None:
        return path in json.loads(listed)
    parts = path.replace("\\", "/").split("/")
    return not (path.startswith("/") or parts[0] == "gen" or ".." in parts)


@pytest.fixture
def asset_runner():
    def runner(path):
        if not _declared(path):
            raise HotdocsProbeUndeclaredAsset(
                f"asset_runner: {path!r} is not a declared asset path")
        return _reached

    return runner


class _DriverStub:
    def __init__(self, name):
        self._name = name

    def __getattr__(self, name):
        raise HotdocsProbeStubReached(self._name + "." + name)


def _driver_fixture(name):
    @pytest.fixture(name=name)
    def fixture():
        return _DriverStub(name)

    return fixture


for _name in json.loads(os.environ.get("HOTDOCS_PROBE_DRIVERS", "[]")):
    globals()["_driver_" + _name] = _driver_fixture(_name)
```

Test fixtures: a test passes `test_source` as a string literal and a
plain dict as `criterion_bundle`, such as
`{"dependency_interfaces": {"comp-bar": "bar_get(key: str) -> str"}}`.

Implements: `specs/architecture/asset-kinds.md`, `specs/architecture/run-environment.md`
