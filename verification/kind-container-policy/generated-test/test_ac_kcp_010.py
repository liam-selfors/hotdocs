# hotdocs-criterion: sha256:6b49760e3cba9b73972bc215483541ca987ca3872c132a9959c5331ad1c232ab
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


def test_ac_kcp_010_strength_sites_descriptions(tmp_path):
    path = tmp_path / "policy.txt"
    path.write_text(POLICY_TXT, encoding="utf-8")

    sites = kind_container_policy.strength_sites(path)

    assert [field(site, "description") for site in sites] == [
        "2: --network=none removed",
        "3: --read-only removed",
        "4: --cap-drop=all removed",
        "5: --security-opt=no-new-privileges removed",
        "6: --memory=512m removed",
        "7: --memory-swap=512m removed",
        "8: --pids-limit=64 removed",
        "9: --cpus=1 removed",
        "10: --ulimit=nofile=256:256 removed",
    ]


def test_ac_kcp_010_first_site_exact(tmp_path):
    path = tmp_path / "policy.txt"
    path.write_text(POLICY_TXT, encoding="utf-8")

    sites = kind_container_policy.strength_sites(path)

    assert sites[0] == {
        "description": "2: --network=none removed",
        "line": 2,
        "option": "--network=none",
    }


def test_ac_kcp_010_invalid_layout_gives_no_sites(tmp_path):
    path = tmp_path / "policy.txt"
    path.write_text("--read-only\n--privileged\n", encoding="utf-8")

    assert kind_container_policy.strength_sites(path) == []