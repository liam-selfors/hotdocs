# hotdocs-criterion: sha256:dbf36f5b31e382e12013f336a8bfc7af8f75d00353d7d5dc8704031342a6ff33
import json
import os

import hotdocs_cli


# The verb table rows (verb words, dir, module, strip), "init" excluded.
ROWS = [
    ("lint", "gen/spec-linter", "spec_linter", 1),
    ("impact", "gen/impact-analyzer", "impact_analyzer", 1),
    ("assemble", "gen/spec-bundle-assembler", "spec_bundle_assembler", 1),
    ("compile-criteria", "pipeline/criterion-compiler", "criterion_compiler", 1),
    ("author-test", "gen/test-author", "test_author", 1),
    ("verify-component", "gen/verifier-orchestrator", "verifier_orchestrator", 1),
    ("generate", "gen/component-gate-runner", "component_gate_runner", 0),
    ("verify", "gen/provenance-tracker", "provenance_tracker", 0),
    ("track feedback", "gen/provenance-tracker", "provenance_tracker", 0),
    ("track ui build", "gen/provenance-tracker-ui", "provenance_tracker_ui", 0),
    ("provenance check", "gen/provenance-checker", "provenance_checker", 1),
    ("provenance write", "gen/provenance-writer", "provenance_writer", 0),
    ("license-scan", "gen/license-scanner", "license_scanner", 1),
    ("secret-scan", "gen/secret-scanner", "secret_scanner", 1),
    ("review-packet build", "gen/review-packet-builder", "review_packet_builder", 0),
    ("decision-drift", "gen/decision-drift-detector", "decision_drift_detector", 0),
    ("decision-impact", "gen/decision-drift-detector", "decision_drift_detector", 0),
    ("docs-site build", "gen/docs-site-renderer", "docs_site_renderer.cli", 2),
    ("corpus-graph build", "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1),
    ("assist", "gen/spec-completeness-assistant", "spec_completeness_assistant", 1),
    ("spec check", "gen/spec-reviewer", "spec_reviewer", 2),
    ("decision new", "gen/spec-scaffolder", "spec_scaffolder", 0),
    ("decision ratify", "gen/spec-scaffolder", "spec_scaffolder", 0),
    ("decision record-commit", "gen/spec-scaffolder", "spec_scaffolder", 0),
    ("component new", "gen/spec-scaffolder", "spec_scaffolder", 0),
    ("kind new", "gen/spec-scaffolder", "spec_scaffolder", 0),
    ("capability new", "gen/spec-scaffolder", "spec_scaffolder", 0),
    ("upstream sync", "gen/upstream-linker", "upstream_linker", 0),
]


def _fake_source(log_path, tag):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TAG = " + repr(tag) + "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([TAG, list(argv) if argv is not None else None]) + '\\n')\n"
        "    return 7\n"
    )


def _module_file(root, dir_, module):
    base = root / dir_
    if "." in module:
        package, sub = module.split(".", 1)
        pkg_dir = base / package
        pkg_dir.mkdir(parents=True, exist_ok=True)
        init = pkg_dir / "__init__.py"
        if not init.exists():
            init.write_text("", encoding="utf-8")
        return pkg_dir / (sub + ".py")
    base.mkdir(parents=True, exist_ok=True)
    return base / (module + ".py")


def _write_fake(root, dir_, module, log_path, tag):
    path = _module_file(root, dir_, module)
    path.write_text(_fake_source(log_path, tag), encoding="utf-8")
    return path


def _write_fake_llm_endpoint(project):
    d = project / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    config = {
        "provider": "anthropic",
        "model": "claude-sonnet-5",
        "base_url": None,
        "api_key_env": "ANTHROPIC_API_KEY",
        "timeout_seconds": 600,
        "auth": None,
    }
    src = (
        "class ModelResolutionError(Exception):\n"
        "    pass\n"
        "def load_config(config_path=None):\n"
        "    return dict(" + repr(config) + ")\n"
    )
    (d / "llm_endpoint.py").write_text(src, encoding="utf-8")


def _read_log(log_path):
    if not log_path.exists():
        return []
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _run(argv, tool_root, project):
    out = []
    return hotdocs_cli.run(
        argv,
        tool_root=str(tool_root),
        input_fn=lambda prompt="": "",
        output_fn=lambda *a, **k: out.append(a),
        env=dict(os.environ),
        cwd=str(project),
    )


def test_every_row_routes_with_strip_and_longest_prefix(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    log = project / "calls.log"
    _write_fake_llm_endpoint(project)

    for words, dir_, module, strip in ROWS:
        _write_fake(project, dir_, module, log, dir_ + "::" + module)

    repo_root_token = "--repo-root=" + os.path.abspath(str(project))

    for words, dir_, module, strip in ROWS:
        if log.exists():
            log.unlink()
        argv = words.split() + ["x", "--flag"]
        code = _run(list(argv), tool_root, project)
        assert code == 7, (words, code)

        calls = _read_log(log)
        assert len(calls) == 1, (words, calls)
        tag, received = calls[0]
        assert tag == dir_ + "::" + module, (words, tag)

        expected = argv[strip:] + [repo_root_token]
        assert received[: len(expected)] == expected, (words, received)
        extra = received[len(expected):]
        assert all(t.startswith("--model=") for t in extra), (words, received)
        assert len(extra) <= 1, (words, received)

    # Spot checks spelled out by the criterion.
    if log.exists():
        log.unlink()
    assert _run(["lint", "x", "--flag"], tool_root, project) == 7
    assert _read_log(log)[0][1] == ["x", "--flag", repo_root_token]

    if log.exists():
        log.unlink()
    assert _run(["generate", "x", "--flag"], tool_root, project) == 7
    assert _read_log(log)[0][1][:4] == ["generate", "x", "--flag", repo_root_token]

    if log.exists():
        log.unlink()
    assert _run(["docs-site", "build", "x", "--flag"], tool_root, project) == 7
    assert _read_log(log)[0][1] == ["x", "--flag", repo_root_token]

    # Longest prefix: "track ui build" reaches the ui fake, never "track feedback"'s.
    if log.exists():
        log.unlink()
    assert _run(["track", "ui", "build", "x", "--flag"], tool_root, project) == 7
    calls = _read_log(log)
    assert len(calls) == 1
    assert calls[0][0] == "gen/provenance-tracker-ui::provenance_tracker_ui"


def test_system_exit_codes_are_returned(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    log = project / "calls.log"
    counter = project / "counter.txt"
    d = project / "gen" / "spec-linter"
    d.mkdir(parents=True)
    src = (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log)) + "\n"
        "COUNTER = " + repr(str(counter)) + "\n"
        "CODES = [3, None, 'boom']\n"
        "def main(argv=None):\n"
        "    n = 0\n"
        "    if os.path.exists(COUNTER):\n"
        "        with open(COUNTER, encoding='utf-8') as fh:\n"
        "            n = int(fh.read().strip() or '0')\n"
        "    with open(COUNTER, 'w', encoding='utf-8') as fh:\n"
        "        fh.write(str(n + 1))\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(['exit', n]) + '\\n')\n"
        "    raise SystemExit(CODES[n])\n"
    )
    (d / "spec_linter.py").write_text(src, encoding="utf-8")

    results = [_run(["lint"], tool_root, project) for _ in range(3)]
    assert results == [3, 0, 1]
    assert len(_read_log(log)) == 3


def test_two_projects_each_reach_their_own_fake(tmp_path):
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    project_a = tmp_path / "a"
    project_b = tmp_path / "b"
    project_a.mkdir()
    project_b.mkdir()
    log_a = project_a / "calls.log"
    log_b = project_b / "calls.log"
    _write_fake(project_a, "gen/spec-linter", "spec_linter", log_a, "fake-a")
    _write_fake(project_b, "gen/spec-linter", "spec_linter", log_b, "fake-b")

    assert _run(["lint"], tool_root, project_a) == 7
    assert [c[0] for c in _read_log(log_a)] == ["fake-a"]
    assert _read_log(log_b) == []

    assert _run(["lint"], tool_root, project_b) == 7
    assert [c[0] for c in _read_log(log_b)] == ["fake-b"]
    assert [c[0] for c in _read_log(log_a)] == ["fake-a"]


def test_tool_root_fallback_then_project_fake_wins(tmp_path):
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    log = project / "calls.log"
    _write_fake(tool_root, "gen/spec-linter", "spec_linter", log, "tool-root-fake")

    assert not (project / "gen" / "spec-linter").exists()
    code = hotdocs_cli.run(
        ["lint"],
        tool_root=str(tool_root),
        output_fn=lambda *a, **k: None,
        cwd=str(project),
    )
    assert code == 7
    assert [c[0] for c in _read_log(log)] == ["tool-root-fake"]

    log.unlink()
    _write_fake(project, "gen/spec-linter", "spec_linter", log, "project-fake")
    code = hotdocs_cli.run(
        ["lint"],
        tool_root=str(tool_root),
        output_fn=lambda *a, **k: None,
        cwd=str(project),
    )
    assert code == 7
    assert [c[0] for c in _read_log(log)] == ["project-fake"]