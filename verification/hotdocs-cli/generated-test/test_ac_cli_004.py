# hotdocs-criterion: sha256:1c45efc1f7f67d4c46a4982d01c02876d32fe9a3d856b7f0a9981ece51c383a8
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


def _make_dirs(tmp_path, name):
    project = tmp_path / (name + "-project")
    tool_root = tmp_path / (name + "-tool")
    project.mkdir()
    tool_root.mkdir()
    return project, tool_root


def _write_version_pyproject(tool_root):
    (tool_root / "pyproject.toml").write_text(
        "[project]\n" + "name = " + '"hotdocs"' + "\n" + "version = " + '"9.8.7a1"' + "\n",
        encoding="utf-8",
    )


def _call(capsys, argv, tool_root, project):
    out = []

    def output_fn(*args, **kwargs):
        out.append(" ".join(str(a) for a in args))

    capsys.readouterr()
    code = hotdocs_cli.run(
        argv,
        tool_root=tool_root,
        output_fn=output_fn,
        env=dict(os.environ),
        cwd=str(project),
    )
    captured = capsys.readouterr()
    normal = "\n".join(out) + "\n" + captured.out
    return code, normal, captured.err


def _assert_verb_list(text):
    lines = text.splitlines()
    for verb, summary in VERBS:
        assert verb in text, verb
        assert summary in text, summary
        assert any(verb in line and summary in line for line in lines), (verb, summary)


@pytest.mark.parametrize("argv", [[], ["--help"], ["-h"], ["help"]])
def test_help_prints_version_and_verbs(tmp_path, capsys, argv):
    project, tool_root = _make_dirs(tmp_path, "help")
    _write_version_pyproject(tool_root)
    code, normal, err = _call(capsys, argv, tool_root, project)
    assert code == 0
    assert "hotdocs 9.8.7a1" in normal
    _assert_verb_list(normal)


def test_version_prints_version(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "version")
    _write_version_pyproject(tool_root)
    code, normal, err = _call(capsys, ["--version"], tool_root, project)
    assert code == 0
    assert "hotdocs 9.8.7a1" in normal


@pytest.mark.parametrize("content", [None, "not toml [", "[tool.x]\n"])
def test_version_unknown(tmp_path, capsys, content):
    project, tool_root = _make_dirs(tmp_path, "unknown")
    if content is not None:
        (tool_root / "pyproject.toml").write_text(content, encoding="utf-8")
    code, normal, err = _call(capsys, ["--version"], tool_root, project)
    assert code == 0
    assert "hotdocs unknown" in normal


def test_unknown_verb(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "frob")
    code, normal, err = _call(capsys, ["frobnicate"], tool_root, project)
    assert code == 2
    assert "unknown verb: frobnicate" in err
    _assert_verb_list(err)


def test_lint_component_missing_under_both_roots(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "missing")
    code, normal, err = _call(capsys, ["lint"], tool_root, project)
    assert code == 2
    assert "gen/spec-linter/spec_linter.py" in (normal + "\n" + err)


def test_lint_component_without_main(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path, "nomain")
    base = project / "gen" / "spec-linter"
    base.mkdir(parents=True)
    (base / "spec_linter.py").write_text("X = 1\n", encoding="utf-8")
    code, normal, err = _call(capsys, ["lint"], tool_root, project)
    assert code == 2