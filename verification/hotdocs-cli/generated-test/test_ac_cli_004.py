# hotdocs-criterion: sha256:53fb059d9e9bb8ada8b907283b99682a3a06a3c97c7b99866fb29c9afe2fa333
"""AC-CLI-004: help, version, unknown verbs and missing components (R-CLI-004)."""

import os

import pytest

import hotdocs_cli


VERBS = [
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


def _make_tool_root(path, pyproject_text=None):
    path.mkdir(parents=True, exist_ok=True)
    if pyproject_text is not None:
        (path / "pyproject.toml").write_text(pyproject_text, encoding="utf-8")
    return path


def _make_project(path):
    path.mkdir(parents=True, exist_ok=True)
    return path


def _call(capsys, argv, tool_root, project):
    capsys.readouterr()
    captured = []

    def output_fn(*args, **kwargs):
        sep = kwargs.get("sep", " ")
        end = kwargs.get("end", "\n")
        captured.append(sep.join(str(a) for a in args) + (end if end is not None else "\n"))

    def input_fn(*args, **kwargs):
        return ""

    code = hotdocs_cli.run(
        argv,
        tool_root=str(tool_root),
        input_fn=input_fn,
        output_fn=output_fn,
        env=dict(os.environ),
        cwd=str(project),
    )
    std = capsys.readouterr()
    out = "".join(captured) + std.out
    return code, out, std.err


def _assert_verb_list(text):
    lines = text.splitlines()
    for words, summary in VERBS:
        assert any(words in line and summary in line for line in lines), (
            "verb " + repr(words) + " with summary " + repr(summary)
            + " not listed in:\n" + text
        )


@pytest.mark.parametrize("argv", [[], ["--help"], ["-h"], ["help"]])
def test_help_prints_version_and_every_verb(tmp_path, capsys, argv):
    project = _make_project(tmp_path / "project")
    tool_root = _make_tool_root(tmp_path / "tool", PYPROJECT)
    code, out, err = _call(capsys, argv, tool_root, project)
    assert code == 0, (out, err)
    assert "hotdocs 9.8.7a1" in out, out
    _assert_verb_list(out)


def test_version_prints_tool_version(tmp_path, capsys):
    project = _make_project(tmp_path / "project")
    tool_root = _make_tool_root(tmp_path / "tool", PYPROJECT)
    code, out, err = _call(capsys, ["--version"], tool_root, project)
    assert code == 0, (out, err)
    assert "hotdocs 9.8.7a1" in out, out


@pytest.mark.parametrize(
    "pyproject_text",
    [None, "not toml [", "[tool.x]\n"],
    ids=["absent", "invalid-toml", "no-project-table"],
)
def test_version_unknown_when_unreadable(tmp_path, capsys, pyproject_text):
    project = _make_project(tmp_path / "project")
    tool_root = _make_tool_root(tmp_path / "tool", pyproject_text)
    code, out, err = _call(capsys, ["--version"], tool_root, project)
    assert code == 0, (out, err)
    assert "hotdocs unknown" in out, out


def test_unknown_verb(tmp_path, capsys):
    project = _make_project(tmp_path / "project")
    tool_root = _make_tool_root(tmp_path / "tool", PYPROJECT)
    code, out, err = _call(capsys, ["frobnicate"], tool_root, project)
    assert code == 2, (out, err)
    assert "unknown verb: frobnicate" in err, err
    _assert_verb_list(err)


def test_lint_missing_under_both_roots(tmp_path, capsys):
    project = _make_project(tmp_path / "project")
    tool_root = _make_tool_root(tmp_path / "tool")
    code, out, err = _call(capsys, ["lint"], tool_root, project)
    assert code == 2, (out, err)
    combined = (out + err).replace(os.sep, "/")
    assert "gen/spec-linter/spec_linter.py" in combined, combined


def test_lint_module_without_main(tmp_path, capsys):
    project = _make_project(tmp_path / "project")
    fake_dir = project / "gen" / "spec-linter"
    fake_dir.mkdir(parents=True)
    (fake_dir / "spec_linter.py").write_text("X = " + repr(1) + "\n", encoding="utf-8")
    tool_root = _make_tool_root(tmp_path / "tool")
    code, out, err = _call(capsys, ["lint"], tool_root, project)
    assert code == 2, (out, err)