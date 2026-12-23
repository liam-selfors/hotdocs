# hotdocs-criterion: sha256:e2abc3109d30572b95438f7ed4e4bc50a3ebfa3b58837be919ef56550f7246bb
import os
from pathlib import Path

import test_author


def _plant_assembler(repo_root, message):
    base = Path(repo_root) / "gen" / "spec-bundle-assembler"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    raise Exception(" + repr(message) + ")\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise Exception(" + repr(message) + ")\n"
    )
    (base / "spec_bundle_assembler.py").write_text(source, encoding="utf-8")


def test_ac_author_034_unbuildable_bundle_exits_1_with_one_stderr_line(
    tmp_path, monkeypatch, capsys
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    _plant_assembler(repo_root, "unknown component id: comp-a")

    calls = []

    def stub(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("author_test must not be called")

    monkeypatch.setattr(test_author, "author_test", stub)

    # Clear anything captured during setup.
    capsys.readouterr()

    code = test_author.main(
        ["comp-a", "AC-A-001", "--model=m", "--repo-root=" + str(repo_root)]
    )

    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert captured.err == (
        "AC-A-001: cannot build its bundle: unknown component id: comp-a\n"
    )
    assert calls == []

    verification = repo_root / "verification"
    written = []
    if verification.exists():
        for dirpath, _dirnames, filenames in os.walk(verification):
            for name in filenames:
                written.append(os.path.join(dirpath, name))
    assert written == []