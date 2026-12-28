# hotdocs-criterion: sha256:a98de55f504744c7d62a15da77a990ea2ab54b4a4420335eb42c0ac318b40644
import json
import os

import hotdocs_cli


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


def write_module(root, dir_, module, source):
    base = root / dir_
    if "." in module:
        pkg, sub = module.split(".", 1)
        pkgdir = base / pkg
        pkgdir.mkdir(parents=True, exist_ok=True)
        init = pkgdir / "__init__.py"
        if not init.exists():
            init.write_text("")
        (pkgdir / (sub + ".py")).write_text(source)
    else:
        base.mkdir(parents=True, exist_ok=True)
        (base / (module + ".py")).write_text(source)


def fake_source(log_path, which_path, tag):
    return (
        "import json\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    with open(" + repr(str(which_path)) + ", 'a') as f:\n"
        "        f.write(" + repr(tag) + " + '\\n')\n"
        "    return 7\n"
    )


def write_fake_llm_endpoint(project):
    source = (
        "def load_config(config_path=None):\n"
        "    return None\n"
    )
    write_module(project, "gen/llm-endpoint", "llm_endpoint", source)


def read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.strip()]


def reset(*paths):
    for p in paths:
        if p.exists():
            p.unlink()


def test_every_row_routes_with_its_strip_and_longest_prefix(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    calls = project / "calls.log"
    which = project / "which.log"
    write_fake_llm_endpoint(project)
    for words, dir_, module, strip in VERB_ROWS:
        write_module(project, dir_, module, fake_source(calls, which, module))

    repo_root_token = "--repo-root=" + os.path.abspath(str(project))
    for words, dir_, module, strip in VERB_ROWS:
        reset(calls, which)
        argv = list(words) + ["x", "--flag"]
        code = hotdocs_cli.run(list(argv), cwd=str(project))
        assert code == 7, (words, code)
        lines = read_lines(calls)
        assert len(lines) == 1, (words, lines)
        received = json.loads(lines[0])
        expected = argv[strip:] + [repo_root_token]
        assert received == expected, (words, received, expected)
        tags = read_lines(which)
        assert tags == [module], (words, tags)

    # Spot checks spelled out by the criterion.
    reset(calls, which)
    assert hotdocs_cli.run(["generate", "x", "--flag"], cwd=str(project)) == 7
    assert json.loads(read_lines(calls)[0]) == ["generate", "x", "--flag", repo_root_token]

    reset(calls, which)
    assert hotdocs_cli.run(["docs-site", "build", "x", "--flag"], cwd=str(project)) == 7
    assert json.loads(read_lines(calls)[0]) == ["x", "--flag", repo_root_token]

    reset(calls, which)
    assert hotdocs_cli.run(["track", "ui", "build", "x", "--flag"], cwd=str(project)) == 7
    assert read_lines(which) == ["provenance_tracker_ui"]
    assert "provenance_tracker" not in read_lines(which)


def test_system_exit_codes_are_returned(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    calls = project / "calls.log"
    counter = project / "counter.txt"
    source = (
        "import json\n"
        "import os\n"
        "\n"
        "def main(argv=None):\n"
        "    counter = " + repr(str(counter)) + "\n"
        "    n = 0\n"
        "    if os.path.exists(counter):\n"
        "        with open(counter) as f:\n"
        "            n = int(f.read().strip() or '0')\n"
        "    with open(counter, 'w') as f:\n"
        "        f.write(str(n + 1))\n"
        "    with open(" + repr(str(calls)) + ", 'a') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    if n == 0:\n"
        "        raise SystemExit(3)\n"
        "    if n == 1:\n"
        "        raise SystemExit(None)\n"
        "    raise SystemExit('boom')\n"
    )
    write_module(project, "gen/spec-linter", "spec_linter", source)

    results = [hotdocs_cli.run(["lint"], cwd=str(project)) for _ in range(3)]
    assert results == [3, 0, 1]
    assert len(read_lines(calls)) == 3


def test_two_projects_each_reach_their_own_fake(tmp_path):
    project_a = tmp_path / "project_a"
    project_b = tmp_path / "project_b"
    project_a.mkdir()
    project_b.mkdir()
    which = tmp_path / "which.log"
    write_module(
        project_a, "gen/spec-linter", "spec_linter",
        fake_source(project_a / "calls.log", which, "A"),
    )
    write_module(
        project_b, "gen/spec-linter", "spec_linter",
        fake_source(project_b / "calls.log", which, "B"),
    )

    assert hotdocs_cli.run(["lint"], cwd=str(project_a)) == 7
    assert read_lines(which) == ["A"]

    reset(which)
    assert hotdocs_cli.run(["lint"], cwd=str(project_b)) == 7
    assert read_lines(which) == ["B"]

    reset(which)
    assert hotdocs_cli.run(["lint"], cwd=str(project_a)) == 7
    assert read_lines(which) == ["A"]


def test_tool_root_fallback_then_project_wins(tmp_path):
    project = tmp_path / "project"
    tool_root = tmp_path / "tool_root"
    project.mkdir()
    tool_root.mkdir()
    calls = project / "calls.log"
    which = project / "which.log"
    write_module(tool_root, "gen/spec-linter", "spec_linter", fake_source(calls, which, "tool"))
    assert not (project / "gen" / "spec-linter").exists()

    code = hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project))
    assert code == 7
    assert read_lines(which) == ["tool"]
    assert len(read_lines(calls)) == 1

    reset(calls, which)
    write_module(project, "gen/spec-linter", "spec_linter", fake_source(calls, which, "project"))
    code = hotdocs_cli.run(["lint"], tool_root=str(tool_root), cwd=str(project))
    assert code == 7
    assert read_lines(which) == ["project"]
    assert len(read_lines(calls)) == 1