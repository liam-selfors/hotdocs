# hotdocs-criterion: sha256:4f84b58c2cc16c6e5077d931d1ea4368e1ca7bf687be2a6890082d1013551c0b
import test_author


def _plant_assembler(repo_root, log_path):
    base = repo_root / "gen" / "spec-bundle-assembler"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(component_id) + ' ' + str(criterion_id) + '\\n')\n"
        "    raise Exception(" + repr("unknown component id: comp-a") + ")\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    raise Exception(" + repr("unknown component id: comp-a") + ")\n"
        "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    raise Exception(" + repr("unknown component id: comp-a") + ")\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
    )
    (base / "spec_bundle_assembler.py").write_text(source, encoding="utf-8")


def test_assemble_criterion_failure_reports_and_returns_1(tmp_path, monkeypatch, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    assembler_log = logs / "assembler_calls.log"
    stub_log = logs / "stub_calls.log"

    _plant_assembler(repo_root, assembler_log)
    monkeypatch.chdir(repo_root)

    def stub(*args, **kwargs):
        with open(stub_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        raise AssertionError("author_test stub must not be called")

    monkeypatch.setattr(test_author, "author_test", stub)

    code = test_author.main(
        ["comp-a", "AC-A-001", "--model=m", "--repo-root=" + str(repo_root)]
    )

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err == "AC-A-001: cannot build its bundle: unknown component id: comp-a\n"

    # The planted stand-in was the one that raised.
    assert assembler_log.is_file()
    assert assembler_log.read_text(encoding="utf-8").splitlines() == ["comp-a AC-A-001"]

    # The author_test stub was never called.
    assert not stub_log.exists()

    # Nothing written under verification/.
    verification = repo_root / "verification"
    assert not verification.exists() or not any(
        p.is_file() for p in verification.rglob("*")
    )