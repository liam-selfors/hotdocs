# hotdocs-criterion: sha256:1c0253f5fd9fef56287297c832b87f16b6b3f8ba7b583286ed091b231f0aa614
import time
from pathlib import Path

import driver_browser


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SHARED_ROOT = Path.home() / ".cache" / "hotdocs-test"


def _check_report(report):
    ok = field(report, "ok")
    if ok is not True:
        reason = None
        try:
            reason = field(report, "reason")
        except (KeyError, AttributeError):
            pass
        raise AssertionError("provision failed: " + repr(reason))
    assert field(report, "lockfile_sha256") is None
    versions = field(report, "versions")
    assert field(versions, "playwright") == "1.64.1"
    chromium = field(versions, "chromium")
    assert isinstance(chromium, str)
    assert chromium != ""
    return versions


def test_ac_drv_001_provision_twice_same_versions_and_fast_second_call():
    SHARED_ROOT.mkdir(parents=True, exist_ok=True)

    first = driver_browser.provision(SHARED_ROOT)
    first_versions = _check_report(first)

    start = time.monotonic()
    second = driver_browser.provision(SHARED_ROOT)
    elapsed = time.monotonic() - start

    second_versions = _check_report(second)

    assert dict(first_versions) == dict(second_versions)
    assert elapsed < 30, "second provision took " + repr(elapsed) + " seconds"