# hotdocs-criterion: sha256:6a2c3ddfc0d73a7b58ba1eec687aa2b500e532b97d26e2356039470231fb24f8
from pathlib import Path

import kind_container_policy


POLICY_LINES = [
    "# hotdocs sandbox policy",
    "--network=none",
    "--read-only",
    "--cap-drop=all",
    "--security-opt=no-new-privileges",
    "--memory=512m",
    "--memory-swap=512m",
    "--pids-limit=64",
    "--cpus=1",
    "--ulimit=nofile=256:256",
]

SPACED_LINES = [
    "",
    "  # note",
    "  --cpus=1.5  ",
    "",
    "--read-only",
]

BAD_LINES = [
    "--network=host",
    "--privileged",
    "--memory=512M",
    "--pids-limit=0",
    "--ulimit=nproc=64:64",
    "--volume=/:/host",
    "# --tmpfs=/x",
    "--memory=1g",
    "--memory=2g",
    "--ulimit=nofile=1:2",
    "--ulimit=nofile=3:4",
    "--cpus=1.",
    "--pids-limit=007",
    "  --env=X=1",
]

BAD_EXPECTED = [
    "line 1: option not allowed: --network=host",
    "line 2: option not allowed: --privileged",
    "line 3: option not allowed: --memory=512M",
    "line 4: option not allowed: --pids-limit=0",
    "line 5: option not allowed: --ulimit=nproc=64:64",
    "line 6: option not allowed: --volume=/:/host",
    "line 9: duplicate --memory",
    "line 11: duplicate --ulimit=nofile",
    "line 12: option not allowed: --cpus=1.",
    "line 14: option not allowed: --env=X=1",
]


def _write_lines(path: Path, lines):
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def test_ac_kcp_002_layout_errors(tmp_path):
    policy = _write_lines(tmp_path / "policy.txt", POLICY_LINES)
    spaced = _write_lines(tmp_path / "spaced.txt", SPACED_LINES)
    bad = _write_lines(tmp_path / "bad.txt", BAD_LINES)
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    raw = tmp_path / "bytes.txt"
    raw.write_bytes(b"--network=none\n\xff\n")

    assert list(kind_container_policy.layout_errors(policy)) == []
    assert list(kind_container_policy.layout_errors(spaced)) == []
    assert list(kind_container_policy.layout_errors(empty)) == []
    assert list(kind_container_policy.layout_errors(raw)) == ["parse error: not UTF-8"]
    assert list(kind_container_policy.layout_errors(bad)) == BAD_EXPECTED