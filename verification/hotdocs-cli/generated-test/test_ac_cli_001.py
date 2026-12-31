# hotdocs-criterion: sha256:cf8a54d8f1cda6760b80ab538daeb55386f1d2252f1d1c65cb739073c2802fb3
import json
import os
from pathlib import Path

import hotdocs_cli


# (verb words, dir, module, strip) for every row of the verb table except "init"
VERB_ROWS = [
    (["lint"], "gen/spec-linter", "spec_linter", 1),
    (["impact"], "gen/impact-analyzer", "impact_analyzer", 1),
    (["assemble"], "gen/spec-bundle-assembler", "spec_bundle_assembler", 1),
    (["compile-criteria"], "pipeline/criterion-compiler", "criterion_compiler", 1),
    (["author-test"], "gen/test-author", "test_author", 1),
    (["verify-component"], "gen/verifier-orchestrator", "verifier_orchestrator", 1),
    (["generate"], "gen/component-gate-runner", "component_gate_runner", 0),
    (["verify"], "gen/provenance-tracker", "provenance_tracker", 0),
    (["track", "feedback"], "gen/provenance-tracker", "provenance_tracker", 0),
    (["track", "ui", "build"], "gen/provenance-tracker-ui", "provenance_tracker_ui", 0),
    (["provenance", "check"], "gen/provenance-checker", "provenance_checker", 1),
    (["provenance", "write"], "gen/provenance-writer", "provenance_writer", 0),
    (["license-scan"], "gen/license-scanner", "license_scanner", 1),
    (["secret-scan"], "gen/secret-scanner", "secret_scanner", 1),
    (["review-packet", "build"], "gen/review-packet-builder", "review_packet_builder", 0),
    (["decision-drift"], "gen/decision-drift-detector", "decision_drift_detector", 0),
    (["decision-impact"], "gen/decision-drift-detector", "decision_drift_detector", 0),
    (["docs-site", "build"], "gen/docs-site-renderer", "docs_site_renderer.cli", 2),
    (["corpus-graph", "build"], "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1),
    (["assist"], "gen/spec-completeness-assistant", "spec_completeness_assistant", 1),
    (["spec", "check"], "gen/spec-reviewer", "spec_reviewer", 2),
    (["decision", "new"], "gen/spec-scaffolder", "spec_scaffolder", 0),
    (["decision", "ratify"], "gen/spec-scaffolder", "spec_scaffolder", 0),
    (["decision", "record-commit"], "gen/spec-scaffolder", "spec_scaffolder", 0),
    (["component", "new"], "gen/spec-scaffolder", "spec_scaffolder", 0),
    (["kind", "new"], "gen/spec-scaffolder", "spec_scaffolder", 0),
    (["capability", "new"], "gen/spec-scaffolder", "spec_scaffolder", 0),
    (["upstream", "sync"], "gen/upstream-linker", "upstream_linker", 0),
]


def _quiet(*args, **kwargs):
    return None


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_source(log_path, tag):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TAG = " + repr(tag) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(dict(fake=TAG, argv=list(argv) if argv is not None else None)) + '\\n')\n"
        "    return 7\n"
    )


def _write_fake(root, dir_, module, log_path, tag):
    base = Path(root) / dir_
    source = _fake_source(log_path, tag)
    if "." in module:
        parts = module.split(".")
        pkg_dir = base.joinpath(*parts[:-1])
        # make every package level a package
        current = base
        for part in parts[:-1]:
            current = current / part
            init = current / "__init__.py"
            if not init.exists():
                _write(init, "")
        _write(pkg_dir / (parts[-1] + ".py"), source)
        # also the literal "<dir>/<module>.py" spelling
        _write(base / (module + ".py"), source)
    else:
        _write(base / (module + ".py"), source)


def _write_fake_llm_endpoint(project):
    _write(
        Path(project) / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def load_config(config_path=None):\n"
        "    return None\n",
    )


def _read_log(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_each_row_routes_with_strip_and_longest_prefix(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    log_path = project / "calls.log"
    _write_fake_llm_endpoint(project)

    seen = set()
    for _words, dir_, module, _strip in VERB_ROWS:
        key = (dir_, module)
        if key in seen:
            continue
        seen.add(key)
        _write_fake(project, dir_, module, log_path, dir_ + ":" + module)

    repo_root_token = "--repo-root=" + os.path.abspath(str(project))

    for words, dir_, module, strip in VERB_ROWS:
        if log_path.exists():
            log_path.unlink()
        argv = list(words) + ["x", "--flag"]
        rc = hotdocs_cli.run(argv, tool_root=str(tool_root), cwd=str(project), output_fn=_quiet)
        calls = _read_log(log_path)
        assert len(calls) == 1, (words, calls)
        expected = argv[strip:] + [repo_root_token]
        assert calls[0]["argv"] == expected, (words, calls[0])
        assert calls[0]["fake"] == dir_ + ":" + module, (words, calls[0])
        assert rc == 7, (words, rc)

    # longest prefix won: "track ui build" reached provenance-tracker-ui, not "track feedback"
    if log_path.exists():
        log_path.unlink()
    rc = hotdocs_cli.run(["track", "ui", "build", "x", "--flag"], tool_root=str(tool_root), cwd=str(project), output_fn=_quiet)
    calls = _read_log(log_path)
    assert rc == 7
    assert len(calls) == 1
    assert calls[0]["fake"] == "gen/provenance-tracker-ui:provenance_tracker_ui"
    assert calls[0]["argv"] == ["track", "ui", "build", "x", "--flag", repo_root_token]


def test_system_exit_codes_are_returned(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    counter = project / "counter.txt"
    _write(
        project / "gen" / "spec-linter" / "spec_linter.py",
        "import os\n"
        "COUNTER = " + repr(str(counter)) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    n = 0\n"
        "    if os.path.exists(COUNTER):\n"
        "        with open(COUNTER, encoding='utf-8') as handle:\n"
        "            n = int(handle.read().strip() or '0')\n"
        "    with open(COUNTER, 'w', encoding='utf-8') as handle:\n"
        "        handle.write(str(n + 1))\n"
        "    if n == 0:\n"
        "        raise SystemExit(3)\n"
        "    if n == 1:\n"
        "        raise SystemExit(None)\n"
        "    raise SystemExit('boom')\n",
    )

    results = []
    for _ in range(3):
        results.append(hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project), output_fn=_quiet))
    assert results == [3, 0, 1]
    assert counter.read_text(encoding="utf-8").strip() == "3"


def test_two_projects_each_reach_their_own_fake(tmp_path):
    shared_log = tmp_path / "shared.log"
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    project_a = tmp_path / "project_a"
    project_b = tmp_path / "project_b"
    project_a.mkdir()
    project_b.mkdir()
    _write_fake(project_a, "gen/spec-linter", "spec_linter", shared_log, "fake-A")
    _write_fake(project_b, "gen/spec-linter", "spec_linter", shared_log, "fake-B")

    rc_a = hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project_a), output_fn=_quiet)
    assert rc_a == 7
    assert [c["fake"] for c in _read_log(shared_log)] == ["fake-A"]

    rc_b = hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project_b), output_fn=_quiet)
    assert rc_b == 7
    assert [c["fake"] for c in _read_log(shared_log)] == ["fake-A", "fake-B"]


def test_tool_root_fallback_then_project_fake_wins(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    log_path = project / "calls.log"
    _write_fake(tool_root, "gen/spec-linter", "spec_linter", log_path, "tool-fake")
    assert not (project / "gen" / "spec-linter").exists()

    repo_root_token = "--repo-root=" + os.path.abspath(str(project))

    rc = hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project), output_fn=_quiet)
    calls = _read_log(log_path)
    assert rc == 7
    assert len(calls) == 1
    assert calls[0]["fake"] == "tool-fake"
    assert calls[0]["argv"] == [repo_root_token]

    log_path.unlink()
    _write_fake(project, "gen/spec-linter", "spec_linter", log_path, "project-fake")
    rc = hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project), output_fn=_quiet)
    calls = _read_log(log_path)
    assert rc == 7
    assert len(calls) == 1
    assert calls[0]["fake"] == "project-fake"