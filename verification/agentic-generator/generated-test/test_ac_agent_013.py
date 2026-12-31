# hotdocs-criterion: sha256:bc281e73228ce9dc3c1d92cb0472a57334829ead97ba89cd0635f38e60fe98e4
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