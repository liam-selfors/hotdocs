# hotdocs-criterion: sha256:648e9a12b57ffab8ab1e6eb3adc9b5091eada29727f76558c7cd044604018f63
import inspect
import os

import pytest

import hotdocs_cli


def _write_lint_fake(project, body_lines):
    d = os.path.join(str(project), "gen", "spec-linter")
    os.makedirs(d, exist_ok=True)
    log_path = os.path.join(str(project), "calls.log")
    src = (
        "import json\n"
        "\n"
        + "\n".join(body_lines[0])
        + "\n"
        "\n"
        "def main(argv):\n"
        "    with open(" + repr(log_path) + ", 'a') as fh:\n"
        "        fh.write(json.dumps(argv) + '\\n')\n"
        + "\n".join("    " + line for line in body_lines[1])
        + "\n"
    )
    with open(os.path.join(d, "spec_linter.py"), "w") as fh:
        fh.write(src)


def _project(tmp_path, name):
    p = tmp_path / name
    p.mkdir()
    return p


def _empty_tool_root(tmp_path):
    t = tmp_path / "empty-tool-root"
    t.mkdir(exist_ok=True)
    return t


def _sink():
    lines = []

    def out(*args, **kwargs):
        lines.append(" ".join(str(a) for a in args))

    return lines, out


def test_routed_codes_are_returned(tmp_path):
    tool_root = _empty_tool_root(tmp_path)
    codes = []
    for i, code in enumerate([0, 7]):
        project = _project(tmp_path, "project" + str(i))
        _write_lint_fake(project, ([], ["return " + repr(code)]))
        _, out = _sink()
        codes.append(
            hotdocs_cli.run(
                ["lint"], cwd=str(project), tool_root=str(tool_root), output_fn=out
            )
        )
    assert codes == [0, 7]


def test_unknown_version_and_missing_component(tmp_path):
    tool_root = _empty_tool_root(tmp_path)
    project = _project(tmp_path, "project")
    _, out = _sink()
    unknown = hotdocs_cli.run(
        ["frobnicate"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    version = hotdocs_cli.run(
        ["--version"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    missing = hotdocs_cli.run(
        ["impact"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    assert [unknown, version, missing] == [2, 0, 2]


def test_model_resolution_error_is_a_usage_error(tmp_path, capsys):
    tool_root = _empty_tool_root(tmp_path)
    project = _project(tmp_path, "project")
    _write_lint_fake(
        project,
        (
            [
                "class ModelResolutionError(Exception):",
                "    pass",
            ],
            ["raise ModelResolutionError(" + repr("model 'x' names no provider") + ")"],
        ),
    )
    capsys.readouterr()
    _, out = _sink()
    code = hotdocs_cli.run(
        ["lint"], cwd=str(project), tool_root=str(tool_root), output_fn=out
    )
    err = capsys.readouterr().err
    assert code == 2
    assert err.splitlines() == ["usage error: model 'x' names no provider"]


def test_other_exception_propagates(tmp_path):
    tool_root = _empty_tool_root(tmp_path)
    project = _project(tmp_path, "project")
    _write_lint_fake(project, ([], ["raise ValueError(" + repr("boom") + ")"]))
    _, out = _sink()
    with pytest.raises(ValueError, match="boom"):
        hotdocs_cli.run(
            ["lint"], cwd=str(project), tool_root=str(tool_root), output_fn=out
        )


def test_main_signature_and_version(capsys):
    names = list(inspect.signature(hotdocs_cli.main).parameters)
    assert names == ["argv"]
    capsys.readouterr()
    code = hotdocs_cli.main(["--version"])
    stdout = capsys.readouterr().out
    lines = stdout.splitlines()
    assert code == 0
    assert len(lines) == 1
    assert lines[0].startswith("hotdocs ")