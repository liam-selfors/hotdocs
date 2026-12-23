# hotdocs-criterion: sha256:f25d81bf93a00964ab2a3313e8f4e7f8f208928d64b7602ae58619c6d3f9022a
import dataclasses
import json

import pytest

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclasses.dataclass
class FakeTestAuthoringResult:
    component_id: str
    criterion_id: str
    model: str
    seed: int
    prompt_version: str
    cache_hit: bool
    file: object
    model_call_error: object
    repair_attempts: int
    probe_findings: list


FIXED_BUNDLE = {
    "component_id": "comp-foo",
    "criterion_id": "AC-FOO-001",
    "covers": "R-FOO-001",
    "criterion_text": "Given x When y Then z",
    "requirement_text": "R-FOO-001 MUST do z.",
    "interface": "foo() -> None",
    "glossary": "",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def _plant_assembler(root):
    base = root / "gen" / "spec-bundle-assembler"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    raise PreconditionFailure('not used in this test')\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(" + repr(FIXED_BUNDLE) + ")\n"
    )
    (base / "spec_bundle_assembler.py").write_text(source, encoding="utf-8")


class Scenario:
    def __init__(self, tmp_path, monkeypatch):
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        self.count = 0
        self.calls = []
        self.model_call_error = None
        self.file = {"path": "p.py", "content": "x"}

        def stub(bundle, model, seed=0, *, repo_root=None, llm_backend=None):
            self.calls.append({"bundle": bundle, "model": model, "seed": seed,
                               "repo_root": repo_root})
            return FakeTestAuthoringResult(
                component_id="comp-foo",
                criterion_id="AC-FOO-001",
                model=model,
                seed=seed,
                prompt_version="v1",
                cache_hit=False,
                file=self.file,
                model_call_error=self.model_call_error,
                repair_attempts=0,
                probe_findings=[],
            )

        monkeypatch.setattr(test_author, "author_test", stub)

    def fresh_root(self):
        self.count += 1
        root = self.tmp_path / ("repo" + str(self.count))
        root.mkdir()
        _plant_assembler(root)
        self.monkeypatch.chdir(root)
        return root


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    return Scenario(tmp_path, monkeypatch)


def _valid_argv(root):
    return ["comp-foo", "AC-FOO-001", "--model", "m", "--repo-root", str(root)]


def test_text_output_success(scenario, capsys):
    root = scenario.fresh_root()
    capsys.readouterr()
    code = test_author.main(_valid_argv(root))
    out = capsys.readouterr()
    assert code == 0
    assert out.out == "AC-FOO-001: wrote p.py\n"
    assert len(scenario.calls) == 1
    assert scenario.calls[0]["seed"] == 0


def test_json_output_success(scenario, capsys):
    root = scenario.fresh_root()
    capsys.readouterr()
    code = test_author.main(_valid_argv(root) + ["--format=json"])
    out = capsys.readouterr()
    assert code == 0
    doc = json.loads(out.out)
    assert field(doc, "criterion_id") == "AC-FOO-001"


def test_model_call_error_output(scenario, capsys):
    scenario.model_call_error = {"category": "network", "message": "down"}
    scenario.file = None
    root = scenario.fresh_root()
    capsys.readouterr()
    code = test_author.main(_valid_argv(root))
    out = capsys.readouterr()
    assert code == 1
    assert out.out == "AC-FOO-001: model_call_error network: down\n"


@pytest.mark.parametrize(
    "extra, cause",
    [
        (None, "expected <component-id> and <criterion-id>"),
        (["--format=xml"], "--format must be json or text"),
        (["--seed=x"], "--seed must be an integer"),
        (["--bogus"], "unknown argument --bogus"),
        (["--model"], "--model requires a value"),
    ],
)
def test_usage_errors(scenario, capsys, extra, cause):
    root = scenario.fresh_root()
    if extra is None:
        argv = ["comp-foo"]
    else:
        argv = _valid_argv(root) + extra
    capsys.readouterr()
    code = test_author.main(argv)
    out = capsys.readouterr()
    assert code == 2
    assert out.out == ""
    assert out.err.startswith("usage error: " + cause)