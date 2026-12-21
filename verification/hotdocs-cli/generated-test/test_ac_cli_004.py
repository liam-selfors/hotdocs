# hotdocs-criterion: sha256:788324690a7ebf9e06951c562d023e7827351ade74c988be3d85cb9f059abb73
import os
from pathlib import Path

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


class Collector:
    def __init__(self):
        self.parts = []

    def __call__(self, *args, **kwargs):
        sep = kwargs.get("sep", " ")
        end = kwargs.get("end", "\n")
        self.parts.append(sep.join(str(a) for a in args) + (end if end is not None else "\n"))

    def text(self):
        return "".join(self.parts)


def _invoke(capsys, argv, tool_root, project):
    out = Collector()
    capsys.readouterr()
    code = hotdocs_cli.run(
        argv,
        tool_root=tool_root,
        output_fn=out,
        env=dict(os.environ),
        cwd=str(project),
    )
    captured = capsys.readouterr()
    stdout_text = out.text() + captured.out
    return code, stdout_text, captured.err


def _make_dirs(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    return project, tool_root


def _line_with(text, verb, summary):
    for line in text.splitlines():
        if verb in line and summary in line:
            return True
    return False


@pytest.mark.parametrize("argv", [[], ["--help"], ["-h"], ["help"]])
def test_help_prints_version_and_every_verb(tmp_path, capsys, argv):
    project, tool_root = _make_dirs(tmp_path)
    (tool_root / "pyproject.toml").write_text(PYPROJECT)

    code, out, err = _invoke(capsys, argv, str(tool_root), project)

    assert code == 0
    assert "hotdocs 9.8.7a1" in out
    for verb, summary in VERBS:
        assert _line_with(out, verb, summary), (verb, summary, out)


def test_version_prints_tool_version(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path)
    (tool_root / "pyproject.toml").write_text(PYPROJECT)

    code, out, err = _invoke(capsys, ["--version"], str(tool_root), project)

    assert code == 0
    assert "hotdocs 9.8.7a1" in out


@pytest.mark.parametrize("content", [None, "not toml [", "[tool.x]\nname = \"x\"\n"])
def test_version_unknown_when_unreadable(tmp_path, capsys, content):
    project, tool_root = _make_dirs(tmp_path)
    if content is not None:
        (tool_root / "pyproject.toml").write_text(content)

    code, out, err = _invoke(capsys, ["--version"], str(tool_root), project)

    assert code == 0
    assert "hotdocs unknown" in out


def test_unknown_verb_returns_2_with_verb_list(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path)
    (tool_root / "pyproject.toml").write_text(PYPROJECT)

    code, out, err = _invoke(capsys, ["frobnicate"], str(tool_root), project)

    assert code == 2
    assert "unknown verb: frobnicate" in err
    for verb, summary in VERBS:
        assert _line_with(err, verb, summary), (verb, summary, err)


def test_lint_missing_component_names_tool_root_path(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path)

    code, out, err = _invoke(capsys, ["lint"], str(tool_root), project)

    assert code == 2
    combined = (out + err).replace("\\", "/")
    assert "gen/spec-linter/spec_linter.py" in combined


def test_lint_component_without_main_returns_2(tmp_path, capsys):
    project, tool_root = _make_dirs(tmp_path)
    comp_dir = project / "gen" / "spec-linter"
    comp_dir.mkdir(parents=True)
    log_path = project / "calls.log"
    source = (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def not_main(argv):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )
    (comp_dir / "spec_linter.py").write_text(source)

    code, out, err = _invoke(capsys, ["lint"], str(tool_root), project)

    assert code == 2
    assert not Path(log_path).exists()