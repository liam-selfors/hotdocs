# hotdocs-criterion: sha256:e823618422019b558e70b977dd5d14ca068191fbef586ad69ddff9c49d2127a1
import inspect
import os

import pytest

import hotdocs_cli


def write_fake(project, body_lines):
    """Write a fake spec-linter component at <project>/gen/spec-linter/spec_linter.py."""
    d = project / "gen" / "spec-linter"
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(log_path) + "\n"
        "\n"
        "\n"
        "def _log(argv):\n"
        "    with open(LOG_PATH, 'a') as fh:\n"
        "        fh.write(json.dumps(argv) + '\\n')\n"
        "\n"
        "\n"
    )
    source += "\n".join(body_lines) + "\n"
    (d / "spec_linter.py").write_text(source)
    return project


def returning_fake(project, code):
    return write_fake(
        project,
        [
            "def main(argv):",
            "    _log(argv)",
            "    return " + repr(code),
        ],
    )


def make_dir(tmp_path, name):
    p = tmp_path / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def test_routed_verb_returns_component_code(tmp_path):
    tool_root = make_dir(tmp_path, "empty_tool_root")

    project_zero = returning_fake(make_dir(tmp_path, "project_zero"), 0)
    project_seven = returning_fake(make_dir(tmp_path, "project_seven"), 7)

    code_zero = hotdocs_cli.run(["lint"], cwd=str(project_zero), tool_root=str(tool_root))
    code_seven = hotdocs_cli.run(["lint"], cwd=str(project_seven), tool_root=str(tool_root))

    assert code_zero == 0
    assert code_seven == 7
    # The fakes ran.
    assert (project_zero / "calls.log").is_file()
    assert (project_seven / "calls.log").is_file()


def test_unknown_verb_version_and_missing_component(tmp_path):
    tool_root = make_dir(tmp_path, "empty_tool_root")
    project = make_dir(tmp_path, "project")

    unknown = hotdocs_cli.run(["frobnicate"], cwd=str(project), tool_root=str(tool_root))
    version = hotdocs_cli.run(["--version"], cwd=str(project), tool_root=str(tool_root))
    missing = hotdocs_cli.run(["lint"], cwd=str(project), tool_root=str(tool_root))

    assert (unknown, version, missing) == (2, 0, 2)


def test_model_resolution_error_matched_by_class_name(tmp_path, capsys):
    tool_root = make_dir(tmp_path, "empty_tool_root")
    project = write_fake(
        make_dir(tmp_path, "project"),
        [
            "class ModelResolutionError(Exception):",
            "    pass",
            "",
            "",
            "def main(argv):",
            "    _log(argv)",
            "    raise ModelResolutionError(" + repr("model 'x' names no provider") + ")",
        ],
    )

    capsys.readouterr()
    code = hotdocs_cli.run(["lint"], cwd=str(project), tool_root=str(tool_root))
    captured = capsys.readouterr()

    assert code == 2
    assert captured.err.splitlines() == ["usage error: model 'x' names no provider"]
    assert (project / "calls.log").is_file()


def test_other_exception_propagates(tmp_path):
    tool_root = make_dir(tmp_path, "empty_tool_root")
    project = write_fake(
        make_dir(tmp_path, "project"),
        [
            "def main(argv):",
            "    _log(argv)",
            "    raise ValueError(" + repr("boom") + ")",
        ],
    )

    with pytest.raises(ValueError) as excinfo:
        hotdocs_cli.run(["lint"], cwd=str(project), tool_root=str(tool_root))
    assert "boom" in str(excinfo.value)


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