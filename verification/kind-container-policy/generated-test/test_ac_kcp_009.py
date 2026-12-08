# hotdocs-criterion: sha256:9175e8ce06857964eca264e53ff9868aba5c6f8c397b653382ad1f8abe7ce66b
import os
import time
from pathlib import Path

import pytest

import kind_container_policy


def _sq(text):
    # Single-quote a value for /bin/sh.
    return "'" + text.replace("'", "'\"'\"'") + "'"


def _out(line):
    return "printf '%s\\n' " + _sq(line)


def _err(line):
    return "printf '%s\\n' " + _sq(line) + " >&2"


def _write_fake(tmp_path, run_body):
    fake = tmp_path / "bin"
    fake.mkdir()
    calls = fake / "podman.calls"
    script = (
        "#!/bin/sh\n"
        + "for a in \"$@\"; do printf '%s\\n' \"$a\" >> " + _sq(str(calls)) + "; done\n"
        + "printf '%s\\n' '----' >> " + _sq(str(calls)) + "\n"
        + "case \"$1\" in\n"
        + "  --version) " + _out("podman version 6.2.1") + " ;;\n"
        + "  info) exit 0 ;;\n"
        + "  image) exit 0 ;;\n"
        + "  run) " + run_body + " ;;\n"
        + "esac\n"
        + "exit 0\n"
    )
    path = fake / "podman"
    path.write_text(script, encoding="utf-8")
    os.chmod(path, 0o755)
    return fake, calls


def _read_calls(calls):
    if not calls.exists():
        return []
    result = []
    current = []
    for line in calls.read_text(encoding="utf-8").splitlines():
        if line == "----":
            result.append(current)
            current = []
        else:
            current.append(line)
    return result


def _policy(tmp_path):
    p = tmp_path / "p.txt"
    p.write_text("--read-only\n", encoding="utf-8")
    return p


CASES = [
    (
        _out("partial") + "; " + _err("Error: crun: cannot set swap limit")
        + "; printf '\\n' >&2; exit 126",
        "Error: crun: cannot set swap limit",
    ),
    (_out("out-line") + "; exit 3", "out-line"),
    ("exit 3", "podman exited 3"),
    (_out("not json") + "; exit 0", "probe printed no JSON"),
    (_out("[1, 2]") + "; exit 0", "probe printed no JSON"),
]


@pytest.mark.parametrize("run_body, expected", CASES)
def test_run_result_errors(tmp_path, monkeypatch, run_body, expected):
    fake, calls = _write_fake(tmp_path, run_body)
    monkeypatch.setenv("PATH", str(fake))
    p = _policy(tmp_path)
    run = kind_container_policy.asset_runner(p)
    with pytest.raises(kind_container_policy.AssetError) as excinfo:
        run("probe", [])
    assert str(excinfo.value) == expected


def test_run_times_out_and_removes_container(tmp_path, monkeypatch):
    fake, calls = _write_fake(tmp_path, "exec /bin/sleep 5")
    monkeypatch.setenv("PATH", str(fake))
    monkeypatch.setattr(kind_container_policy, "TIMEOUT_SECONDS", 1)
    p = _policy(tmp_path)
    run = kind_container_policy.asset_runner(p)

    start = time.monotonic()
    with pytest.raises(kind_container_policy.AssetError) as excinfo:
        run("probe", [])
    elapsed = time.monotonic() - start

    assert str(excinfo.value) == "timed out after 1 seconds"
    assert elapsed < 4

    recorded = _read_calls(calls)
    assert len(recorded) >= 2
    run_call = recorded[-2]
    assert run_call and run_call[0] == "run"
    assert "--name" in run_call
    name = run_call[run_call.index("--name") + 1]
    assert recorded[-1] == ["rm", "--force", name]

    roots = [
        a[len("--volume="):a.index("/bundle:")]
        for a in run_call
        if a.startswith("--volume=") and "/bundle:" in a
    ]
    assert len(roots) == 1
    assert not Path(roots[0]).exists()