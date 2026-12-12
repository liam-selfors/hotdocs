# hotdocs-criterion: sha256:fe1d7578a00ad1d4b82c79244d61a827a5d8224b1ee46202863563faab28ecb7
import json

import secret_scanner


def write_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_secret_019_proposed_allowlist_validates_against_schema(tmp_path, asset_runner, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    planted = "AKIAABCD" + "EFGHIJKLMNOP"
    empty_tree = "4b825dc642cb6eb9a060" + "e54bf8d69288fbee4904"
    committed = "AKIAZZZZ" + "YYYYXXXXWWWW"

    write_file(repo_root / "verification" / "foo" / "t.py", "K = " + repr(planted) + "\n")
    write_file(repo_root / "gen" / "foo" / "g.py", "EMPTY = " + repr(empty_tree) + "\n")
    write_file(repo_root / "gen" / "foo" / "c.py", "C = " + repr(committed) + "\n")

    run = asset_runner("schemas/allowlist.schema.json")

    capsys.readouterr()
    secret_scanner.main(["propose", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out

    parsed = json.loads(out)
    allowlist = field(parsed, "allowlist")

    assert run("validate", [allowlist]) == []

    entries = field(allowlist, "entries")
    assert len(entries) == 2
    reasons = sorted(field(entry, "reason") for entry in entries)
    assert reasons == ["planted-fixture", "public-constant"]