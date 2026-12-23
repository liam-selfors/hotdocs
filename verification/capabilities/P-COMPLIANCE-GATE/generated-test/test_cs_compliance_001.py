# hotdocs-criterion: sha256:db36b31a90d14c294aa6abaedd177128f9975244e21c94323161f5820b7d8d69
"""CS-COMPLIANCE-001: licensed-code risk never reaches main silently.

A run whose generation loop retries a failed attempt and then lands a
candidate matching a known-licensed-code fingerprint has its license scan
blocked. That result is written into the provenance manifest's
license_scan field and appears in the review packet built after the run.
A later, separate run whose scan is clean replaces the manifest's
license_scan, and its packet shows that clean result.
"""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import component_gate_runner
import license_scanner
import provenance_writer
import review_packet_builder
import secret_scanner


COMPONENT_ID = "comp-foo"
SLUG = "foo"
REFERENCE_ID = "ref-licensed-001"
BLOCK_THRESHOLD = 0.5
SPEC_HASH = "sha256:" + "a" * 64
SPEC_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
GATE_VERSIONS = {
    "license_scanner": "license_scanner@4.0.1+000000000000",
    "secret_scanner": "secret_scanner@4.0.0+stand-in",
}

LICENSED_CODE = "\n".join([
    "def compute_weighted_checksum(buffer_values, modulus_value):",
    "    running_total = 0",
    "    position_index = 0",
    "    for element_value in buffer_values:",
    "        running_total = (running_total * 31 + element_value * (position_index + 7)) % modulus_value",
    "        position_index = position_index + 1",
    "    return running_total",
    "",
    "",
    "def merge_sorted_sequences(left_sequence, right_sequence):",
    "    merged_output = []",
    "    left_cursor = 0",
    "    right_cursor = 0",
    "    while left_cursor < len(left_sequence) and right_cursor < len(right_sequence):",
    "        if left_sequence[left_cursor] <= right_sequence[right_cursor]:",
    "            merged_output.append(left_sequence[left_cursor])",
    "            left_cursor = left_cursor + 1",
    "        else:",
    "            merged_output.append(right_sequence[right_cursor])",
    "            right_cursor = right_cursor + 1",
    "    merged_output.extend(left_sequence[left_cursor:])",
    "    merged_output.extend(right_sequence[right_cursor:])",
    "    return merged_output",
    "",
])

DRAFT_CODE = "\n".join([
    "def checksum_draft(payload):",
    "    accumulator = 1",
    "    for piece in payload:",
    "        accumulator = accumulator ^ piece",
    "    if accumulator > 255:",
    "        accumulator = accumulator - 255",
    "    return accumulator",
    "",
])

CLEAN_CODE = "\n".join([
    "def greet_visitor(visitor_name):",
    "    message_text = 'Hello, ' + visitor_name",
    "    return message_text.upper()",
    "",
    "",
    "def tally_letters(phrase):",
    "    counts = dict()",
    "    for letter in phrase:",
    "        counts[letter] = counts.get(letter, 0) + 1",
    "    return counts",
    "",
])


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def window_hashes(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'""".*?"""', " ", text, flags=re.S)
    text = re.sub(r"'''.*?'''", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"#[^\n]*", " ", text)
    tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", text)]
    hashes = set()
    for i in range(len(tokens) - 8):
        joined = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(joined.encode("utf-8")).hexdigest())
    return hashes


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def log_header(log_path):
    return [
        "import json",
        "",
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def _log(entry):",
        "    with open(LOG, 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(entry, sort_keys=True) + '\\n')",
        "",
        "",
    ]


def provenance_checker_source(log_path):
    return "\n".join(log_header(log_path) + [
        "SPEC_HASH = " + repr(SPEC_HASH),
        "GATE_VERSIONS = " + repr(GATE_VERSIONS),
        "SPEC_PARTS = " + repr(SPEC_PARTS),
        "",
        "",
        "def current_sealed_key(component_id, repo_root):",
        "    _log({'module': 'provenance-checker', 'call': 'current_sealed_key'})",
        "    return None",
        "",
        "",
        "def current_provenance_key(component_id, repo_root):",
        "    _log({'module': 'provenance-checker', 'call': 'current_provenance_key'})",
        "    return {'spec_bundle_hash': SPEC_HASH, 'gate_versions': dict(GATE_VERSIONS),",
        "            'spec_bundle_parts': dict(SPEC_PARTS)}",
        "",
        "",
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):",
        "    _log({'module': 'provenance-checker', 'call': 'check_provenance'})",
        "    return {'component_id': component_id, 'hit': False, 'reason': 'no manifest',",
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,",
        "            'code_changes': [], 'notes': []}",
        "",
        "",
        "def check_sealed_provenance(component_id, repo_root):",
        "    _log({'module': 'provenance-checker', 'call': 'check_sealed_provenance'})",
        "    return {'component_id': component_id, 'hit': False, 'reason': 'no manifest', 'notes': []}",
        "",
    ])


def spec_bundle_assembler_source(log_path):
    return "\n".join(log_header(log_path) + [
        "def assemble(component_id, repo_root=None, mode='cold'):",
        "    _log({'module': 'spec-bundle-assembler', 'call': 'assemble', 'mode': mode})",
        "    return {'component_id': component_id, 'mode': mode,",
        "            'spec_bundle_hash': " + repr(SPEC_HASH) + ", 'files': {}}",
        "",
    ])


def spec_reviewer_source(log_path):
    return "\n".join(log_header(log_path) + [
        "def open_contradictions(component_id, repo_root):",
        "    _log({'module': 'spec-reviewer', 'call': 'open_contradictions'})",
        "    return []",
        "",
    ])


def generation_loop_source(log_path, control_path):
    return "\n".join(log_header(log_path) + [
        "from pathlib import Path",
        "",
        "CONTROL = " + repr(str(control_path)),
        "CODES = " + repr({"licensed": LICENSED_CODE, "draft": DRAFT_CODE, "clean": CLEAN_CODE}),
        "SPEC_HASH = " + repr(SPEC_HASH),
        "",
        "",
        "def _report(component_id, overall):",
        "    result = 'pass' if overall == 'pass' else 'fail'",
        "    return {'component_id': component_id, 'overall': overall,",
        "            'criteria': [{'criterion_id': 'AC-FOO-001', 'covers': ['R-FOO-001'],",
        "                          'kind': 'generated-test', 'result': result}],",
        "            'mutation_score': 1.0, 'assets': [], 'drivers': []}",
        "",
        "",
        "def make_closures(model, seed, repo_root, llm_backend):",
        "    _log({'module': 'generation-loop', 'call': 'make_closures'})",
        "    def test_author(bundle):",
        "        return {'model_call_error': None, 'file': None}",
        "    def judge(bundle):",
        "        return {'result': 'pass', 'rationale': 'stand-in'}",
        "    return test_author, judge",
        "",
        "",
        "def run_attempts(component_id, bundle, repo_root, model, mode='single', max_attempts=3,",
        "                 retry_feedback=None, seed=0, llm_backend=None,",
        "                 allow_unisolated_exec=False, on_attempt=None):",
        "    scenario = json.loads(Path(CONTROL).read_text(encoding='utf-8'))['scenario']",
        "    if scenario == 'licensed':",
        "        plan = [('draft', 'fail'), ('licensed', 'pass')]",
        "    else:",
        "        plan = [('clean', 'pass')]",
        "    slug = component_id[len('comp-'):]",
        "    rel = 'gen/' + slug + '/' + slug.replace('-', '_') + '.py'",
        "    feedback = sorted(set(retry_feedback or []))",
        "    attempts = []",
        "    generation_result = None",
        "    verification_report = None",
        "    surface_report = None",
        "    for index, (code_name, overall) in enumerate(plan, start=1):",
        "        code = CODES[code_name]",
        "        target = Path(repo_root) / rel",
        "        target.parent.mkdir(parents=True, exist_ok=True)",
        "        target.write_text(code, encoding='utf-8')",
        "        generation_result = {",
        "            'files': {rel: code}, 'model_call_error': None, 'refused': False,",
        "            'spec_bundle_hash': SPEC_HASH, 'model': model, 'prompt_version': 'v1',",
        "            'retry_feedback': list(feedback), 'mode': mode, 'transcript_sha256': None,",
        "            'turns': 1, 'tool_calls': 0, 'isolation': None}",
        "        surface_report = {'passed': True, 'findings': []}",
        "        verification_report = _report(component_id, overall)",
        "        failed = [] if overall == 'pass' else ['R-FOO-001']",
        "        attempt = {'number': index,",
        "                   'outcome': 'passed' if overall == 'pass' else 'verification_failed',",
        "                   'retry_feedback': list(feedback), 'error_category': None,",
        "                   'failed_requirements': failed, 'transcript_sha256': None}",
        "        attempts.append(attempt)",
        "        _log({'module': 'generation-loop', 'call': 'attempt', 'number': index,",
        "              'code': code_name, 'overall': overall})",
        "        if on_attempt is not None:",
        "            on_attempt(attempt, generation_result, verification_report)",
        "        feedback = sorted(set(feedback) | set(failed))",
        "        if overall == 'pass':",
        "            break",
        "    passed = verification_report is not None and verification_report['overall'] == 'pass'",
        "    return {'passed': passed, 'stop_reason': 'passed' if passed else 'max_attempts',",
        "            'attempts': attempts, 'generation_result': generation_result,",
        "            'verification_report': verification_report, 'surface_report': surface_report}",
        "",
    ])


def provenance_tracker_source(log_path, repo_root):
    return "\n".join(log_header(log_path) + [
        "from pathlib import Path",
        "",
        "REPO_ROOT = " + repr(str(repo_root)),
        "",
        "",
        "def write_attempt_record(component_id, generation_result, verification_report,",
        "                         spec_bundle_hash, repo_root):",
        "    overall = None if verification_report is None else verification_report['overall']",
        "    _log({'module': 'provenance-tracker', 'call': 'write_attempt_record',",
        "          'overall': overall, 'files': sorted(generation_result['files'])})",
        "",
        "",
        "def check_readiness(*args, **kwargs):",
        "    root = Path(REPO_ROOT)",
        "    components = {}",
        "    comp_dir = root / 'specs' / 'components'",
        "    for spec_dir in sorted(p for p in comp_dir.iterdir() if p.is_dir()):",
        "        slug = spec_dir.name",
        "        cid = 'comp-' + slug",
        "        manifest_path = root / 'gen' / slug / '.provenance.json'",
        "        manifest = None",
        "        if manifest_path.is_file():",
        "            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))",
        "        components[cid] = {",
        "            'component_id': cid,",
        "            'ready': manifest is not None,",
        "            'status': 'verified' if manifest is not None else 'missing',",
        "            'provenance_hit': False if manifest is None else manifest['provenance_hit'],",
        "            'verification_report': None if manifest is None else manifest['verification_report'],",
        "            'verification': None if manifest is None else manifest['verification_report'],",
        "            'license_scan': None if manifest is None else manifest['license_scan'],",
        "            'secret_scan': None if manifest is None else manifest['secret_scan'],",
        "            'screenshots': [],",
        "        }",
        "    _log({'module': 'provenance-tracker', 'call': 'check_readiness',",
        "          'license_blocked': {k: (v['license_scan'] or {}).get('blocked')",
        "                              for k, v in components.items()}})",
        "    return {'ready': True, 'overall': 'pass', 'blocking': [],",
        "            'components': components, 'capabilities': {}}",
        "",
    ])


def secret_scanner_source(log_path):
    return "\n".join(log_header(log_path) + [
        "import dataclasses",
        "",
        "GATE_VERSION = " + repr(GATE_VERSIONS["secret_scanner"]),
        "",
        "",
        "class AllowlistInvalidError(Exception):",
        "    pass",
        "",
        "",
        "@dataclasses.dataclass",
        "class SecretScanResult:",
        "    scope: str",
        "    gate_version: str",
        "    flagged: bool",
        "    matches: list",
        "    allowed: list",
        "    digests: list",
        "    unused_allowlist_entries: list",
        "    notified: bool",
        "    notification_delivery_error: object",
        "    cache_hit: bool",
        "",
        "    def to_dict(self):",
        "        return dataclasses.asdict(self)",
        "",
        "",
        "def scan(repo_root):",
        "    _log({'module': 'secret-scanner', 'call': 'scan'})",
        "    return SecretScanResult('full', GATE_VERSION, False, [], [], [], [], False, None, False)",
        "",
        "",
        "def scan_files(paths, repo_root=None):",
        "    return SecretScanResult('precommit', GATE_VERSION, False, [], [], [], [], False, None, False)",
        "",
        "",
        "def gate_version(repo_root):",
        "    return GATE_VERSION",
        "",
        "",
        "def propose(repo_root):",
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}",
        "",
    ])


def cache_manager_source(log_path):
    return "\n".join(log_header(log_path) + [
        "class CacheKey:",
        "    def __init__(self, spec_bundle_hash=None, gate_inputs_hash=None, gate_version=None,",
        "                 model_pin=None):",
        "        self.spec_bundle_hash = spec_bundle_hash",
        "        self.gate_inputs_hash = gate_inputs_hash",
        "        self.gate_version = gate_version",
        "        self.model_pin = model_pin",
        "",
        "",
        "class CachedResult:",
        "    def __init__(self, gate_type=None, payload=None, stored_at=None):",
        "        self.gate_type = gate_type",
        "        self.payload = payload",
        "        self.stored_at = stored_at",
        "",
        "",
        "class Miss:",
        "    def __init__(self, reason='not found'):",
        "        self.reason = reason",
        "        self.payload = None",
        "",
        "",
        "def get(cache_key, repo_root=None):",
        "    _log({'module': 'cache-manager', 'call': 'get'})",
        "    return Miss()",
        "",
        "",
        "def put(cache_key, cached_result, repo_root=None):",
        "    _log({'module': 'cache-manager', 'call': 'put'})",
        "    return None",
        "",
    ])


def build_fixture(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    control_path = tmp_path / "control.json"
    corpus_path = tmp_path / "corpus.json"
    repo_root.mkdir()
    log_path.write_text("", encoding="utf-8")

    write(repo_root / "specs" / "components" / SLUG / "component.md", "\n".join([
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "---",
        "",
        "# Foo",
        "",
        "Foo computes checksums.",
        "",
    ]))
    write(repo_root / "specs" / "components" / SLUG / "requirements" / "R-FOO-001.md", "\n".join([
        "# R-FOO-001",
        "",
        "Foo MUST compute a checksum of its input.",
        "",
    ]))
    write(repo_root / "specs" / "components" / SLUG / "acceptance" / "AC-FOO-001.md", "\n".join([
        "# AC-FOO-001",
        "",
        "Covers: R-FOO-001",
        "Kind: generated-test",
        "",
        "```gherkin",
        "Given an input",
        "When foo computes its checksum",
        "Then a number is returned",
        "```",
        "",
    ]))

    gen = repo_root / "gen"
    write(gen / "provenance-checker" / "provenance_checker.py", provenance_checker_source(log_path))
    write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", spec_bundle_assembler_source(log_path))
    write(gen / "spec-reviewer" / "spec_reviewer.py", spec_reviewer_source(log_path))
    write(gen / "generation-loop" / "generation_loop.py", generation_loop_source(log_path, control_path))
    write(gen / "provenance-tracker" / "provenance_tracker.py", provenance_tracker_source(log_path, repo_root))
    write(gen / "secret-scanner" / "secret_scanner.py", secret_scanner_source(log_path))
    write(gen / "cache-manager" / "cache_manager.py", cache_manager_source(log_path))

    corpus = {
        "corpus_version": 1,
        "block_threshold": BLOCK_THRESHOLD,
        "entries": [{
            "reference_id": REFERENCE_ID,
            "license_family": "GPL",
            "risk_tier": "high",
            "hashes": sorted(window_hashes(LICENSED_CODE)),
        }],
    }
    corpus_path.write_text(json.dumps(corpus), encoding="utf-8")

    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    })
    try:
        subprocess.run(["git", "init", "-q"], cwd=repo_root, env=env, check=False)
        subprocess.run(["git", "add", "-A"], cwd=repo_root, env=env, check=False)
        subprocess.run(["git", "commit", "-q", "-m", "fixture"], cwd=repo_root, env=env, check=False)
    except OSError:
        pass

    return repo_root, log_path, control_path, corpus_path


def read_log(log_path):
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def read_manifests(repo_root):
    manifests = []
    for base in ("gen", "verification"):
        path = repo_root / base / SLUG / ".provenance.json"
        assert path.is_file(), "missing manifest " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def license_entries_for(packet):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    return [e for e in entries if field(e, "component_id") == COMPONENT_ID]


def run_gates(repo_root):
    return component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "stand-in:model")


def test_cs_compliance_001_licensed_code_blocked_recorded_and_surfaced(tmp_path, monkeypatch):
    repo_root, log_path, control_path, corpus_path = build_fixture(tmp_path)
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.chdir(repo_root)

    # ---- Run 1: a failed attempt, then a candidate matching licensed code ----
    control_path.write_text(json.dumps({"scenario": "licensed"}), encoding="utf-8")
    result = run_gates(repo_root)

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert field(attempts[0], "outcome") == "verification_failed"
    assert field(attempts[1], "outcome") == "passed"

    records = [e for e in read_log(log_path) if e.get("call") == "write_attempt_record"]
    assert [r["overall"] for r in records] == ["fail", "pass"]

    scan = field(result, "license_scan")
    assert field(scan, "evaluated") is True
    assert field(scan, "blocked") is True, "merge must be blocked by the license scan"
    assert field(scan, "similarity_score") >= field(scan, "block_threshold")
    assert REFERENCE_ID in [field(m, "reference_id") for m in field(scan, "matches")]

    for manifest in read_manifests(repo_root):
        recorded = manifest["license_scan"]
        assert recorded["blocked"] is True
        assert recorded["evaluated"] is True
        assert recorded["similarity_score"] == field(scan, "similarity_score")
        assert REFERENCE_ID in [m["reference_id"] for m in recorded["matches"]]
        assert manifest["attempts"] == 2
        assert manifest["attempt_history"][0]["outcome"] == "verification_failed"

    readiness_before = len([e for e in read_log(log_path) if e.get("call") == "check_readiness"])
    packet = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    readiness_calls = [e for e in read_log(log_path) if e.get("call") == "check_readiness"]
    assert len(readiness_calls) > readiness_before

    entries = license_entries_for(packet)
    assert entries, "the license finding must appear in the review packet"
    flagged = [e for e in entries if field(field(e, "result"), "blocked") is True]
    assert flagged
    packet_result = field(flagged[0], "result")
    assert field(packet_result, "similarity_score") == field(scan, "similarity_score")
    assert REFERENCE_ID in [field(m, "reference_id") for m in field(packet_result, "matches")]

    # ---- Run 2: a later, separate run whose scan is clean ----
    control_path.write_text(json.dumps({"scenario": "clean"}), encoding="utf-8")
    result2 = run_gates(repo_root)

    scan2 = field(result2, "license_scan")
    assert field(scan2, "evaluated") is True
    assert field(scan2, "blocked") is False
    assert field(scan2, "similarity_score") < field(scan2, "block_threshold")

    for manifest in read_manifests(repo_root):
        recorded = manifest["license_scan"]
        assert recorded["blocked"] is False
        assert recorded["evaluated"] is True
        assert recorded["similarity_score"] == field(scan2, "similarity_score")
        assert REFERENCE_ID not in [m["reference_id"] for m in recorded["matches"]
                                    if m["score"] >= BLOCK_THRESHOLD]

    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    entries2 = license_entries_for(packet2)
    assert not [e for e in entries2 if field(field(e, "result"), "blocked") is True], \
        "the clean run's packet must not show the earlier blocked result"
    for entry in entries2:
        assert field(field(entry, "result"), "similarity_score") == field(scan2, "similarity_score")