# hotdocs-criterion: sha256:62c0ec50271cf5a0d6bce81d7f5c41a2f3b6108e7452312ef047e11787867feb
import os

import agentic_generator  # noqa: F401  (the component under test; its declared asset is probed)


def test_ac_agent_013_policy_probe_reports_exact_values(asset_runner):
    # Given the real engine: CONTAINER_ENGINES is left at its default.
    # When the declared policy asset is probed through the fixture, once.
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

    # Then it returns exactly the expected object.
    assert isinstance(probe, dict), "probe returned " + repr(probe)
    assert probe == expected, (
        "probe returned " + repr(probe) + ", expected " + repr(expected)
    )