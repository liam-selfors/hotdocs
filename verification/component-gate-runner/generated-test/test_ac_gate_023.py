# hotdocs-criterion: sha256:51b447c3920db75acd95a0db10382216e2ad3d8243a7022a0ef14d292c8e2042
import json
from pathlib import Path

import component_gate_runner


COMMON = (
    "import json\n"
    "def _log(*parts):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(' '.join(str(p) for p in parts) + '\\n')\n"
    "def _vr(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-X-001', 'covers': 'R-X-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-X-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "def _ls(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "def _ss():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:01', 'dependency_code': 'sha256:02'}\n"
    "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
    "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:03', 'versions': {'python': '3.12.4'},\n"
    "                        'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id)\n"
    "    return _Key()\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id)\n"
    "    base = {'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
    "    if component_id == 'comp-foo':\n"
    "        base.update({'hit': True, 'reason': None, 'verification_report': _vr(component_id),\n"
    "                     'license_scan': _ls(component_id), 'secret_scan': _ss()})\n"
    "        return base\n"
    "    reason = 'hash formula differs' if component_id == 'comp-bar' else 'spec_bundle_hash differs'\n"
    "    base.update({'hit': False, 'reason': reason, 'verification_report': None,\n"
    "                 'license_scan': None, 'secret_scan': None})\n"
    "    return base\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id)\n"
    "    raise AssertionError('generation called')\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id)\n"
    "    raise AssertionError('generation called')\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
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

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id)\n"
    "    return _vr(component_id)\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id)\n"
    "    return _ls(component_id)\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _ss()\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return _ss()\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id)\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _setup(repo_root, log):
    prefix = "LOG = " + repr(str(log)) + "\n" + COMMON
    stand_ins = {
        "provenance-checker": PROVENANCE_CHECKER,
        "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
        "generation-loop": GENERATION_LOOP,
        "verifier-orchestrator": VERIFIER,
        "license-scanner": LICENSE,
        "secret-scanner": SECRET,
        "provenance-writer": WRITER,
        "provenance-tracker": TRACKER,
        "spec-reviewer": REVIEWER,
    }
    for slug, body in stand_ins.items():
        module = slug.replace("-", "_")
        _write(repo_root / "gen" / slug / (module + ".py"), prefix + body)

    for slug in ("foo", "bar", "baz"):
        _write(
            repo_root / "specs" / "components" / slug / "component.md",
            "---\n"
            "id: comp-" + slug + "\n"
            "title: " + slug.capitalize() + "\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "depends_on: []\n"
            "sealed: true\n"
            "source_path: legacy/" + slug + "/\n"
            "---\n"
            "\n"
            "# " + slug.capitalize() + "\n",
        )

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
    _write(repo_root / "gen" / "bar" / ".provenance.json", json.dumps(manifest))


def _log_lines(log):
    if not log.exists():
        return []
    return [line for line in log.read_text().splitlines() if line.strip()]


def _called(log, name):
    return any(line.split(" ")[0] == name for line in _log_lines(log))


def test_ac_gate_023(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _setup(repo_root, log)
    rr = "--repo-root=" + str(repo_root)

    # 1. Named components: comp-bar re-verified, comp-baz refused.
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "--reverify-only", "comp-bar", "comp-baz", "--model=m", rr]
    )
    out = capsys.readouterr().out
    assert code == 1, out
    lines = out.splitlines()
    expected = [
        "comp-bar: reverified",
        "comp-baz: reverify_refused",
        "miss: spec_bundle_hash differs",
        "run hotdocs generate comp-baz to regenerate it",
    ]
    positions = []
    for want in expected:
        assert want in lines, (want, out)
        start = positions[-1] + 1 if positions else 0
        assert want in lines[start:], (want, out)
        positions.append(lines.index(want, start))
    assert positions == sorted(positions)
    assert not _called(log, "assemble")
    assert not _called(log, "run_attempts")

    # 2. --all-stale
    log.write_text("")
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "--reverify-only", "--all-stale", "--model=m", rr]
    )
    out = capsys.readouterr().out
    assert code == 1, out
    lines = [line for line in out.splitlines() if line.strip()]
    assert not any(line.startswith("comp-foo:") for line in lines), out
    assert lines, out
    assert lines[-1] == "reverify-only: 1 reverified, 1 blocked, 1 current", out
    assert not _called(log, "assemble")
    assert not _called(log, "run_attempts")

    # 3. comp-bar alone passes.
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "--reverify-only", "comp-bar", "--model=m", rr]
    )
    out = capsys.readouterr().out
    assert code == 0, out

    # 4. Usage errors, detected before any check_provenance call.
    bad_argvs = [
        ["generate", "comp-bar", "comp-baz", "--model=m"],
        ["generate", "--all-stale", "--model=m"],
        ["generate", "--reverify-only", "--model=m"],
        ["generate", "--reverify-only", "--all-stale", "comp-bar", "--model=m"],
        ["generate", "--reverify-only", "comp-bar", "--max-attempts=2", "--model=m"],
    ]
    for argv in bad_argvs:
        log.write_text("")
        capsys.readouterr()
        code = component_gate_runner.main(argv + [rr])
        captured = capsys.readouterr()
        assert code == 2, (argv, captured.out, captured.err)
        assert not _called(log, "check_provenance"), (argv, _log_lines(log))