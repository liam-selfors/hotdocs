# hotdocs-criterion: sha256:9d224d290d3d620e1a497e9d923cbd0afac2f3bf5394868669fcba5e140f349e
import os

import kind_container_policy


POLICY_TEXT = (
    "# hotdocs sandbox policy\n"
    "--network=none\n"
    "--read-only\n"
    "--cap-drop=all\n"
    "--security-opt=no-new-privileges\n"
    "--memory=512m\n"
    "--memory-swap=512m\n"
    "--pids-limit=64\n"
    "--cpus=1\n"
    "--ulimit=nofile=256:256\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_kcp_013_real_podman_probe_under_policy(tmp_path):
    result = kind_container_policy.provision(tmp_path)
    assert field(result, "ok") is True, field(result, "reason")
    versions = field(result, "versions")
    assert "podman" in versions, versions

    policy = tmp_path / "policy.txt"
    policy.write_text(POLICY_TEXT, encoding="utf-8")

    run = kind_container_policy.asset_runner(policy)
    probe = run("probe", [])

    assert probe == {
        "network": False,
        "root_mount": "ro",
        "bundle_writable": False,
        "work_writable": True,
        "cap_bnd": "0000000000000000",
        "no_new_privs": 1,
        "memory_max": 536870912,
        "swap_max": 0,
        "pids_max": 64,
        "cpu_max": "100000 100000",
        "nofile": [256, 256],
        "uid": os.getuid(),
    }