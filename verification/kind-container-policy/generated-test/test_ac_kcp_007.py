# hotdocs-criterion: sha256:8d5fb9b911ef3cd74c98da12d18e3cd94be48d121d9b887df1471be2f9096511
import os
import re
import tempfile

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


def write_fake_podman(fake):
    calls_path = str(fake / "podman.calls")
    script = (
        "#!/bin/sh\n"
        + "for a in \"$@\"; do printf '%s\\n' \"$a\" >> " + repr(calls_path) + "; done\n"
        + "printf '%s\\n' '----' >> " + repr(calls_path) + "\n"
        + "case \"$1\" in\n"
        + "  --version) printf '%s\\n' 'podman version 6.2.1' ;;\n"
        + "  run) printf '%s\\n' 'starting'; printf '%s\\n' "
        + "'{\"network\": false, \"uid\": 7}' ;;\n"
        + "esac\n"
        + "exit 0\n"
    )
    path = fake / "podman"
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)
    return fake / "podman.calls"


def read_calls(calls_file):
    if not calls_file.exists():
        return []
    calls = []
    current = []
    for line in calls_file.read_text(encoding="utf-8").splitlines():
        if line == "----":
            calls.append(current)
            current = []
        else:
            current.append(line)
    return calls


def test_ac_kcp_007_probe_run_command_and_result(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    fake.mkdir()
    calls_file = write_fake_podman(fake)
    monkeypatch.setenv("PATH", str(fake))

    policy = tmp_path / "policy.txt"
    policy.write_text(POLICY_TEXT, encoding="utf-8")

    run = kind_container_policy.asset_runner(policy)

    first = run("probe", [])
    second = run("probe", [])

    assert first == {"network": False, "uid": 7}
    assert second == {"network": False, "uid": 7}

    calls = read_calls(calls_file)
    assert len(calls) == 4, calls
    assert calls[0] == ["--version"]
    assert calls[2] == ["--version"]
    assert calls[1][:1] == ["run"]
    assert calls[3][:1] == ["run"]
    for call in calls:
        assert call[:1] not in (["info"], ["image"], ["pull"])

    names = []
    roots = []
    for call in (calls[1], calls[3]):
        assert len(call) >= 4
        name = call[3]
        volume = next(a for a in call if a.startswith("--volume="))
        root = volume[len("--volume="):volume.index("/bundle:")]
        expected = [
            "run", "--rm", "--name", name, "--pull=never",
            "--network=none", "--read-only", "--cap-drop=all",
            "--security-opt=no-new-privileges", "--memory=512m",
            "--memory-swap=512m", "--pids-limit=64", "--cpus=1",
            "--ulimit=nofile=256:256", "--userns=keep-id",
            "--volume=" + root + "/bundle:/sandbox/bundle:ro",
            "--volume=" + root + "/work:/sandbox/work",
            "--volume=" + root + "/tmp:/sandbox/tmp",
            "--workdir=/sandbox",
            "--env=HOME=/sandbox/tmp", "--env=TMPDIR=/sandbox/tmp",
            "docker.io/library/python:3.13-slim", "python",
            "/sandbox/work/probe.py",
        ]
        assert call == expected
        assert re.fullmatch(r"hotdocs-[0-9a-f]{12}", name)
        names.append(name)
        roots.append(root)

    assert names[0] != names[1]
    assert roots[0] != roots[1]
    for root in roots:
        assert os.path.dirname(root) == tempfile.gettempdir()
        assert not os.path.exists(root)