# hotdocs-criterion: sha256:b1b311cca13df3cb02370bd4535d58d02be0592e9094206b07b3c6347031e4da
import time
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def shared_environment():
    REPO_ROOT.mkdir(parents=True, exist_ok=True)
    report = driver_browser.provision(REPO_ROOT)
    if not field(report, "ok"):
        pytest.fail("provision failed: " + str(field(report, "reason")))
    return REPO_ROOT


def _check_report(report):
    assert field(report, "ok") is True, field(report, "reason")
    assert field(report, "lockfile_sha256") is None
    versions = field(report, "versions")
    assert isinstance(versions, dict)
    assert versions.get("playwright") == "1.64.1"
    chromium = versions.get("chromium")
    assert isinstance(chromium, str)
    assert chromium.strip() != ""
    return versions


def test_ac_drv_001_provision_twice_is_stable_and_fast(shared_environment):
    first = driver_browser.provision(shared_environment)
    first_versions = _check_report(first)

    start = time.monotonic()
    second = driver_browser.provision(shared_environment)
    elapsed = time.monotonic() - start
    second_versions = _check_report(second)

    assert first_versions == second_versions
    assert elapsed < 30, "second provision took " + repr(elapsed) + " seconds"