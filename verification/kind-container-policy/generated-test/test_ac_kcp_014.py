# hotdocs-criterion: sha256:941c45649aa61a7868ebeaf5e56c6034d80abe8fc6747d05ab37600ff94522b8
import os
import shutil

import kind_container_policy


POLICY_TXT = (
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


def full_probe():
    return {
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


def strong_suite_passes(probe):
    return probe == full_probe()


def weak_suite_passes(probe):
    if not isinstance(probe, dict):
        return False
    return probe.get("network") is False and probe.get("root_mount") == "ro"


def run_probe(policy_path):
    """Return (raised, probe): raised True when the call raised AssetError."""
    run = kind_container_policy.asset_runner(policy_path)
    try:
        probe = run("probe", [])
    except kind_container_policy.AssetError:
        return True, None
    return False, probe


def test_ac_kcp_014_calibration_pair_on_real_engine(tmp_path):
    result = kind_container_policy.provision(tmp_path)
    assert field(result, "ok") is True, field(result, "reason")
    versions = field(result, "versions")
    assert "podman" in versions

    original_dir = tmp_path / "original"
    original_dir.mkdir()
    policy = original_dir / "policy.txt"
    policy.write_text(POLICY_TXT, encoding="utf-8")

    # Unmutated file: both suites pass.
    raised, probe = run_probe(policy)
    assert raised is False
    assert strong_suite_passes(probe), probe
    assert weak_suite_passes(probe), probe

    sites = kind_container_policy.strength_sites(policy)
    assert len(sites) == 9

    strong_killed = []
    weak_killed = []
    weak_survivors = []
    for index, site in enumerate(sites):
        description = field(site, "description")
        site_dir = tmp_path / ("site-" + str(index))
        site_dir.mkdir()
        copy = site_dir / "policy.txt"
        shutil.copy(policy, copy)
        kind_container_policy.apply_site(copy, site)

        raised, probe = run_probe(copy)

        if raised or not strong_suite_passes(probe):
            strong_killed.append(description)
        if raised or not weak_suite_passes(probe):
            weak_killed.append(description)
        else:
            weak_survivors.append(description)

    # Strong suite: 9 of 9, at or above the 80% bar.
    assert len(strong_killed) == 9
    assert len(strong_killed) / len(sites) >= 0.8

    # Weak suite: exactly 3 of 9, below the bar.
    assert weak_killed == [
        "2: --network=none removed",
        "3: --read-only removed",
        "6: --memory=512m removed",
    ]
    assert weak_survivors == [
        "4: --cap-drop=all removed",
        "5: --security-opt=no-new-privileges removed",
        "7: --memory-swap=512m removed",
        "8: --pids-limit=64 removed",
        "9: --cpus=1 removed",
        "10: --ulimit=nofile=256:256 removed",
    ]
    assert len(weak_killed) / len(sites) < 0.8