# hotdocs-criterion: sha256:4c3feb464498e84e6da7656c4a7f5ea3c5cf168b35c038b36876ff0e8182eee7
import os
import stat

import pytest

import kind_container_policy


def _sh_quote(text):
    return "'" + text.replace("'", "'\"'\"'") + "'"


def _write_fake_docker(fake):
    fake.mkdir(parents=True, exist_ok=True)
    calls = fake / "docker.calls"
    script = (
        "#!/bin/sh\n"
        + 'for a in "$@"; do printf \'%s\\n\' "$a" >> ' + _sh_quote(str(calls)) + "; done\n"
        + "printf '%s\\n' '----' >> " + _sh_quote(str(calls)) + "\n"
        + 'case "$1" in\n'
        + "  --version) printf '%s\\n' " + _sh_quote("Docker version 27.3.1, build 1a2b3c4") + " ;;\n"
        + "  run) printf '%s\\n' " + _sh_quote('{"a": 1}') + "; exit 0 ;;\n"
        + "esac\n"
        + "exit 0\n"
    )
    path = fake / "docker"
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755 | stat.S_IXUSR)
    return calls


def _read_calls(calls_file):
    if not calls_file.exists():
        return []
    result = []
    current = []
    for line in calls_file.read_text(encoding="utf-8").splitlines():
        if line == "----":
            result.append(current)
            current = []
        else:
            current.append(line)
    return result


def test_ac_kcp_008(tmp_path, monkeypatch):
    policy = tmp_path / "p.txt"
    policy.write_text("--network=none\n--read-only\n", encoding="utf-8")

    fake = tmp_path / "bin"
    calls_file = _write_fake_docker(fake)
    monkeypatch.setenv("PATH", str(fake))

    run = kind_container_policy.asset_runner(policy)

    # run("probe", []) returns exactly {"a": 1}
    result = run("probe", [])
    assert result == {"a": 1}

    calls = _read_calls(calls_file)
    run_calls = [c for c in calls if c and c[0] == "run"]
    assert len(run_calls) == 1
    run_args = run_calls[0]

    assert "--pull=never" in run_args
    i = run_args.index("--pull=never")
    after = run_args[i + 1:i + 5]
    assert len(after) == 4
    assert after[0] == "--network=none"
    assert after[1] == "--read-only"
    assert after[2] == "--user=" + str(os.getuid()) + ":" + str(os.getgid())
    suffix = "/bundle:/sandbox/bundle:ro"
    assert after[3].startswith("--volume=")
    assert after[3].endswith(suffix)
    root = after[3][len("--volume="):-len(suffix)]
    assert root != ""
    assert after[3] == "--volume=" + root + suffix
    assert "--userns=keep-id" not in run_args

    # run("shell", []) raises and adds no docker call
    before = _read_calls(calls_file)
    with pytest.raises(kind_container_policy.AssetError) as excinfo:
        run("shell", [])
    assert str(excinfo.value) == "no entry shell"
    assert _read_calls(calls_file) == before

    # policy re-read at call time: invalid layout
    policy.write_text("--privileged\n", encoding="utf-8")
    with pytest.raises(kind_container_policy.AssetError) as excinfo:
        run("probe", [])
    assert str(excinfo.value) == (
        "invalid layout: line 1: option not allowed: --privileged"
    )

    # no engine on PATH
    policy.write_text("--read-only\n", encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    with pytest.raises(kind_container_policy.AssetError) as excinfo:
        run("probe", [])
    assert str(excinfo.value) == (
        "container-policy needs podman >= 4.0 or docker >= 24.0"
    )