# hotdocs-criterion: sha256:99636c611d7e028659e577f333ac60f2c038f7f167454b7920bc4d420ab8829b
import json
import os
import shutil
import sys

import pytest

import hotdocs_cli


CONFIG = {
    "provider": "claude-cli",
    "model": "sonnet",
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": None,
}

FAKE_COMPONENTS = [
    ("gen/component-gate-runner", "component_gate_runner"),
    ("gen/test-author", "test_author"),
    ("gen/spec-linter", "spec_linter"),
    ("gen/spec-scaffolder", "spec_scaffolder"),
    ("gen/spec-completeness-assistant", "spec_completeness_assistant"),
    ("gen/provenance-tracker", "provenance_tracker"),
]

USING_LINE = "hotdocs: using model claude-cli:sonnet from hotdocs.toml (pass --no-model to skip)"


def _component_source(log_path):
    return (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )


_bump = [0]


def _write_llm_endpoint(project, mode):
    base = project / "gen" / "llm-endpoint"
    base.mkdir(parents=True, exist_ok=True)
    if mode == "config":
        body = "    return " + repr(CONFIG) + "\n"
    elif mode == "none":
        body = "    return None\n"
    elif mode == "raise":
        body = "    raise ValueError(" + repr("bad") + ")\n"
    else:
        raise AssertionError(mode)
    source = "def load_config(config_path=None):\n" + body
    path = base / "llm_endpoint.py"
    path.write_text(source, encoding="utf-8")
    shutil.rmtree(base / "__pycache__", ignore_errors=True)
    _bump[0] += 1
    stamp = 2_000_000_000 + _bump[0] * 10
    os.utime(path, (stamp, stamp))


class Harness:
    def __init__(self, tmp_path, capsys):
        self.project = tmp_path / "project"
        self.project.mkdir()
        self.tool_root = tmp_path / "tool"
        self.tool_root.mkdir()
        self.log = self.project / "calls.log"
        self.capsys = capsys
        for directory, module in FAKE_COMPONENTS:
            d = self.project / directory
            d.mkdir(parents=True, exist_ok=True)
            (d / (module + ".py")).write_text(_component_source(self.log), encoding="utf-8")
        self.root = os.path.abspath(str(self.project))
        self.repo_token = "--repo-root=" + self.root
        _write_llm_endpoint(self.project, "config")

    def llm(self, mode):
        _write_llm_endpoint(self.project, mode)

    def call(self, argv):
        if self.log.exists():
            self.log.unlink()
        self.capsys.readouterr()
        outputs = []
        hotdocs_cli.run(
            list(argv),
            tool_root=str(self.tool_root),
            output_fn=lambda *a, **k: outputs.append(a),
            env=dict(os.environ),
            cwd=str(self.project),
        )
        captured = self.capsys.readouterr()
        assert self.log.exists(), "fake component was not called for " + repr(argv)
        lines = [l for l in self.log.read_text(encoding="utf-8").splitlines() if l.strip()]
        assert len(lines) == 1, lines
        return json.loads(lines[0]), captured.err


@pytest.fixture
def harness(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    return Harness(tmp_path, capsys)


def test_required_rows_get_configured_model_appended_last(harness):
    tokens, _ = harness.call(["generate", "comp-x"])
    assert tokens == ["generate", "comp-x", harness.repo_token, "--model=claude-cli:sonnet"]

    tokens, _ = harness.call(["author-test", "comp-x", "AC-X-1"])
    assert tokens == ["comp-x", "AC-X-1", harness.repo_token, "--model=claude-cli:sonnet"]


def test_explicit_model_passes_unchanged_without_second_model(harness):
    tokens, _ = harness.call(["generate", "comp-x", "--model", "m"])
    assert tokens == ["generate", "comp-x", "--model", "m", harness.repo_token]
    assert sum(1 for t in tokens if t.startswith("--model")) == 1

    tokens, _ = harness.call(["generate", "comp-x", "--model=m"])
    assert tokens == ["generate", "comp-x", "--model=m", harness.repo_token]
    assert sum(1 for t in tokens if t.startswith("--model")) == 1


def test_no_model_found_injects_nothing_and_value_error_is_printed(harness):
    harness.llm("none")
    tokens, _ = harness.call(["generate", "comp-x"])
    assert tokens == ["generate", "comp-x", harness.repo_token]

    harness.llm("raise")
    tokens, err = harness.call(["generate", "comp-x"])
    assert tokens == ["generate", "comp-x", harness.repo_token]
    assert "bad" in [line.strip() for line in err.splitlines()], err


def test_no_rows_never_gain_a_model(harness):
    tokens, err = harness.call(["lint"])
    assert not any(t.startswith("--model") for t in tokens), tokens
    assert "using model" not in err

    tokens, err = harness.call(["decision", "new", "x"])
    assert not any(t.startswith("--model") for t in tokens), tokens
    assert "using model" not in err


def test_optional_rows_get_model_and_notice_once_per_call(harness):
    tokens, err = harness.call(["assist", "--changed=R-X-1"])
    assert tokens[-2:] == [harness.repo_token, "--model=claude-cli:sonnet"], tokens
    assert [line.rstrip("\r") for line in err.splitlines()].count(USING_LINE) == 1, err

    tokens, err = harness.call(["verify"])
    assert tokens[-2:] == [harness.repo_token, "--model=claude-cli:sonnet"], tokens
    assert [line.rstrip("\r") for line in err.splitlines()].count(USING_LINE) == 1, err


def test_no_model_flag_is_removed_and_nothing_injected(harness):
    tokens, _ = harness.call(["assist", "--changed=R-X-1", "--no-model"])
    assert tokens == ["--changed=R-X-1", harness.repo_token]

    tokens, _ = harness.call(["generate", "comp-x", "--no-model"])
    assert tokens == ["generate", "comp-x", harness.repo_token]


def test_no_row_forwards_no_model_flag_unchanged(harness):
    tokens, _ = harness.call(["lint", "--no-model"])
    assert tokens == ["--no-model", harness.repo_token]