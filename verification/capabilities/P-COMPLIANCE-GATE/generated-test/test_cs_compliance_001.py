# hotdocs-criterion: sha256:f9f0434c5005e040c0cde70ed5825e33a5f2f2d9a21c565003e4e02fa22ab3bf
"""CS-COMPLIANCE-001: a licensed-code match blocks the merge, is written into
the provenance manifest's license_scan field whatever the outcome, and shows
up in the review packet built after the run, also after a retried attempt;
a later clean run replaces the manifest's license_scan and its packet shows
the clean result."""

import hashlib
import json
import re
import urllib.request
from pathlib import Path

import component_gate_runner
import license_scanner
import provenance_writer
import review_packet_builder
import secret_scanner


COMPONENT_ID = "comp-licensed-widget"
SLUG = "licensed-widget"
KEY_HASH = "sha256:" + "a" * 64

LICENSED_CODE = (
    "def gnu_quicksort_partition(sequence_items, lower_bound, upper_bound):\n"
    "    pivot_value = sequence_items[upper_bound]\n"
    "    store_index = lower_bound - 1\n"
    "    for scan_index in range(lower_bound, upper_bound):\n"
    "        if sequence_items[scan_index] <= pivot_value:\n"
    "            store_index = store_index + 1\n"
    "            sequence_items[store_index], sequence_items[scan_index] = "
    "sequence_items[scan_index], sequence_items[store_index]\n"
    "    sequence_items[store_index + 1], sequence_items[upper_bound] = "
    "sequence_items[upper_bound], sequence_items[store_index + 1]\n"
    "    return store_index + 1\n"
)

DRAFT_CODE = "def widget_draft(values):\n    return values\n"

CLEAN_CODE = (
    "def widget_total(widget_prices):\n"
    "    running_sum = 0\n"
    "    for price_entry in widget_prices:\n"
    "        running_sum = running_sum + price_entry\n"
    "    return running_sum\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(value):
    if value is None or isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return dict(vars(value))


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
    return sorted(hashes)


# ---------------------------------------------------------------- fakes

COMMON = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
)

PROVENANCE_CHECKER_BODY = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'call': 'current_sealed_key'})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'call': 'current_provenance_key'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': KEY_HASH,\n"
    "        'gate_versions': {'compiler': '1.0.0', 'license_scanner': 'stand-in'},\n"
    "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64,\n"
    "                              'dependency_code': 'sha256:' + 'c' * 64},\n"
    "    }\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,\n"
    "                     spec_bundle_parts=None):\n"
    "    _log({'call': 'check_provenance'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'hit': False,\n"
    "        'reason': 'spec changed',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "    }\n"
)

SPEC_BUNDLE_ASSEMBLER_BODY = (
    "def assemble(component_id, repo_root=None, mode='cold'):\n"
    "    _log({'call': 'assemble', 'mode': mode})\n"
    "    return {'component_id': component_id, 'mode': mode, 'files': {},\n"
    "            'spec_bundle_hash': KEY_HASH}\n"
)

GENERATION_LOOP_BODY = (
    "def make_closures(model, seed, repo_root, llm_backend):\n"
    "    _log({'call': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': 'stand-in'}\n"
    "    return test_author, judge\n"
    "\n"
    "def _generation_result(component_id, model, mode, code, feedback):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'files': {'impl.py': code},\n"
    "        'spec_bundle_hash': KEY_HASH,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v1',\n"
    "        'retry_feedback': list(feedback),\n"
    "        'mode': mode,\n"
    "        'generator_version': 'generator@3.0.0+v11',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "        'model_call_error': None,\n"
    "        'refused': False,\n"
    "    }\n"
    "\n"
    "def _report(component_id, overall):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'overall': overall,\n"
    "        'criteria': [{'criterion_id': 'AC-WIDGET-001', 'covers': ['R-WIDGET-001'],\n"
    "                      'result': overall}],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "    }\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, mode='single',\n"
    "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    phase = Path(PHASE_FILE).read_text().strip()\n"
    "    slug = component_id[len('comp-'):]\n"
    "    target = Path(repo_root) / 'gen' / slug / 'impl.py'\n"
    "    target.parent.mkdir(parents=True, exist_ok=True)\n"
    "    if phase == 'licensed':\n"
    "        plan = [(DRAFT_CODE, 'fail'), (LICENSED_CODE, 'pass')]\n"
    "    else:\n"
    "        plan = [(CLEAN_CODE, 'pass')]\n"
    "    feedback = sorted(set(retry_feedback or []))\n"
    "    attempts = []\n"
    "    generation_result = None\n"
    "    verification_report = None\n"
    "    for number, (code, overall) in enumerate(plan, start=1):\n"
    "        target.write_text(code)\n"
    "        generation_result = _generation_result(component_id, model, mode, code, feedback)\n"
    "        verification_report = _report(component_id, overall)\n"
    "        entry = {\n"
    "            'number': number,\n"
    "            'outcome': 'passed' if overall == 'pass' else 'verification_failed',\n"
    "            'retry_feedback': list(feedback),\n"
    "            'error_category': None,\n"
    "            'failed_requirements': [] if overall == 'pass' else ['R-WIDGET-001'],\n"
    "            'transcript_sha256': None,\n"
    "        }\n"
    "        attempts.append(entry)\n"
    "        _log({'call': 'run_attempts.attempt', 'phase': phase, 'number': number})\n"
    "        if on_attempt is not None:\n"
    "            on_attempt(entry, generation_result, verification_report)\n"
    "        if overall != 'pass':\n"
    "            feedback = sorted(set(feedback + ['R-WIDGET-001']))\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': attempts,\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': verification_report,\n"
    "        'surface_report': {'ok': True, 'missing': []},\n"
    "    }\n"
)

PROVENANCE_TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    overall = None\n"
    "    if verification_report is not None:\n"
    "        overall = verification_report['overall'] if isinstance(verification_report, dict) \\\n"
    "            else getattr(verification_report, 'overall')\n"
    "    _log({'call': 'write_attempt_record', 'overall': overall,\n"
    "          'spec_bundle_hash': spec_bundle_hash})\n"
    "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
    "    d.mkdir(parents=True, exist_ok=True)\n"
    "    n = len(list(d.iterdir())) + 1\n"
    "    (d / ('attempt-' + str(n) + '.json')).write_text(json.dumps({'number': n}))\n"
    "\n"
    "def check_readiness(*args, **kwargs):\n"
    "    path = Path(REPO_ROOT) / 'gen' / SLUG / '.provenance.json'\n"
    "    manifest = json.loads(path.read_text()) if path.is_file() else {}\n"
    "    license_scan = manifest.get('license_scan')\n"
    "    _log({'call': 'check_readiness',\n"
    "          'license_blocked': (license_scan or {}).get('blocked')})\n"
    "    blocked = bool((license_scan or {}).get('blocked'))\n"
    "    entry = {\n"
    "        'component_id': COMPONENT_ID,\n"
    "        'ready': not blocked,\n"
    "        'provenance_hit': manifest.get('provenance_hit', False),\n"
    "        'verification_report': manifest.get('verification_report'),\n"
    "        'license_scan': license_scan,\n"
    "        'secret_scan': manifest.get('secret_scan'),\n"
    "        'screenshots': [],\n"
    "    }\n"
    "    return {'ready': not blocked, 'components': {COMPONENT_ID: entry},\n"
    "            'capabilities': {}}\n"
)

SECRET_SCANNER_BODY = (
    "from dataclasses import dataclass, field\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "@dataclass\n"
    "class SecretScanResult:\n"
    "    scope: str = 'full'\n"
    "    gate_version: str = 'secret_scanner@3.1.0+detect-secrets.1.5.0'\n"
    "    flagged: bool = False\n"
    "    matches: list = field(default_factory=list)\n"
    "    allowed: list = field(default_factory=list)\n"
    "    unused_allowlist_entries: list = field(default_factory=list)\n"
    "    notified: bool = False\n"
    "    notification_delivery_error: object = None\n"
    "    cache_hit: bool = False\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {\n"
    "            'scope': self.scope, 'gate_version': self.gate_version,\n"
    "            'flagged': self.flagged, 'matches': list(self.matches),\n"
    "            'allowed': list(self.allowed),\n"
    "            'unused_allowlist_entries': list(self.unused_allowlist_entries),\n"
    "            'notified': self.notified,\n"
    "            'notification_delivery_error': self.notification_delivery_error,\n"
    "            'cache_hit': self.cache_hit,\n"
    "        }\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log({'call': 'secret_scan'})\n"
    "    return SecretScanResult()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return SecretScanResult(scope='precommit')\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@3.1.0+detect-secrets.1.5.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

CACHE_MANAGER_BODY = (
    "from dataclasses import dataclass\n"
    "\n"
    "@dataclass(frozen=True)\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: object = None\n"
    "    gate_inputs_hash: object = None\n"
    "    gate_version: object = None\n"
    "    model_pin: object = None\n"
    "\n"
    "@dataclass\n"
    "class CachedResult:\n"
    "    gate_type: object = None\n"
    "    payload: object = None\n"
    "    stored_at: object = None\n"
    "\n"
    "def get(cache_key, repo_root=None):\n"
    "    _log({'call': 'cache_get'})\n"
    "    return None\n"
    "\n"
    "def put(cache_key, cached_result, repo_root=None):\n"
    "    _log({'call': 'cache_put'})\n"
    "    return None\n"
)


def write_fake(repo_root, slug, header, body):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(header + COMMON + body)


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    control = tmp_path / "control"
    repo_root.mkdir()
    control.mkdir()
    log = control / "calls.log"
    log.write_text("")
    phase_file = control / "phase.txt"

    header = (
        "LOG = " + repr(str(log)) + "\n"
        "PHASE_FILE = " + repr(str(phase_file)) + "\n"
        "REPO_ROOT = " + repr(str(repo_root)) + "\n"
        "COMPONENT_ID = " + repr(COMPONENT_ID) + "\n"
        "SLUG = " + repr(SLUG) + "\n"
        "KEY_HASH = " + repr(KEY_HASH) + "\n"
        "LICENSED_CODE = " + repr(LICENSED_CODE) + "\n"
        "DRAFT_CODE = " + repr(DRAFT_CODE) + "\n"
        "CLEAN_CODE = " + repr(CLEAN_CODE) + "\n"
    )
    write_fake(repo_root, "provenance-checker", header, PROVENANCE_CHECKER_BODY)
    write_fake(repo_root, "spec-bundle-assembler", header, SPEC_BUNDLE_ASSEMBLER_BODY)
    write_fake(repo_root, "generation-loop", header, GENERATION_LOOP_BODY)
    write_fake(repo_root, "provenance-tracker", header, PROVENANCE_TRACKER_BODY)
    write_fake(repo_root, "secret-scanner", header, SECRET_SCANNER_BODY)
    write_fake(repo_root, "cache-manager", header, CACHE_MANAGER_BODY)

    # Minimal spec corpus for the component.
    comp_dir = repo_root / "specs" / "components" / SLUG
    (comp_dir / "requirements").mkdir(parents=True)
    (comp_dir / "acceptance").mkdir(parents=True)
    (comp_dir / "interface").mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Licensed Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Licensed Widget\n"
        "\n"
        "Sums widget prices.\n"
    )
    (comp_dir / "requirements" / "R-WIDGET-001.md").write_text(
        "# R-WIDGET-001\n\nThe widget sums its prices.\n"
    )
    (comp_dir / "acceptance" / "AC-WIDGET-001.md").write_text(
        "# AC-WIDGET-001\n\nCovers: R-WIDGET-001\n\nGiven prices, the total is their sum.\n"
    )

    # Reference corpus fingerprinting the licensed code.
    corpus = {
        "corpus_version": 1,
        "block_threshold": 0.70,
        "entries": [
            {
                "reference_id": "ref-licensed-001",
                "license_family": "GPL-3.0",
                "risk_tier": "high",
                "hashes": window_hashes(LICENSED_CODE),
            }
        ],
    }
    corpus_path = control / "licensed-corpus.json"
    corpus_path.write_text(json.dumps(corpus))
    return repo_root, log, phase_file, corpus_path


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def license_entries_for(packet, component_id):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    return [e for e in entries if field(e, "component_id") == component_id]


def test_cs_compliance_001_license_block_recorded_and_surfaced(tmp_path, monkeypatch):
    assert len(window_hashes(LICENSED_CODE)) > 10
    assert not set(window_hashes(CLEAN_CODE)) & set(window_hashes(LICENSED_CODE))

    repo_root, log, phase_file, corpus_path = build_repo(tmp_path)
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    def no_network(*args, **kwargs):
        raise AssertionError("no webhook is configured; nothing may be POSTed")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)

    manifest_path = repo_root / "gen" / SLUG / ".provenance.json"

    # ---------------- run 1: a retried attempt, then a licensed candidate
    phase_file.write_text("licensed")
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "anthropic:claude-sonnet-5"
    )

    calls = read_log(log)
    attempt_calls = [c for c in calls if c["call"] == "run_attempts.attempt"]
    assert [c["number"] for c in attempt_calls] == [1, 2]
    records = [c for c in calls if c["call"] == "write_attempt_record"]
    assert [r["overall"] for r in records] == ["fail", "pass"]
    assert all(r["spec_bundle_hash"] == KEY_HASH for r in records)

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert field(attempts[0], "outcome") == "verification_failed"
    assert field(attempts[1], "outcome") == "passed"

    # The merge is blocked by the license scan.
    scan1 = as_plain(field(result, "license_scan"))
    assert scan1["evaluated"] is True
    assert scan1["blocked"] is True
    assert scan1["similarity_score"] >= scan1["block_threshold"]
    assert any(m["reference_id"] == "ref-licensed-001" for m in scan1["matches"])

    # The result is written into the manifest's license_scan field.
    assert manifest_path.is_file()
    manifest1 = json.loads(manifest_path.read_text())
    assert manifest1["license_scan"]["blocked"] is True
    assert manifest1["license_scan"]["evaluated"] is True
    assert manifest1["license_scan"]["similarity_score"] == scan1["similarity_score"]
    assert len(manifest1["attempt_history"]) == 2
    assert manifest1["attempt_history"][0]["outcome"] == "verification_failed"

    # The finding appears in the review packet built after that run.
    packet1 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    assert any(c["call"] == "check_readiness" for c in read_log(log))
    entries1 = license_entries_for(packet1, COMPONENT_ID)
    assert entries1, "the blocked license finding is missing from the review packet"
    blocked_results = [
        as_plain(field(e, "result")) for e in entries1
        if as_plain(field(e, "result"))["blocked"] is True
    ]
    assert blocked_results
    assert blocked_results[0]["similarity_score"] == scan1["similarity_score"]

    # ---------------- run 2: a later, separate run whose scan is clean
    log.write_text("")
    phase_file.write_text("clean")
    result2 = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "anthropic:claude-sonnet-5"
    )

    scan2 = as_plain(field(result2, "license_scan"))
    assert scan2["evaluated"] is True
    assert scan2["blocked"] is False

    manifest2 = json.loads(manifest_path.read_text())
    assert manifest2["license_scan"]["blocked"] is False
    assert manifest2["license_scan"]["evaluated"] is True
    assert manifest2["license_scan"]["similarity_score"] == scan2["similarity_score"]
    assert manifest2["license_scan"]["similarity_score"] < manifest2["license_scan"]["block_threshold"]

    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    assert any(c["call"] == "check_readiness" for c in read_log(log))
    entries2 = license_entries_for(packet2, COMPONENT_ID)
    for entry in entries2:
        shown = as_plain(field(entry, "result"))
        assert shown["blocked"] is False
        assert shown["similarity_score"] == scan2["similarity_score"]