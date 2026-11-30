# hotdocs-criterion: sha256:5d96003e57cab2c4857b7e409d59e457b5b3620d7566520a8312bc346dadd23a
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFY_REPORTS = [
    {
        "overall": "fail",
        "criteria": [
            {"id": "AC-W-003", "covers": "R-W-3", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation"},
            {"id": "AC-W-001", "covers": "R-W-1", "kind": "generated-test",
             "result": "fail", "failure_origin": "test"},
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "generated-test",
             "result": "pass"},
        ],
    },
    {
        "overall": "fail",
        "criteria": [
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": {"message": "secret detail"}},
        ],
    },
    {
        "overall": "pass",
        "criteria": [],
    },
]


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root, gen_log, verify_counter, verify_log, surface_log):
    generator_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(gen_log)) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    entry = {\n"
        "        'feedback': list(retry_feedback) if retry_feedback is not None else None,\n"
        "        'repr': repr((bundle, model, retry_feedback, repo_root, llm_backend)),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'x = 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': list(retry_feedback) if retry_feedback is not None else None,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    surface_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(surface_log)) + "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verifier_src = (
        "import json\n"
        "import os\n"
        "\n"
        "COUNTER = " + repr(str(verify_counter)) + "\n"
        "LOG = " + repr(str(verify_log)) + "\n"
        "REPORTS = " + repr(VERIFY_REPORTS) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = 0\n"
        "    if os.path.exists(COUNTER):\n"
        "        with open(COUNTER, encoding='utf-8') as fh:\n"
        "            n = int(fh.read().strip() or '0')\n"
        "    with open(COUNTER, 'w', encoding='utf-8') as fh:\n"
        "        fh.write(str(n + 1))\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': n + 1, 'component_id': component_id}) + '\\n')\n"
        "    spec = REPORTS[min(n, len(REPORTS) - 1)]\n"
        "    criteria = [dict(c) for c in spec['criteria']]\n"
        "    req = {}\n"
        "    for c in criteria:\n"
        "        req[c['covers']] = c['result']\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': criteria,\n"
        "        'requirement_results': req,\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': None,\n"
        "        'mutation_error': None,\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': spec['overall'],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)


def test_ac_loop_003_feedback_accumulates_only_implementation_failures(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    gen_log = logs / "generate.jsonl"
    verify_counter = logs / "verify_count.txt"
    verify_log = logs / "verify.jsonl"
    surface_log = logs / "surface.jsonl"

    _build_fixture(repo_root, gen_log, verify_counter, verify_log, surface_log)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64}

    result = generation_loop.run_attempts(
        "comp-widget",
        bundle,
        repo_root,
        "mock-model",
        max_attempts=3,
        retry_feedback=["R-W-9", "R-W-9"],
    )

    # The feedback arguments generate received.
    assert gen_log.is_file(), "generate stand-in was never called"
    lines = [ln for ln in gen_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    entries = [json.loads(ln) for ln in lines]
    received = [e["feedback"] for e in entries]
    assert received == [
        ["R-W-9"],
        ["R-W-3", "R-W-9"],
        ["R-W-2", "R-W-3", "R-W-9"],
    ]

    # The attempts' failed_requirements.
    attempts = field(result, "attempts")
    failed = [list(field(a, "failed_requirements")) for a in attempts]
    assert failed == [["R-W-3"], ["R-W-2"], []]

    # "secret detail" appears in no recorded generate argument.
    for e in entries:
        assert "secret detail" not in e["repr"]
        assert "secret detail" not in json.dumps(e["feedback"])
    assert "secret detail" not in gen_log.read_text(encoding="utf-8")