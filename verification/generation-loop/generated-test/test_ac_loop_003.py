# hotdocs-criterion: sha256:c40aa955050958586695caf81b23f1fda7521395e809601671bb43a06a6b1cdc
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _verification_report(overall, criteria):
    passed = overall == "pass"
    return {
        "component_id": "comp-w",
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0 if passed else None,
        "mutation_error": None,
        "mutation_threshold": 0.8 if passed else None,
        "mutation_mutants": 10 if passed else None,
        "mutation_killed": 10 if passed else None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def test_ac_loop_003_feedback_accumulates_failed_requirements(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    gen_log = logs / "generate.log"
    verify_log = logs / "verify.log"
    verify_counter = logs / "verify_counter.txt"

    reports = [
        _verification_report("fail", [
            {"id": "AC-W-003", "covers": "R-W-3", "kind": "compiled",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": {"message": "w3 failed"}},
            {"id": "AC-W-001", "covers": "R-W-1", "kind": "compiled",
             "result": "fail", "failure_origin": "test",
             "failure_detail": {"message": "w1 failed"}},
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "compiled",
             "result": "pass"},
        ]),
        _verification_report("fail", [
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "compiled",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": {"message": "secret detail"}},
        ]),
        _verification_report("pass", [
            {"id": "AC-W-001", "covers": "R-W-1", "kind": "compiled", "result": "pass"},
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "compiled", "result": "pass"},
            {"id": "AC-W-003", "covers": "R-W-3", "kind": "compiled", "result": "pass"},
        ]),
    ]

    generator_src = (
        "import json\n"
        "GEN_LOG = " + repr(str(gen_log)) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    with open(GEN_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({\n"
        "            'feedback': retry_feedback,\n"
        "            'all': repr((bundle, model, retry_feedback, repo_root, llm_backend)),\n"
        "        }) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-w',\n"
        "        'spec_bundle_hash': 'sha256:00',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'w.py': 'x = 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    surface_src = (
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        "import json\n"
        "import os\n"
        "REPORTS = " + repr(reports) + "\n"
        "COUNTER = " + repr(str(verify_counter)) + "\n"
        "VLOG = " + repr(str(verify_log)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = 0\n"
        "    if os.path.exists(COUNTER):\n"
        "        with open(COUNTER, encoding='utf-8') as f:\n"
        "            n = int(f.read().strip() or '0')\n"
        "    with open(COUNTER, 'w', encoding='utf-8') as f:\n"
        "        f.write(str(n + 1))\n"
        "    with open(VLOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': n + 1, 'component_id': component_id}) + '\\n')\n"
        "    return REPORTS[min(n, len(REPORTS) - 1)]\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    result = generation_loop.run_attempts(
        "comp-w",
        {"component_id": "comp-w"},
        repo_root,
        "mock-model",
        max_attempts=3,
        retry_feedback=["R-W-9", "R-W-9"],
    )

    lines = [json.loads(l) for l in gen_log.read_text(encoding="utf-8").splitlines() if l.strip()]
    feedbacks = [entry["feedback"] for entry in lines]
    assert feedbacks == [
        ["R-W-9"],
        ["R-W-3", "R-W-9"],
        ["R-W-2", "R-W-3", "R-W-9"],
    ]

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert [list(field(a, "failed_requirements")) for a in attempts] == [
        ["R-W-3"],
        ["R-W-2"],
        [],
    ]

    for entry in lines:
        assert "secret detail" not in entry["all"]
        assert "secret detail" not in json.dumps(entry["feedback"])