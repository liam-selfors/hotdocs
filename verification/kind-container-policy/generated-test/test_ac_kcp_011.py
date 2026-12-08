# hotdocs-criterion: sha256:e590b3a586ab1041a8b5435460e1a21fbb7b3b579eab83604aa3daa9e94146e5
import pytest

import kind_container_policy


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_kcp_011_apply_site_removes_exactly_one_line_and_rejects_mismatched_sites(tmp_path):
    path = tmp_path / "p.txt"
    path.write_bytes(b"--read-only\r\n# keep\r\n  --cpus=1  \r\n--pids-limit=64")

    sites = kind_container_policy.strength_sites(path)
    descriptions = [field(site, "description") for site in sites]
    assert descriptions == [
        "1: --read-only removed",
        "3: --cpus=1 removed",
        "4: --pids-limit=64 removed",
    ]

    kind_container_policy.apply_site(path, sites[1])

    expected = b"--read-only\r\n# keep\r\n--pids-limit=64"
    assert path.read_bytes() == expected

    with pytest.raises(ValueError):
        kind_container_policy.apply_site(
            path, {"description": "x", "line": 2, "option": "--read-only"}
        )
    assert path.read_bytes() == expected

    with pytest.raises(ValueError):
        kind_container_policy.apply_site(
            path, {"description": "x", "line": 9, "option": "--read-only"}
        )
    assert path.read_bytes() == expected