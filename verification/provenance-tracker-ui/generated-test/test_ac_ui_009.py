# hotdocs-criterion: sha256:33f8f9ee2b78c60e070b55ea5b91fe41325a5fcd71d07c5f00109db6d1cb228e
import json
from pathlib import Path

import pytest

import provenance_tracker_ui


S = {
    "scope": "full",
    "gate_version": "ss@1",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

V_TEMPLATE = {
    "criteria": [],
    "requirement_results": {},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 1.0,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 10,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "containment": "contained by the caller",
    "overall": "pass",
}

L_TEMPLATE = {
    "gate_version": "ls@1",
    "evaluated": False,
    "reason": "no-reference-corpus",
    "similarity_score": None,
    "block_threshold": None,
    "blocked": False,
    "matches": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

CORPUS_GRAPH = {
    "nodes": {
        "comp-foo": {"type": "component"},
        "comp-bar": {"type": "component"},
    },
    "edges": [{"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"}],
    "aggregates": {},
}

MISSING_SUFFIX = "verification/corpus-graph.json; run hotdocs corpus-graph build first"


def fake_tracker_source(log_path, raise_value_error):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RAISE = " + repr(bool(raise_value_error)) + "\n"
        "S = " + repr(S) + "\n"
        "V_TEMPLATE = " + repr(V_TEMPLATE) + "\n"
        "L_TEMPLATE = " + repr(L_TEMPLATE) + "\n"
        "\n"
        "\n"
        "def _hit(cid):\n"
        "    v = dict(V_TEMPLATE)\n"
        "    v['component_id'] = cid\n"
        "    lic = dict(L_TEMPLATE)\n"
        "    lic['component_id'] = cid\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': v,\n"
        "        'license_scan': lic,\n"
        "        'secret_scan': dict(S),\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({\n"
        "            'repo_root': str(repo_root),\n"
        "            'changed_ids': None if changed_ids is None else list(changed_ids),\n"
        "            'model': model,\n"
        "            'seed': seed,\n"
        "        }) + '\\n')\n"
        "    if RAISE:\n"
        "        raise ValueError('P-X: capability provenance miss and no model')\n"
        "    ids = list(changed_ids) if changed_ids else ['comp-foo', 'comp-bar']\n"
        "    return {\n"
        "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
        "        'ready': True,\n"
        "        'components': {cid: _hit(cid) for cid in ids},\n"
        "        'capabilities': {},\n"
        "        'secret_scan': dict(S),\n"
        "        'not_ready_reasons': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )


def make_repo(tmp_path, raise_value_error=False, graph=True, graph_text=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.jsonl"
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    (fake_dir / "provenance_tracker.py").write_text(
        fake_tracker_source(log_path, raise_value_error), encoding="utf-8"
    )
    if graph:
        ver = repo_root / "verification"
        ver.mkdir()
        text = graph_text if graph_text is not None else json.dumps(CORPUS_GRAPH)
        (ver / "corpus-graph.json").write_text(text, encoding="utf-8")
    return repo_root, log_path


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def printed_path(out):
    lines = [line for line in out.splitlines() if line.strip()]
    assert len(lines) == 1, out
    return Path(lines[0].strip()).resolve()


def test_build_with_comma_separated_changed(tmp_path, capsys):
    repo_root, log_path = make_repo(tmp_path)
    out_dir = tmp_path / "out"
    capsys.readouterr()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
        "--changed=comp-foo,comp-bar",
    ])
    captured = capsys.readouterr()
    assert code == 0
    assert printed_path(captured.out) == (out_dir / "index.html").resolve()
    assert (out_dir / "index.html").is_file()
    calls = read_calls(log_path)
    assert len(calls) == 1
    assert calls[0]["changed_ids"] == ["comp-foo", "comp-bar"]


def test_build_with_space_separated_flags_model_and_seed(tmp_path, capsys):
    repo_root, log_path = make_repo(tmp_path)
    out_dir = tmp_path / "out"
    capsys.readouterr()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root", str(repo_root),
        "--out", str(out_dir),
        "--changed", "comp-foo",
        "--model", "fake-model",
        "--seed", "3",
    ])
    capsys.readouterr()
    assert code == 0
    assert (out_dir / "index.html").is_file()
    calls = read_calls(log_path)
    assert len(calls) == 1
    assert calls[0]["changed_ids"] == ["comp-foo"]
    assert calls[0]["model"] == "fake-model"
    assert calls[0]["seed"] == 3
    assert isinstance(calls[0]["seed"], int)


def test_build_default_out_dir(tmp_path, capsys):
    repo_root, _ = make_repo(tmp_path)
    capsys.readouterr()
    code = provenance_tracker_ui.main([
        "track", "ui", "build", "--repo-root=" + str(repo_root),
    ])
    captured = capsys.readouterr()
    assert code == 0
    expected = repo_root / ".hotdocs" / "ui" / "index.html"
    assert expected.is_file()
    assert printed_path(captured.out) == expected.resolve()


def test_build_invalid_corpus_graph_json_returns_1(tmp_path, capsys):
    repo_root, _ = make_repo(tmp_path, graph_text="{not valid json")
    out_dir = tmp_path / "out"
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
    ])
    capsys.readouterr()
    assert code == 1


def test_build_check_readiness_value_error_returns_2(tmp_path, capsys):
    repo_root, log_path = make_repo(tmp_path, raise_value_error=True)
    out_dir = tmp_path / "out"
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
    ])
    capsys.readouterr()
    assert code == 2
    assert len(read_calls(log_path)) == 1


def test_build_unknown_argument_returns_2(tmp_path, capsys):
    repo_root, _ = make_repo(tmp_path)
    out_dir = tmp_path / "out"
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
        "--hotdocs-smoke-unknown",
    ])
    capsys.readouterr()
    assert code == 2


def test_build_missing_corpus_graph_returns_2_with_message(tmp_path, capsys):
    repo_root, _ = make_repo(tmp_path, graph=False)
    out_dir = tmp_path / "out"
    capsys.readouterr()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
    ])
    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "nothing printed to stderr"
    first = lines[0]
    assert first.startswith("usage error: missing "), first
    assert first.endswith(MISSING_SUFFIX), first
    assert "  " not in first, first


def test_serve_returns_2(tmp_path, capsys, monkeypatch):
    repo_root, _ = make_repo(tmp_path)
    monkeypatch.chdir(repo_root)
    code = provenance_tracker_ui.main(["track", "ui", "serve"])
    capsys.readouterr()
    assert code == 2


@pytest.mark.parametrize("flag", ["--changed", "--repo-root", "--out", "--model", "--seed"])
def test_flag_last_without_value_returns_2(tmp_path, capsys, monkeypatch, flag):
    repo_root, _ = make_repo(tmp_path)
    out_dir = tmp_path / "out"
    monkeypatch.chdir(repo_root)
    argv = ["track", "ui", "build"]
    if flag != "--repo-root":
        argv.append("--repo-root=" + str(repo_root))
    if flag != "--out":
        argv.append("--out=" + str(out_dir))
    argv.append(flag)
    code = provenance_tracker_ui.main(argv)
    capsys.readouterr()
    assert code == 2