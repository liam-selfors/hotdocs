# hotdocs-criterion: sha256:5ad66c34a4e0e45454314176454190fc113f20d0e3e4f66246b852f895b143b7
import json

import pytest

import test_author


BUNDLE = {
    "component_id": "comp-foo",
    "criterion_id": "AC-FOO-001",
    "covers": "R-FOO-001",
    "criterion_text": "Given x When y Then z",
    "requirement_text": "R-FOO-001 MUST do z.",
    "interface": "",
    "glossary": "",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def make_root(base, name, monkeypatch):
    root = base / name
    stand_in_dir = root / "gen" / "spec-bundle-assembler"
    stand_in_dir.mkdir(parents=True)
    src = (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return " + repr(BUNDLE) + "\n"
    )
    (stand_in_dir / "spec_bundle_assembler.py").write_text(src, encoding="utf-8")
    monkeypatch.chdir(root)
    return root


def make_stub(calls, model_call_error):
    def stub(bundle, model, seed=0, *args, **kwargs):
        calls.append({"model": model, "seed": seed})
        return test_author.TestAuthoringResult(
            component_id="comp-foo",
            criterion_id="AC-FOO-001",
            model=model,
            seed=seed,
            prompt_version="v1",
            cache_hit=False,
            file={"path": "p.py", "content": "x"},
            model_call_error=model_call_error,
            repair_attempts=0,
            probe_findings=[],
        )

    return stub


def valid_argv(root):
    return ["comp-foo", "AC-FOO-001", "--model", "m", "--repo-root", str(root)]


def test_text_output_success(tmp_path, monkeypatch, capsys):
    root = make_root(tmp_path, "text", monkeypatch)
    calls = []
    monkeypatch.setattr(test_author, "author_test", make_stub(calls, None))
    capsys.readouterr()

    code = test_author.main(valid_argv(root))
    out = capsys.readouterr()

    assert code == 0
    assert out.out == "AC-FOO-001: wrote p.py\n"
    assert len(calls) == 1
    assert calls[0]["seed"] == 0


def test_json_output_success(tmp_path, monkeypatch, capsys):
    root = make_root(tmp_path, "json", monkeypatch)
    calls = []
    monkeypatch.setattr(test_author, "author_test", make_stub(calls, None))
    capsys.readouterr()

    code = test_author.main(valid_argv(root) + ["--format=json"])
    out = capsys.readouterr()

    assert code == 0
    doc = json.loads(out.out)
    assert doc["criterion_id"] == "AC-FOO-001"


def test_model_call_error(tmp_path, monkeypatch, capsys):
    root = make_root(tmp_path, "error", monkeypatch)
    calls = []
    monkeypatch.setattr(
        test_author,
        "author_test",
        make_stub(calls, {"category": "network", "message": "down"}),
    )
    capsys.readouterr()

    code = test_author.main(valid_argv(root))
    out = capsys.readouterr()

    assert code == 1
    assert out.out == "AC-FOO-001: model_call_error network: down\n"


@pytest.mark.parametrize(
    "case, cause",
    [
        ("only-component", "expected <component-id> and <criterion-id>"),
        ("--format=xml", "--format must be json or text"),
        ("--seed=x", "--seed must be an integer"),
        ("--bogus", "unknown argument --bogus"),
        ("--model", "--model requires a value"),
    ],
)
def test_usage_errors(tmp_path, monkeypatch, capsys, case, cause):
    root = make_root(tmp_path, "usage", monkeypatch)
    calls = []
    monkeypatch.setattr(test_author, "author_test", make_stub(calls, None))
    capsys.readouterr()

    if case == "only-component":
        argv = ["comp-foo"]
    else:
        argv = valid_argv(root) + [case]

    code = test_author.main(argv)
    out = capsys.readouterr()

    assert code == 2
    assert out.out == ""
    assert out.err.startswith("usage error: " + cause)