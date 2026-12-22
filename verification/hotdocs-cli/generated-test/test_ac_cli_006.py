# hotdocs-criterion: sha256:4360dc4d7833a502f83366bdf7b81fb1c4b9a7094deb0e446514846a42330563
"""AC-CLI-006: main(argv) returns run(argv); run implements interface/cli.md.

Covers: R-CLI-006
"""

import inspect
from pathlib import Path

import pytest

import hotdocs_cli


LINT_DIR = ("gen", "spec-linter")
LINT_MODULE = "spec_linter"


def _write_lint_fake(project, body_lines):
    """Write a fake lint component at <project>/gen/spec-linter/spec_linter.py.

    body_lines are the statements of main's body after logging, each
    already a complete line of source (without indentation).
    """
    project = Path(project)
    comp_dir = project.joinpath(*LINT_DIR)
    comp_dir.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(log_path) + "\n"
        "\n"
        "\n"
        "class ModelResolutionError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(argv) + '\\n')\n"
    )
    for line in body_lines:
        source += "    " + line + "\n"
    path = comp_dir / (LINT_MODULE + ".py")
    path.write_text(source, encoding="utf-8")
    return path


def _make_dir(base, name):
    path = Path(base) / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_routed_lint_returns_component_exit_codes(tmp_path):
    tool_root = _make_dir(tmp_path, "tool-root")

    project_zero = _make_dir(tmp_path, "project-zero")
    _write_lint_fake(project_zero, ["return 0"])
    project_seven = _make_dir(tmp_path, "project-seven")
    _write_lint_fake(project_seven, ["return 7"])

    code_zero = hotdocs_cli.run(
        ["lint"], cwd=str(project_zero), tool_root=str(tool_root),
        output_fn=lambda *a, **k: None,
    )
    code_seven = hotdocs_cli.run(
        ["lint"], cwd=str(project_seven), tool_root=str(tool_root),
        output_fn=lambda *a, **k: None,
    )

    assert code_zero == 0
    assert code_seven == 7


def test_unknown_verb_version_and_missing_component(tmp_path):
    tool_root = _make_dir(tmp_path, "tool-root")
    project = _make_dir(tmp_path, "project")
    printed = []

    def output_fn(*args, **kwargs):
        printed.append(" ".join(str(a) for a in args))

    unknown = hotdocs_cli.run(
        ["frobnicate"], cwd=str(project), tool_root=str(tool_root),
        output_fn=output_fn,
    )
    version = hotdocs_cli.run(
        ["--version"], cwd=str(project), tool_root=str(tool_root),
        output_fn=output_fn,
    )
    # "impact" has no fake in the project nor in the empty tool root.
    missing = hotdocs_cli.run(
        ["impact"], cwd=str(project), tool_root=str(tool_root),
        output_fn=output_fn,
    )

    assert (unknown, version, missing) == (2, 0, 2)


def test_model_resolution_error_by_class_name_is_usage_error(tmp_path, capsys):
    tool_root = _make_dir(tmp_path, "tool-root")
    project = _make_dir(tmp_path, "project")
    message = "model 'x' names no provider"
    _write_lint_fake(project, ["raise ModelResolutionError(" + repr(message) + ")"])

    capsys.readouterr()
    code = hotdocs_cli.run(
        ["lint"], cwd=str(project), tool_root=str(tool_root),
        output_fn=lambda *a, **k: None,
    )
    captured = capsys.readouterr()

    assert code == 2
    assert captured.err.splitlines() == ["usage error: " + message]


def test_other_exception_propagates(tmp_path):
    tool_root = _make_dir(tmp_path, "tool-root")
    project = _make_dir(tmp_path, "project")
    _write_lint_fake(project, ["raise ValueError(" + repr("boom") + ")"])

    with pytest.raises(ValueError, match="boom"):
        hotdocs_cli.run(
            ["lint"], cwd=str(project), tool_root=str(tool_root),
            output_fn=lambda *a, **k: None,
        )


def test_main_signature_and_version(capsys):
    params = list(inspect.signature(hotdocs_cli.main).parameters)
    assert params == ["argv"]

    capsys.readouterr()
    code = hotdocs_cli.main(["--version"])
    captured = capsys.readouterr()

    lines = captured.out.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("hotdocs ")
    assert code == 0