# hotdocs-criterion: sha256:7e4320c3257653635bbbb5ca05967e5938b965e25de391a445e155cd9ce97483
import os

import kind_container_policy


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_fake(fake, answers):
    """Write a fake podman into directory `fake`.

    `answers` maps a first argument to a list of shell lines run for it.
    """
    fake.mkdir(parents=True, exist_ok=True)
    calls = str(fake / "podman.calls")
    lines = [
        "#!/bin/sh",
        "for a in \"$@\"; do printf '%s\\n' \"$a\" >> " + repr(calls) + "; done",
        "printf '%s\\n' '----' >> " + repr(calls),
        "case \"$1\" in",
    ]
    for arg, body in answers.items():
        lines.append("  " + repr(arg) + ")")
        for b in body:
            lines.append("    " + b)
        lines.append("    ;;")
    lines.append("esac")
    lines.append("exit 0")
    script = fake / "podman"
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(script, 0o755)
    return fake / "podman.calls"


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


VERSION = ["printf '%s\\n' " + repr("podman version 6.2.1"), "exit 0"]


def test_ac_kcp_006_podman_not_running(tmp_path, monkeypatch):
    fake = tmp_path / "case_not_running" / "bin"
    calls_file = make_fake(
        fake,
        {
            "--version": VERSION,
            "info": [
                "printf '%s\\n' " + repr("Error: unable to connect to Podman socket") + " >&2",
                "exit 125",
            ],
        },
    )
    monkeypatch.setenv("PATH", str(fake))

    result = kind_container_policy.provision(tmp_path)

    assert {
        "ok": field(result, "ok"),
        "reason": field(result, "reason"),
        "versions": field(result, "versions"),
        "lockfile_sha256": field(result, "lockfile_sha256"),
        "interpreter": field(result, "interpreter"),
    } == {
        "ok": False,
        "reason": "container-policy environment: podman is not running",
        "versions": {"podman": "6.2.1"},
        "lockfile_sha256": None,
        "interpreter": None,
    }
    assert result == {
        "ok": False,
        "reason": "container-policy environment: podman is not running",
        "versions": {"podman": "6.2.1"},
        "lockfile_sha256": None,
        "interpreter": None,
    }
    assert read_calls(calls_file) == [["--version"], ["info"]]


def test_ac_kcp_006_pull_failed(tmp_path, monkeypatch):
    fake = tmp_path / "case_pull_failed" / "bin"
    make_fake(
        fake,
        {
            "--version": VERSION,
            "info": ["exit 0"],
            "image": ["exit 1"],
            "pull": [
                "printf '%s\\n' " + repr("Trying to pull docker.io/library/python:3.13-slim..."),
                "printf '%s\\n' " + repr("Error: initializing source: no such host") + " >&2",
                "printf '\\n' >&2",
                "exit 125",
            ],
        },
    )
    monkeypatch.setenv("PATH", str(fake))

    result = kind_container_policy.provision(tmp_path)

    expected = {
        "ok": False,
        "reason": "container-policy environment: pull failed: Error: initializing source: no such host",
        "versions": {"podman": "6.2.1"},
        "lockfile_sha256": None,
        "interpreter": None,
    }
    assert {
        "ok": field(result, "ok"),
        "reason": field(result, "reason"),
        "versions": field(result, "versions"),
        "lockfile_sha256": field(result, "lockfile_sha256"),
        "interpreter": field(result, "interpreter"),
    } == expected
    assert result == expected