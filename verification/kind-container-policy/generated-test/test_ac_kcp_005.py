# hotdocs-criterion: sha256:cda0e4870e23a2129073aa7d6f2945937e8bf7f1005edd5699a9e48c532e9a6e
import os

import kind_container_policy


NEEDS = {
    "ok": False,
    "reason": "container-policy needs podman >= 4.0 or docker >= 24.0",
    "versions": {},
    "lockfile_sha256": None,
    "interpreter": None,
}

PODMAN_OLD = "podman version 3.4.4"
PODMAN_NEW = "podman version 6.2.1"
DOCKER_VERSION = "Docker version 27.3.1, build 1a2b3c4"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_fake(fake, name, version_text):
    fake.mkdir(parents=True, exist_ok=True)
    calls = str(fake / (name + ".calls"))
    source = (
        "#!/bin/sh\n"
        + 'for a in "$@"; do printf \'%s\\n\' "$a" >> ' + repr(calls) + "; done\n"
        + "printf '%s\\n' '----' >> " + repr(calls) + "\n"
        + 'case "$1" in\n'
        + "  --version) printf '%s\\n' " + repr(version_text) + " ;;\n"
        + "  info) exit 0 ;;\n"
        + "  image) exit 0 ;;\n"
        + "esac\n"
        + "exit 0\n"
    )
    script = fake / name
    script.write_text(source, encoding="utf-8")
    os.chmod(script, 0o755)
    return script


def read_calls(fake, name):
    path = fake / (name + ".calls")
    if not path.exists():
        return []
    calls = []
    current = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line == "----":
            calls.append(current)
            current = []
        else:
            current.append(line)
    return calls


def test_empty_path_gives_needs(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    fake.mkdir()
    monkeypatch.setenv("PATH", str(fake))
    result = kind_container_policy.provision(tmp_path)
    assert result == NEEDS


def test_only_old_podman_gives_needs(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    make_fake(fake, "podman", PODMAN_OLD)
    monkeypatch.setenv("PATH", str(fake))
    result = kind_container_policy.provision(tmp_path)
    assert result == NEEDS


def test_old_podman_and_docker_chooses_docker(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    make_fake(fake, "podman", PODMAN_OLD)
    make_fake(fake, "docker", DOCKER_VERSION)
    monkeypatch.setenv("PATH", str(fake))
    result = kind_container_policy.provision(tmp_path)
    assert result == {
        "ok": True,
        "reason": "",
        "versions": {"docker": "27.3.1"},
        "lockfile_sha256": None,
        "interpreter": None,
    }
    assert read_calls(fake, "podman") == [["--version"]]
    assert read_calls(fake, "docker") == [
        ["--version"],
        ["info"],
        ["image", "inspect", "docker.io/library/python:3.13-slim"],
    ]


def test_container_engines_global_is_read_at_call_time(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    make_fake(fake, "podman", PODMAN_NEW)
    make_fake(fake, "docker", DOCKER_VERSION)
    monkeypatch.setenv("PATH", str(fake))
    monkeypatch.setattr(kind_container_policy, "CONTAINER_ENGINES", ("docker",))
    result = kind_container_policy.provision(tmp_path)
    assert field(result, "versions") == {"docker": "27.3.1"}
    assert read_calls(fake, "podman") == []