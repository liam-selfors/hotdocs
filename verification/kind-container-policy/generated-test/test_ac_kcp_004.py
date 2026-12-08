# hotdocs-criterion: sha256:0c48bf3e0d904bfd4c494592ac0821d37adb61a8e46d568f6f402b46bb565949
import os

import kind_container_policy


PROBE = "docker.io/library/python:3.13-slim"


def shell_quote(text):
    return "'" + text.replace("'", "'\"'\"'") + "'"


def write_fake(fake, name, image_exit, pull_exit):
    calls = str(fake / (name + ".calls"))
    lines = [
        "#!/bin/sh",
        'for a in "$@"; do printf \'%s\\n\' "$a" >> ' + shell_quote(calls) + "; done",
        "printf '%s\\n' '----' >> " + shell_quote(calls),
        'case "$1" in',
        "  --version) printf '%s\\n' 'podman version 6.2.1' ;;",
        "  info) exit 0 ;;",
        "  image) exit " + str(image_exit) + " ;;",
        "  pull) exit " + str(pull_exit) + " ;;",
        "esac",
        "exit 0",
    ]
    script = fake / name
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(script, 0o755)
    return fake / (name + ".calls")


def read_calls(calls_file):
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


def test_ac_kcp_004(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    fake.mkdir()
    calls_file = write_fake(fake, "podman", 0, 0)
    monkeypatch.setenv("PATH", str(fake))

    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    expected = {
        "ok": True,
        "reason": "",
        "versions": {"podman": "6.2.1"},
        "lockfile_sha256": None,
        "interpreter": None,
    }

    result = kind_container_policy.provision(repo_root)
    assert result == expected
    assert read_calls(calls_file) == [
        ["--version"],
        ["info"],
        ["image", "inspect", PROBE],
    ]
    assert list(repo_root.iterdir()) == []

    write_fake(fake, "podman", 1, 0)
    calls_file.unlink()

    result2 = kind_container_policy.provision(repo_root)
    assert result2 == expected
    assert read_calls(calls_file) == [
        ["--version"],
        ["info"],
        ["image", "inspect", PROBE],
        ["pull", PROBE],
    ]
    assert list(repo_root.iterdir()) == []