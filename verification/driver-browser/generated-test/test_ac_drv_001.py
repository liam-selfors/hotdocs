# hotdocs-criterion: sha256:7e54f3390c860c3dfa308a5cc27406dc341f8b836a5281183c11a3f8f747a4f5
import time
from pathlib import Path

import pytest

import driver_browser


SHARED_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def first_report():
    SHARED_ROOT.mkdir(parents=True, exist_ok=True)
    report = driver_browser.provision(SHARED_ROOT)
    if not field(report, "ok"):
        pytest.fail("browser provisioning failed: " + str(field(report, "reason")))
    return report


def test_ac_drv_001_provision_twice_same_versions_and_fast(first_report):
    start = time.monotonic()
    second_report = driver_browser.provision(SHARED_ROOT)
    elapsed = time.monotonic() - start

    for report in (first_report, second_report):
        assert field(report, "ok") is True, field(report, "reason")
        assert field(report, "lockfile_sha256") is None

    first_versions = field(first_report, "versions")
    second_versions = field(second_report, "versions")

    assert first_versions == second_versions

    for versions in (first_versions, second_versions):
        assert versions["playwright"] == "1.64.1"
        chromium = versions["chromium"]
        assert isinstance(chromium, str)
        assert chromium.strip() != ""

    assert elapsed < 30, "second provision took " + repr(elapsed) + " seconds"