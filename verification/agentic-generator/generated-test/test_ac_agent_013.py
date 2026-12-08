# hotdocs-criterion: sha256:2beec5463caf4c72b698309bc4e191d91f2d1fef67a4aa68946e750e1381d204
import os

import agentic_generator


def test_ac_agent_013_policy_probe_reports_exact_values(asset_runner):
    # The real engine: CONTAINER_ENGINES is left at its default.
    assert agentic_generator.CONTAINER_ENGINES == ("podman", "docker")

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
    assert probe == expected