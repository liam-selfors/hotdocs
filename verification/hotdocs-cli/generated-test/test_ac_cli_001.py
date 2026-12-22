# hotdocs-criterion: sha256:cbc4ab2f7de4a2f849be51219f079132e17b40656bbb34c22b5c4317b631f2dd
"""AC-CLI-001: verbs route to the longest-prefix row of the verb table,
with argv[strip:] forwarded, SystemExit mapped to an exit code, modules
loaded fresh per repo root, and the tool root used as a fallback."""

import json
import os

import hotdocs_cli


# (verb words, dir, module, strip, model) for every row except "init".
ROWS = [
    ("lint", "gen/spec-linter", "spec_linter", 1, "no"),
    ("impact", "gen/impact-analyzer", "impact_analyzer", 1, "no"),
    ("assemble", "gen/spec-bundle-assembler", "spec_bundle_assembler", 1, "no"),
    ("compile-criteria", "pipeline/criterion-compiler", "criterion_compiler", 1, "no"),
    ("author-test", "gen/test-author", "test_author", 1, "required"),
    ("verify-component", "gen/verifier-orchestrator", "verifier_orchestrator", 1, "no"),
    ("generate", "gen/component-gate-runner", "component_gate_runner", 0, "required"),
    ("verify", "gen/provenance-tracker", "provenance_tracker", 0, "optional"),
    ("track feedback", "gen/provenance-tracker", "provenance_tracker", 0, "no"),
    ("track ui build", "gen/provenance-tracker-ui", "provenance_tracker_ui", 0, "optional"),
    ("provenance check", "gen/provenance-checker", "provenance_checker", 1, "no"),
    ("provenance write", "gen/provenance-writer", "provenance_writer", 0, "no"),
    ("license-scan", "gen/license-scanner", "license_scanner", 1, "no"),
    ("secret-scan", "gen/secret-scanner", "secret_scanner", 1, "no"),
    ("review-packet build", "gen/review-packet-builder", "review_packet_builder", 0, "no"),
    ("decision-drift", "gen/decision-drift-detector", "decision_drift_detector", 0, "no"),
    ("decision-impact", "gen/decision-drift-detector", "decision_drift_detector", 0, "no"),
    ("docs-site build", "gen/docs-site-renderer", "docs_site_renderer.cli", 2, "no"),
    ("corpus-graph build", "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1, "no"),
    ("assist", "gen/spec-completeness-assistant", "spec_completeness_assistant", 1, "optional"),
    ("spec check", "gen/spec-reviewer", "spec_reviewer", 2, "optional"),
    ("decision new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no"),
    ("decision ratify", "gen/spec-scaffolder", "spec_scaffolder", 0, "no"),
    ("decision record-commit", "gen/spec-scaffolder", "spec_scaffolder", 0, "no"),
    ("component new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no"),
    ("kind new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no"),
    ("capability new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no"),
    ("upstream sync", "gen/upstream-linker", "upstream_linker", 0, "no"),
]


def _tag(dir_, module):
    return dir_ + ":" + module


def _fake_main_source(calls_log, which_log, tag, ret=7):
    return (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(calls_log)) + ", 'a') as f:\n"
        "        f.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    with open(" + repr(str(which_log)) + ", 'a') as f:\n"
        "        f.write(" + repr(tag) + " + '\\n')\n"
        "    return " + repr(ret) + "\n"
    )


def _write_fake(root, dir_, module, source):
    base = root / dir_
    base.mkdir(parents=True, exist_ok=True)
    if "." in module:
        package, sub = module.split(".", 1)
        pkg_dir = base / package
        pkg_dir.mkdir(parents=True, exist_ok=True)
        (pkg_dir / "__init__.py").write_text("")
        (pkg_dir / (sub + ".py")).write_text(source)
    else:
        (base / (module + ".py")).write_text(source)


def _write_fake_llm_endpoint(project):
    base = project / "gen" / "llm-endpoint"
    base.mkdir(parents=True, exist_ok=True)
    (base / "llm_endpoint.py").write_text(
        "def load_config(config_path=None):\n"
        "    return None\n"
    )


def _read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.strip()]


def _reset(*paths):
    for p in paths:
        if p.exists():
            p.unlink()


def _run(argv, tool_root, cwd):
    out = []
    return hotdocs_cli.run(
        argv,
        tool_root=str(tool_root),
        cwd=str(cwd),
        env={},
        output_fn=lambda *a, **k: out.append(a),
        input_fn=lambda *a, **k: "",
    )


def test_every_row_routes_with_its_strip_and_longest_prefix(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    calls_log = project / "calls.log"
    which_log = project / "which.log"
    _write_fake_llm_endpoint(project)

    written = set()
    for words, dir_, module, strip, model in ROWS:
        key = (dir_, module)
        if key in written:
            continue
        written.add(key)
        _write_fake(project, dir_, module,
                    _fake_main_source(calls_log, which_log, _tag(dir_, module)))

    repo_root_token = "--repo-root=" + os.path.abspath(str(project))

    for words, dir_, module, strip, model in ROWS:
        _reset(calls_log, which_log)
        argv = words.split() + ["x", "--flag"]
        code = _run(argv, tool_root, project)
        assert code == 7, (words, code)

        calls = _read_lines(calls_log)
        assert len(calls) == 1, (words, calls)
        expected = argv[strip:] + [repo_root_token]
        assert json.loads(calls[0]) == expected, (words, calls[0])

        which = _read_lines(which_log)
        assert which == [_tag(dir_, module)], (words, which)

    # Spot-check the examples the criterion names.
    _reset(calls_log, which_log)
    assert _run(["generate", "x", "--flag"], tool_root, project) == 7
    assert json.loads(_read_lines(calls_log)[0]) == ["generate", "x", "--flag", repo_root_token]

    _reset(calls_log, which_log)
    assert _run(["docs-site", "build", "x", "--flag"], tool_root, project) == 7
    assert json.loads(_read_lines(calls_log)[0]) == ["x", "--flag", repo_root_token]

    _reset(calls_log, which_log)
    assert _run(["track", "ui", "build", "x", "--flag"], tool_root, project) == 7
    assert _read_lines(which_log) == [_tag("gen/provenance-tracker-ui", "provenance_tracker_ui")]
    assert json.loads(_read_lines(calls_log)[0]) == [
        "track", "ui", "build", "x", "--flag", repo_root_token]


def test_system_exit_codes_are_returned(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    calls_log = project / "calls.log"
    counter = project / "counter.txt"

    source = (
        "import json\n"
        "import os\n"
        "\n"
        "def main(argv=None):\n"
        "    path = " + repr(str(counter)) + "\n"
        "    n = 0\n"
        "    if os.path.exists(path):\n"
        "        with open(path) as f:\n"
        "            n = int(f.read().strip() or '0')\n"
        "    with open(path, 'w') as f:\n"
        "        f.write(str(n + 1))\n"
        "    with open(" + repr(str(calls_log)) + ", 'a') as f:\n"
        "        f.write(json.dumps(list(argv) if argv is not None else None) + '\\n')\n"
        "    codes = [3, None, 'boom']\n"
        "    raise SystemExit(codes[n])\n"
    )
    _write_fake(project, "gen/spec-linter", "spec_linter", source)

    results = [_run(["lint"], tool_root, project) for _ in range(3)]
    assert results == [3, 0, 1]
    assert len(_read_lines(calls_log)) == 3


def test_two_projects_each_reach_their_own_fake(tmp_path):
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    shared_which = tmp_path / "which.log"

    project_a = tmp_path / "project_a"
    project_b = tmp_path / "project_b"
    project_a.mkdir()
    project_b.mkdir()
    _write_fake(project_a, "gen/spec-linter", "spec_linter",
                _fake_main_source(project_a / "calls.log", shared_which, "A"))
    _write_fake(project_b, "gen/spec-linter", "spec_linter",
                _fake_main_source(project_b / "calls.log", shared_which, "B"))

    assert _run(["lint"], tool_root, project_a) == 7
    assert _read_lines(shared_which) == ["A"]
    assert len(_read_lines(project_a / "calls.log")) == 1
    assert _read_lines(project_b / "calls.log") == []

    assert _run(["lint"], tool_root, project_b) == 7
    assert _read_lines(shared_which) == ["A", "B"]
    assert len(_read_lines(project_a / "calls.log")) == 1
    assert len(_read_lines(project_b / "calls.log")) == 1


def test_tool_root_fallback_then_project_fake_wins(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    calls_log = project / "calls.log"
    which_log = project / "which.log"

    _write_fake(tool_root, "gen/spec-linter", "spec_linter",
                _fake_main_source(calls_log, which_log, "tool-root"))
    assert not (project / "gen" / "spec-linter").exists()

    assert _run(["lint"], tool_root, project) == 7
    assert _read_lines(which_log) == ["tool-root"]
    assert len(_read_lines(calls_log)) == 1

    _reset(calls_log, which_log)
    _write_fake(project, "gen/spec-linter", "spec_linter",
                _fake_main_source(calls_log, which_log, "project"))

    assert _run(["lint"], tool_root, project) == 7
    assert _read_lines(which_log) == ["project"]
    assert len(_read_lines(calls_log)) == 1