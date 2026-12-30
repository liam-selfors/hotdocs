# hotdocs-criterion: sha256:788324690a7ebf9e06951c562d023e7827351ade74c988be3d85cb9f059abb73
import pytest

import hotdocs_cli


VERB_TABLE = [
    ("lint", "validate the spec corpus"),
    ("impact", "blast radius of a change"),
    ("assemble", "build a component's spec bundle"),
    ("compile-criteria", "compile the compiled criteria"),
    ("author-test", "write one criterion's test"),
    ("verify-component", "verify one component"),
    ("generate", "generate and verify a component"),
    ("verify", "is everything ready"),
    ("track feedback", "last failing requirements"),
    ("track ui build", "build the readiness page"),
    ("provenance check", "is provenance a hit"),
    ("provenance write", "write a provenance manifest"),
    ("license-scan", "license scan one component"),
    ("secret-scan", "scan for secrets"),
    ("review-packet build", "build a review packet"),
    ("decision-drift", "decisions out of step with specs"),
    ("decision-impact", "what a decision touches"),
    ("docs-site build", "render the docs site"),
    ("corpus-graph build", "build the corpus graph"),
    ("assist", "review a spec change"),
    ("spec check", "check criteria from their test authors' view"),
    ("decision new", "draft the next decision record"),
    ("decision ratify", "ratify a decision record"),
    ("decision record-commit", "record the commit that landed a decision"),
    ("component new", "lay out a new component"),
    ("kind new", "scaffold a new asset kind"),
    ("capability new", "lay out a new capability"),
    ("upstream sync", "write upstream shims and build the environment"),
    ("init", "set up a new project"),
]

PYPROJECT = '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n'


def make_dir(tmp_path, name):
    d = tmp_path / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def make_tool_root(tmp_path, name, content):
    root = make_dir(tmp_path, name)
    if content is not None:
        (root / "pyproject.toml").write_bytes(content.encode("utf-8"))
    return root


class Collector:
    def __init__(self):
        self.lines = []

    def __call__(self, *args, **kwargs):
        sep = kwargs.get("sep", " ")
        if sep is None:
            sep = " "
        self.lines.append(sep.join(str(a) for a in args))

    def text(self):
        return "\n".join(self.lines)


def call(capsys, argv, **kwargs):
    capsys.readouterr()
    out = Collector()
    code = hotdocs_cli.run(argv, output_fn=out, **kwargs)
    captured = capsys.readouterr()
    stdout = out.text() + "\n" + captured.out
    return code, stdout, captured.err


def assert_verb_list(text):
    lines = text.splitlines()
    for verb, summary in VERB_TABLE:
        assert verb in text, "verb missing: " + repr(verb)
        assert summary in text, "summary missing: " + repr(summary)
        assert any(verb in line and summary in line for line in lines), (
            "no line holds verb " + repr(verb) + " with its summary " + repr(summary)
        )


@pytest.mark.parametrize("argv", [[], ["--help"], ["-h"], ["help"]])
def test_help_prints_version_and_verbs(tmp_path, capsys, argv):
    project = make_dir(tmp_path, "project")
    tool_root = make_tool_root(tmp_path, "tool", PYPROJECT)
    code, out, err = call(capsys, list(argv), tool_root=str(tool_root), cwd=str(project))
    assert code == 0
    assert "hotdocs 9.8.7a1" in out
    assert_verb_list(out)
    assert "init" in out


def test_version_prints_version(tmp_path, capsys):
    project = make_dir(tmp_path, "project")
    tool_root = make_tool_root(tmp_path, "tool", PYPROJECT)
    code, out, err = call(capsys, ["--version"], tool_root=str(tool_root), cwd=str(project))
    assert code == 0
    assert "hotdocs 9.8.7a1" in out


@pytest.mark.parametrize(
    "content",
    [None, "not toml [", "[tool.x]\n"],
    ids=["no-pyproject", "invalid-toml", "only-tool-x"],
)
def test_version_unknown(tmp_path, capsys, content):
    project = make_dir(tmp_path, "project")
    tool_root = make_tool_root(tmp_path, "tool", content)
    code, out, err = call(capsys, ["--version"], tool_root=str(tool_root), cwd=str(project))
    assert code == 0
    assert "hotdocs unknown" in out


def test_unknown_verb(tmp_path, capsys):
    project = make_dir(tmp_path, "project")
    code, out, err = call(capsys, ["frobnicate"], cwd=str(project))
    assert code == 2
    assert "unknown verb: frobnicate" in err
    assert_verb_list(err)


def test_lint_missing_under_both_roots(tmp_path, capsys):
    project = make_dir(tmp_path, "project")
    tool_root = make_dir(tmp_path, "tool")
    code, out, err = call(capsys, ["lint"], tool_root=str(tool_root), cwd=str(project))
    assert code == 2
    combined = (out + "\n" + err).replace("\\", "/")
    assert "gen/spec-linter/spec_linter.py" in combined


def test_lint_fake_without_main(tmp_path, capsys):
    project = make_dir(tmp_path, "project")
    tool_root = make_dir(tmp_path, "tool")
    fake_dir = project / "gen" / "spec-linter"
    fake_dir.mkdir(parents=True)
    log_path = project / "calls.log"
    source = (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "VALUE = 1\n"
    )
    (fake_dir / "spec_linter.py").write_text(source, encoding="utf-8")
    code, out, err = call(capsys, ["lint"], tool_root=str(tool_root), cwd=str(project))
    assert code == 2
    assert not log_path.exists()