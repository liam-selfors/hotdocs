# hotdocs-criterion: sha256:3ed3a7f4b1a002d5bc31a704c151daeff0d4e00743284d9d63dc7a656b34d7c3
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


def test_ac_kcp_003_surface_names(tmp_path):
    policy = tmp_path / "policy.txt"
    policy.write_text(POLICY_TXT, encoding="utf-8")
    one = tmp_path / "one.txt"
    one.write_text("# only\n--read-only\n", encoding="utf-8")
    bad = tmp_path / "bad.txt"
    bad.write_text("--read-only\n--privileged\n", encoding="utf-8")

    assert kind_container_policy.surface(policy) == {
        "names": [
            "--cap-drop",
            "--cpus",
            "--memory",
            "--memory-swap",
            "--network",
            "--pids-limit",
            "--read-only",
            "--security-opt",
            "--ulimit=nofile",
        ]
    }
    assert kind_container_policy.surface(one) == {"names": ["--read-only"]}
    assert kind_container_policy.surface(bad) == {"names": []}