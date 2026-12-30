# hotdocs-criterion: sha256:8cf91b0c5a56ebd80b20a3fd8bb2ccdcbbca5403b167151554b91c911ab2db2a
import importlib.util
import subprocess
import sys
from pathlib import Path

import review_packet_builder

# Read once, at import time, from the normally imported module's own file;
# never from a copy, which a test may delete.
_SOURCE_BYTES = Path(review_packet_builder.__file__).resolve().read_bytes()


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _make_repo(repo_root):
    repo_root.mkdir(parents=True)
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo_root, "add", "README.md")
    _git(repo_root, "commit", "-m", "initial")
    assert not (repo_root / "gen").exists()


def _report_literal(hit):
    entry = (
        "{"
        + "'hit': " + repr(bool(hit)) + ", "
        + "'reason': " + repr(None if hit else "code differs") + ", "
        + "'verification_report': {'overall': 'pass', 'mutation_score': 1.0, 'criteria': []}, "
        + "'license_scan': {'component_id': 'comp-tool', 'evaluated': True, 'blocked': False, 'matches': []}, "
        + "'secret_scan': None"
        + "}"
    )
    return (
        "{"
        + "'components': {'comp-tool': " + entry + "}, "
        + "'scope': 'blast-radius', "
        + "'ready': " + repr(bool(hit)) + ", "
        + "'capabilities': {}, "
        + "'secret_scan': {'scope': 'full', 'flagged': False, 'matches': []}, "
        + "'not_ready_reasons': " + repr([] if hit else ["comp-tool: code differs"]) + ", "
        + "'notes': []"
        + "}"
    )


def _write_tracker(path, hit, log_path, label):
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "def _log(line):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log(" + repr(label + " check_readiness") + ")\n"
        "    return " + _report_literal(hit) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log(" + repr(label + " last_requirement_failures") + ")\n"
        "    return []\n"
    )
    path.write_text(source, encoding="utf-8")


def _make_tool_root(t, log_path):
    copy_path = t / "gen" / "review-packet-builder" / "review_packet_builder.py"
    copy_path.parent.mkdir(parents=True)
    copy_path.write_bytes(_SOURCE_BYTES)
    _write_tracker(
        t / "gen" / "provenance-tracker" / "provenance_tracker.py",
        True,
        log_path,
        "tool",
    )
    return copy_path


def _run_copy(copy_path, repo_root):
    saved = {
        name: sys.modules.get(name)
        for name in ("review_packet_builder", "provenance_tracker")
    }
    try:
        copy = load_module(copy_path, "review_packet_builder")
        return copy.build_review_packet(["comp-tool"], repo_root)
    finally:
        for name, mod in saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [l for l in log_path.read_text(encoding="utf-8").splitlines() if l]


def test_tool_root_tracker_used_when_repo_has_no_gen(tmp_path):
    t = tmp_path / "toolroot"
    log_path = tmp_path / "calls.log"
    copy_path = _make_tool_root(t, log_path)
    repo_root = tmp_path / "repo"
    _make_repo(repo_root)

    packet = _run_copy(copy_path, repo_root)

    assert dict(field(packet, "provenance_hit_status")) == {"comp-tool": True}
    calls = _read_log(log_path)
    assert "tool check_readiness" in calls


def test_repo_root_tracker_preferred_when_present(tmp_path):
    t = tmp_path / "toolroot"
    log_path = tmp_path / "calls.log"
    copy_path = _make_tool_root(t, log_path)
    repo_root = tmp_path / "repo"
    _make_repo(repo_root)
    _write_tracker(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        False,
        log_path,
        "repo",
    )

    packet = _run_copy(copy_path, repo_root)

    assert dict(field(packet, "provenance_hit_status")) == {"comp-tool": False}
    calls = _read_log(log_path)
    assert "repo check_readiness" in calls
    assert "tool check_readiness" not in calls