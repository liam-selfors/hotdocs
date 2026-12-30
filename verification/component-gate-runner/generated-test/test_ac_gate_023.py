# hotdocs-criterion: sha256:8baf655686f641e3747de409ee1426a06a0e0b329a473937d4f20571749d53be
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "class R(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
        "    def to_dict(self):\n"
        "        return dict(self)\n"
        "def _log(*parts):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(' '.join(str(p) for p in parts) + '\\n')\n"
        "def V(cid):\n"
        "    return R(component_id=cid, criteria=[], requirement_results={},\n"
        "             interface_drift=False, interface_drift_findings=[],\n"
        "             mutation_score=1.0, mutation_error=None, mutation_threshold=0.8,\n"
        "             mutation_mutants=10, mutation_killed=10, mutation_survivors=[],\n"
        "             assets=[], drivers=[], containment='contained by the caller',\n"
        "             overall='pass')\n"
        "def L(cid):\n"
        "    return R(component_id=cid, gate_version='ls@1', evaluated=False,\n"
        "             reason='no-reference-corpus', similarity_score=None,\n"
        "             block_threshold=None, blocked=False, matches=[], notified=False,\n"
        "             notification_delivery_error=None, cache_hit=False)\n"
        "def S():\n"
        "    return R(scope='full', gate_version='ss@1', flagged=False, matches=[],\n"
        "             allowed=[], digests=[], unused_allowlist_entries=[], notified=False,\n"
        "             notification_delivery_error=None, cache_hit=False)\n"
    )


PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id)\n"
    "    return R(spec_bundle_hash='sha256:h',\n"
    "             spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "             gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "             indirect_code={}, testing_hash='sha256:e')\n"
    "def _miss(reason):\n"
    "    return R(hit=False, reason=reason, verification_report=None,\n"
    "             license_scan=None, secret_scan=None, environment_changes=[],\n"
    "             environment_error=None, code_changes=[], notes=[])\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id)\n"
    "    if component_id == 'comp-foo':\n"
    "        return R(hit=True, reason=None, verification_report=V(component_id),\n"
    "                 license_scan=L(component_id), secret_scan=S(),\n"
    "                 environment_changes=[], environment_error=None,\n"
    "                 code_changes=[], notes=[])\n"
    "    if component_id == 'comp-bar':\n"
    "        return _miss('hash formula differs')\n"
    "    if component_id == 'comp-baz':\n"
    "        return _miss('spec_bundle_hash differs')\n"
    "    return _miss('no manifest')\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id)\n"
    "    return R(hit=False, sealed=False, reason='not_sealed', verification_report=None,\n"
    "             license_scan=None, secret_scan=None, owners=None, source_hash=None,\n"
    "             written_at=None)\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id)\n"
    "    raise AssertionError('generation called')\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id, criterion_id)\n"
    "    return R(component_id=component_id, criterion_id=criterion_id, covers='',\n"
    "             criterion_text='', requirement_text='', interface='', glossary='',\n"
    "             dependency_interfaces={}, testing='', fixtures={})\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id)\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id)\n"
    "    raise AssertionError('generation called')\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id)\n"
    "    return V(component_id)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id)\n"
    "    return L(component_id)\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return S()\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = S()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id)\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


STAND_INS = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
    "provenance-tracker": PROVENANCE_TRACKER,
    "spec-reviewer": SPEC_REVIEWER,
}


def _component_md(slug):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
    )


def build_repo(base):
    repo_root = base / "repo"
    repo_root.mkdir(parents=True)
    log_path = base / "calls.log"
    log_path.write_text("")
    prelude = _prelude(log_path)
    for slug, body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (slug.replace("-", "_") + ".py")).write_text(prelude + body)
    for slug in ("foo", "bar", "baz"):
        d = repo_root / "specs" / "components" / slug
        d.mkdir(parents=True)
        (d / "component.md").write_text(_component_md(slug))
    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
    }
    bar_gen = repo_root / "gen" / "bar"
    bar_gen.mkdir(parents=True, exist_ok=True)
    (bar_gen / ".provenance.json").write_text(json.dumps(manifest))
    return repo_root, log_path


def read_calls(log_path):
    return [line.split(" ") for line in log_path.read_text().splitlines() if line.strip()]


def assert_in_order(lines, expected):
    pos = -1
    for item in expected:
        found = None
        for i in range(pos + 1, len(lines)):
            if lines[i] == item:
                found = i
                break
        assert found is not None, (item, lines)
        pos = found


def test_reverify_only_named_components(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar", "comp-baz",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    assert code == 1
    lines = out.splitlines()
    assert_in_order(lines, [
        "comp-bar: reverified",
        "comp-baz: reverify_refused",
        "miss: spec_bundle_hash differs",
        "run hotdocs generate comp-baz to regenerate it",
    ])
    names = [c[0] for c in read_calls(log_path)]
    assert "assemble" not in names
    assert "run_attempts" not in names


def test_reverify_only_all_stale(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "--all-stale",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    assert code == 1
    lines = [line for line in out.splitlines() if line.strip()]
    assert not any(line.startswith("comp-foo:") for line in lines), lines
    assert lines, out
    assert lines[-1] == "reverify-only: 1 reverified, 1 blocked, 1 current"
    names = [c[0] for c in read_calls(log_path)]
    assert "assemble" not in names
    assert "run_attempts" not in names


def test_reverify_only_single_passing_component(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    capsys.readouterr()
    assert code == 0
    names = [c[0] for c in read_calls(log_path)]
    assert "assemble" not in names
    assert "run_attempts" not in names


@pytest.mark.parametrize("argv", [
    ["generate", "comp-bar", "comp-baz", "--model=m"],
    ["generate", "--all-stale", "--model=m"],
    ["generate", "--reverify-only", "--model=m"],
    ["generate", "--reverify-only", "--all-stale", "comp-bar", "--model=m"],
    ["generate", "--reverify-only", "comp-bar", "--max-attempts=2", "--model=m"],
])
def test_usage_errors_before_any_check(tmp_path, capsys, argv):
    repo_root, log_path = build_repo(tmp_path)
    capsys.readouterr()
    code = component_gate_runner.main(list(argv) + ["--repo-root=" + str(repo_root)])
    capsys.readouterr()
    assert code == 2
    names = [c[0] for c in read_calls(log_path)]
    assert "check_provenance" not in names, names