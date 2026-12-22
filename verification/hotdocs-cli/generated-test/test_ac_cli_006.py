# hotdocs-criterion: sha256:e823618422019b558e70b977dd5d14ca068191fbef586ad69ddff9c49d2127a1
import inspect
import json
from pathlib import Path

import pytest

import hotdocs_cli


LINT_DIR = ("gen", "spec-linter")
LINT_MODULE = "spec_linter"


def _write_fake(project, body_lines):
    """Write a fake spec-linter component under <project>/gen/spec-linter/."""
    d = Path(project).joinpath(*LINT_DIR)
    d.mkdir(parents=True, exist_ok=True)
    src = "\n".join(body_lines) + "\n"
    (d / (LINT_MODULE + ".py")).write_text(src, encoding="utf-8")
    return d / (LINT_MODULE + ".py")


def _fake_returning(project, code):
    log_path = str(Path(project) / "calls.log")
    lines = [
        "import json",
        "",
        "LOG_PATH = " + repr(log_path),
        "",
        "def main(argv=None):",
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(argv) + '\\n')",
        "    return " + repr(code),
    ]
    _write_fake(project, lines)
    return Path(log_path)


def _fake_raising_model_resolution(project):
    lines = [
        "class ModelResolutionError(Exception):",
        "    pass",
        "",
        "def main(argv=None):",
        "    raise ModelResolutionError(" + repr("model 'x' names no provider") + ")",
    ]
    _write_fake(project, lines)


def _fake_raising_value_error(project):
    lines = [
        "def main(argv=None):",
        "    raise ValueError(" + repr("boom") + ")",
    ]
    _write_fake(project, lines)


def _new_dir(tmp_path, name):
    d = tmp_path / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _log_line_count(log_path):
    if not log_path.is_file():
        return 0
    return len([ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()])


def test_routed_exit_codes_are_component_codes(tmp_path):
    tool_root = _new_dir(tmp_path, "tool_root")
    project_zero = _new_dir(tmp_path, "project_zero")
    project_seven = _new_dir(tmp_path, "project_seven")
    log_zero = _fake_returning(project_zero, 0)
    log_seven = _fake_returning(project_seven, 7)

    out = []
    code_zero = hotdocs_cli.run(
        ["lint"], tool_root=str(tool_root), cwd=str(project_zero), output_fn=out.append
    )
    code_seven = hotdocs_cli.run(
        ["lint"], tool_root=str(tool_root), cwd=str(project_seven), output_fn=out.append
    )

    assert code_zero == 0
    assert code_seven == 7
    # Each fake ran exactly once (its tokens are not asserted here).
    assert _log_line_count(log_zero) == 1
    assert _log_line_count(log_seven) == 1


def test_unknown_verb_version_and_missing_component(tmp_path):
    tool_root = _new_dir(tmp_path, "empty_tool_root")
    project = _new_dir(tmp_path, "project")

    out = []
    code_unknown = hotdocs_cli.run(
        ["frobnicate"], tool_root=str(tool_root), cwd=str(project), output_fn=out.append
    )
    code_version = hotdocs_cli.run(
        ["--version"], tool_root=str(tool_root), cwd=str(project), output_fn=out.append
    )
    code_missing = hotdocs_cli.run(
        ["lint"], tool_root=str(tool_root), cwd=str(project), output_fn=out.append
    )

    assert [code_unknown, code_version, code_missing] == [2, 0, 2]


def test_model_resolution_error_is_usage_error(tmp_path, capsys):
    tool_root = _new_dir(tmp_path, "tool_root")
    project = _new_dir(tmp_path, "project")
    _fake_raising_model_resolution(project)

    capsys.readouterr()
    out = []
    code = hotdocs_cli.run(
        ["lint"], tool_root=str(tool_root), cwd=str(project), output_fn=out.append
    )
    captured = capsys.readouterr()

    assert code == 2
    assert captured.err.splitlines() == ["usage error: model 'x' names no provider"]


def test_other_exception_propagates(tmp_path):
    tool_root = _new_dir(tmp_path, "tool_root")
    project = _new_dir(tmp_path, "project")
    _fake_raising_value_error(project)

    out = []
    with pytest.raises(ValueError) as excinfo:
        hotdocs_cli.run(
            ["lint"], tool_root=str(tool_root), cwd=str(project), output_fn=out.append
        )
    assert str(excinfo.value) == "boom"


def test_main_signature_and_version(capsys):
    params = list(inspect.signature(hotdocs_cli.main).parameters)
    assert params == ["argv"]

    capsys.readouterr()
    code = hotdocs_cli.main(["--version"])
    captured = capsys.readouterr()

    assert code == 0
    lines = captured.out.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("hotdocs ")