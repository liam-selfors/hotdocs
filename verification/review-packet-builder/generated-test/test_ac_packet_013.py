# hotdocs-criterion: sha256:a7b4eb3978e7424d5ec08c0a6cb24a189aa05877b941be4ab94dd6301a66390d
import importlib.util
import subprocess
import sys
from pathlib import Path

import review_packet_builder

# The component's own source, read once at import time from the normally
# imported module's file (never from a copy, which a test may delete).
_ORIGINAL_SOURCE = Path(review_packet_builder.__file__).read_bytes()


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
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _make_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo_root, "add", "README.md")
    _git(repo_root, "commit", "-m", "initial")


def _v(component_id):
    return {
        "component_id": component_id,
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


def _l(component_id):
    return {
        "component_id": component_id,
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


def _s():
    return {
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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _miss():
    return {
        "hit": False,
        "reason": "code differs",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _report(component_result):
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-tool": component_result},
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_tracker(directory, report, log_path, tag):
    directory.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(report) + "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "TAG = " + repr(tag) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(TAG + '\\n')\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (directory / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _setup_tool_root(tool_root, log_path):
    rpb_dir = tool_root / "gen" / "review-packet-builder"
    rpb_dir.mkdir(parents=True, exist_ok=True)
    copy_path = rpb_dir / "review_packet_builder.py"
    copy_path.write_bytes(_ORIGINAL_SOURCE)
    _write_tracker(
        tool_root / "gen" / "provenance-tracker", _report(_hit("comp-tool")), log_path, "tool"
    )
    return copy_path


def _run_copy(copy_path, repo_root):
    saved = {
        name: sys.modules.get(name)
        for name in ("review_packet_builder", "provenance_tracker")
    }
    sys.modules.pop("provenance_tracker", None)
    try:
        copy = load_module(copy_path, "review_packet_builder")
        return copy.build_review_packet(["comp-tool"], repo_root)
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def test_tool_root_tracker_used_when_repo_has_no_gen(tmp_path):
    log_path = tmp_path / "calls.log"
    copy_path = _setup_tool_root(tmp_path / "tool", log_path)
    repo_root = tmp_path / "repo"
    _make_repo(repo_root)
    assert not (repo_root / "gen").exists()

    packet = _run_copy(copy_path, repo_root)

    assert field(packet, "provenance_hit_status") == {"comp-tool": True}
    assert log_path.read_text(encoding="utf-8").splitlines() == ["tool"]


def test_repo_root_tracker_preferred_when_present(tmp_path):
    log_path = tmp_path / "calls.log"
    copy_path = _setup_tool_root(tmp_path / "tool", log_path)
    repo_root = tmp_path / "repo"
    _make_repo(repo_root)
    _write_tracker(
        repo_root / "gen" / "provenance-tracker", _report(_miss()), log_path, "repo"
    )

    packet = _run_copy(copy_path, repo_root)

    assert field(packet, "provenance_hit_status") == {"comp-tool": False}
    assert log_path.read_text(encoding="utf-8").splitlines() == ["repo"]