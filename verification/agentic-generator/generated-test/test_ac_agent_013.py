# hotdocs-criterion: sha256:96f5c0f45de03de307e50fe83d66493d88b2f3032784d0e45f76c56020ceb65f
import os

import agentic_generator  # noqa: F401  (the component under test; its asset is probed below)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_agent_013_policy_probe_reports_exact_values(asset_runner):
    # Real engine: CONTAINER_ENGINES is left at its default; without a
    # running podman or docker this test fails, never skips.
    probe = asset_runner("sandbox/policy.txt")("probe", [])

    expected = {
        "network": False,
        "root_mount": "ro",
        "bundle_writable": False,
        "work_writable": True,
        "cap_bnd": "0000000000000000",
        "no_new_privs": 1,
        "memory_max": 1073741824,
        "swap_max": 0,
        "pids_max": 128,
        "cpu_max": "200000 100000",
        "nofile": [256, 256],
        "uid": os.getuid(),
    }

    assert isinstance(probe, dict), "probe returned " + repr(probe)
    assert probe == expected