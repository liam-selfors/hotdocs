# hotdocs-criterion: sha256:119f94441c4ae547c03448a9b9d0c71ba88942904697f3b2714e471f140ba244
import json
from pathlib import Path

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(repo_root, rel, text):
    path = Path(repo_root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_ac_secret_019_propose_output_validates_against_allowlist_schema(
    tmp_path, asset_runner, capsys
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    planted = "AKIAABCD" + "EFGHIJKLMNOP"
    empty_tree = "4b825dc642cb6eb9a060" + "e54bf8d69288fbee4904"
    real_looking = "AKIAZZZZ" + "YYYYXXXXWWWW"

    _write(repo_root, "verification/foo/t.py", "K = " + '"' + planted + '"' + "\n")
    _write(repo_root, "gen/foo/g.py", "EMPTY = " + '"' + empty_tree + '"' + "\n")
    _write(repo_root, "gen/foo/c.py", "C = " + '"' + real_looking + '"' + "\n")

    run = asset_runner("schemas/allowlist.schema.json")

    capsys.readouterr()
    code = secret_scanner.main(["propose", "--repo-root=" + str(repo_root)])
    assert isinstance(code, int)
    out = capsys.readouterr().out

    proposal = json.loads(out)
    allowlist = field(proposal, "allowlist")

    assert run("validate", [allowlist]) == []

    entries = field(allowlist, "entries")
    assert len(entries) == 2
    reasons = sorted(field(entry, "reason") for entry in entries)
    assert reasons == ["planted-fixture", "public-constant"]