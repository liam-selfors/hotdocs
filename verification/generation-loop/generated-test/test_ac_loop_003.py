# hotdocs-criterion: sha256:86fb44e00e4ca6a33d5ec5ff478a6fcb47f12ea574d2616ce66f39379643da99
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


RECORD_CLASS_SRC = (
    "class _Record:\n"
    "    _fields = ()\n"
    "    def __init__(self, **kw):\n"
    "        for k in self._fields:\n"
    "            setattr(self, k, kw.get(k))\n"
    "    def to_dict(self):\n"
    "        return {k: getattr(self, k) for k in self._fields}\n"
    "    def __getitem__(self, k):\n"
    "        return getattr(self, k)\n"
    "    def get(self, k, default=None):\n"
    "        return getattr(self, k, default)\n"
    "\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _report(overall, criteria):
    passing = overall == "pass"
    requirement_results = {}
    for c in criteria:
        requirement_results[c["covers"]] = c["result"]
    return {
        "component_id": "comp-w",
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
        "mutation_score": 0.9 if passing else None,
        "mutation_error": None,
        "mutation_threshold": 0.8 if passing else None,
        "mutation_mutants": 10 if passing else None,
        "mutation_killed": 9 if passing else None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _build_repo(repo_root, logs):
    gen_log = logs / "generate.log"
    counter = logs / "verify_counter.txt"
    verify_log = logs / "verify.log"
    surface_log = logs / "surface.log"
    commit_log = logs / "commit.log"

    generator_src = (
        "import json\n"
        + RECORD_CLASS_SRC
        + "class GenerationResult(_Record):\n"
        "    _fields = ('component_id', 'spec_bundle_hash', 'model', 'prompt_version',\n"
        "               'cache_hit', 'files', 'model_call_error', 'refused', 'retry_feedback',\n"
        "               'mode', 'transcript_sha256', 'turns', 'tool_calls', 'isolation')\n"
        "\n"
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "LOG = " + repr(str(gen_log)) + "\n"
        "COMMIT_LOG = " + repr(str(commit_log)) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'feedback': retry_feedback,\n"
        "                            'args': repr((bundle, model, retry_feedback, repo_root, llm_backend))}) + '\\n')\n"
        "    return GenerationResult(\n"
        "        component_id='comp-w', spec_bundle_hash='sha256:abc', model=model,\n"
        "        prompt_version=PROMPT_VERSION, cache_hit=False,\n"
        "        files={'w.py': 'VALUE = 1\\n'}, model_call_error=None, refused=None,\n"
        "        retry_feedback=retry_feedback, mode='single', transcript_sha256=None,\n"
        "        turns=1, tool_calls=0, isolation=None)\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    with open(COMMIT_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('commit\\n')\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    surface_src = (
        RECORD_CLASS_SRC
        + "class SurfaceReport(_Record):\n"
        "    _fields = ('ok', 'findings')\n"
        "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "LOG = " + repr(str(surface_log)) + "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(repr(component_id) + '\\n')\n"
        "    return SurfaceReport(ok=True, findings=[])\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    reports = [
        _report("fail", [
            {"id": "AC-W-003", "covers": "R-W-3", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation"},
            {"id": "AC-W-001", "covers": "R-W-1", "kind": "generated-test",
             "result": "fail", "failure_origin": "test"},
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "generated-test",
             "result": "pass"},
        ]),
        _report("fail", [
            {"id": "AC-W-002", "covers": "R-W-2", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": {"message": "secret detail"}},
        ]),
        _report("pass", []),
    ]

    verifier_src = (
        "from pathlib import Path\n"
        + RECORD_CLASS_SRC
        + "class VerificationReport(_Record):\n"
        "    _fields = ('component_id', 'criteria', 'requirement_results', 'interface_drift',\n"
        "               'mutation_score', 'mutation_error', 'mutation_threshold',\n"
        "               'mutation_mutants', 'mutation_killed', 'mutation_survivors',\n"
        "               'assets', 'drivers', 'overall')\n"
        "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "COUNTER = " + repr(str(counter)) + "\n"
        "LOG = " + repr(str(verify_log)) + "\n"
        "REPORTS = " + repr(reports) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    p = Path(COUNTER)\n"
        "    n = int(p.read_text()) if p.exists() else 0\n"
        "    p.write_text(str(n + 1))\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(repr(component_id) + '\\n')\n"
        "    data = REPORTS[min(n, len(REPORTS) - 1)]\n"
        "    return VerificationReport(**data)\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    return gen_log, verify_log


def test_ac_loop_003_feedback_accumulates_failed_requirement_ids_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    gen_log, verify_log = _build_repo(repo_root, logs)

    result = generation_loop.run_attempts(
        "comp-w",
        {"component_id": "comp-w", "spec_bundle_hash": "sha256:abc"},
        repo_root,
        "mock-model",
        mode="single",
        max_attempts=3,
        retry_feedback=["R-W-9", "R-W-9"],
    )

    gen_lines = [json.loads(line) for line in gen_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    feedbacks = [entry["feedback"] for entry in gen_lines]
    assert feedbacks == [["R-W-9"], ["R-W-3", "R-W-9"], ["R-W-2", "R-W-3", "R-W-9"]]

    verify_calls = [line for line in verify_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(verify_calls) == 3

    attempts = field(result, "attempts")
    assert [a["failed_requirements"] for a in attempts] == [["R-W-3"], ["R-W-2"], []]
    assert [a["retry_feedback"] for a in attempts] == feedbacks

    for entry in gen_lines:
        assert "secret detail" not in entry["args"]
        assert "secret detail" not in json.dumps(entry["feedback"])
    assert "secret detail" not in gen_log.read_text(encoding="utf-8")