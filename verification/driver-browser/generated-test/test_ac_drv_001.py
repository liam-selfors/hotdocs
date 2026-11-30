# hotdocs-criterion: sha256:16f03c9407f2de6dad51489e7249a02b4393bed2e82209e8e7f5ddcb98900f44
import time
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def first_report():
    REPO_ROOT.mkdir(parents=True, exist_ok=True)
    report = driver_browser.provision(REPO_ROOT)
    if not field(report, "ok"):
        pytest.fail("provision failed: " + str(field(report, "reason")))
    return report


def _check_report(report):
    assert field(report, "ok") is True, field(report, "reason")
    assert field(report, "lockfile_sha256") is None
    versions = field(report, "versions")
    assert isinstance(versions, dict)
    assert versions["playwright"] == "1.64.1"
    chromium = versions["chromium"]
    assert isinstance(chromium, str)
    assert chromium.strip() != ""
    return versions


def test_ac_drv_001_provision_twice_is_idempotent_and_fast(first_report):
    first_versions = _check_report(first_report)

    start = time.monotonic()
    second_report = driver_browser.provision(REPO_ROOT)
    elapsed = time.monotonic() - start

    second_versions = _check_report(second_report)

    assert second_versions == first_versions
    assert elapsed < 30, "second provision took " + repr(elapsed) + " seconds"