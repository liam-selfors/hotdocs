# hotdocs-criterion: sha256:94870271eebc6c45f707e7d3e7ab49bff73256b914f1bf9a1a36469da408466f
"""CS-COMPLIANCE-001: licensed-code risk blocks the merge, is recorded in the
provenance manifest's license_scan field whatever the outcome, and surfaces
in the review packet built after the run (also when the generation loop
retried an earlier attempt that failed verification). A later clean run
replaces the manifest's license_scan and its packet shows the clean result.
"""

import hashlib
import json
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
MODEL = "anthropic:claude-sonnet-5"

LICENSED_CODE = (
    "def licensed_quantum_merge(alpha_values, beta_values, gamma_limit):\n"
    "    total_weight = 0\n"
    "    for index_position in range(len(alpha_values)):\n"
    "        total_weight = total_weight + alpha_values[index_position] * 7\n"
    "        if total_weight > gamma_limit:\n"
    "            total_weight = total_weight - beta_values[index_position] * 3\n"
    "        elif total_weight < 0:\n"
    "            total_weight = gamma_limit - beta_values[index_position]\n"
    "    return total_weight\n"
)

FAILING_CODE = (
    "def licensed_quantum_merge(alpha_values, beta_values, gamma_limit):\n"
    "    return None\n"
)

CLEAN_CODE = (
    "def tally_widgets(items):\n"
    "    count = 0\n"
    "    for item in items:\n"
    "        count += 1\n"
    "    return count\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_mapping(value):
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return dict(vars(value))


# --- documented window hashing (ReferenceCorpus) ---------------------------

def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'""".*?"""', " ", text, flags=re.S)
    text = re.sub(r"'''.*?'''", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"#[^\n]*", " ", text)
    return text


def window_hashes(text):
    tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", _strip_comments(text))]
    hashes = []
    for i in range(len(tokens) - 8):
        window = "\x1f".join(tokens[i:i + 9])
        hashes.append(hashlib.sha256(window.encode("utf-8")).hexdigest())
    return sorted(set(hashes))


# --- stand-in dependency sources ------------------------------------------

LOG_HELPERS = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(line):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
    "def _ctl():\n"
    "    return json.loads(Path(CTL_PATH).read_text(encoding='utf-8'))\n"
    "\n"
    "def _get(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    "\n"
)

PROVENANCE_CHECKER_BODY = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key ' + component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    ctl = _ctl()\n"
    "    _log('current_provenance_key ' + component_id)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': ctl['spec_bundle_hash'],\n"
    "        'gate_versions': {'license_scanner': 'stand-in@1.0.0', 'secret_scanner': 'stand-in@1.0.0'},\n"
    "        'spec_bundle_parts': {'spec': ctl['spec_bundle_hash'], 'dependency_code': 'sha256:' + '0' * 64},\n"
    "    }\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    ctl = _ctl()\n"
    "    _log('check_provenance ' + component_id)\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': ctl['miss_reason'],\n"
    "        'manifest_path': None,\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "    }\n"
)

SPEC_REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions ' + component_id)\n"
    "    return []\n"
)

SPEC_BUNDLE_ASSEMBLER_BODY = (
    "def assemble(component_id, repo_root=None, mode='cold'):\n"
    "    ctl = _ctl()\n"
    "    _log('assemble ' + component_id + ' ' + mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'mode': mode,\n"
    "        'files': {},\n"
    "        'spec_bundle_hash': ctl['spec_bundle_hash'],\n"
    "    }\n"
)

GENERATION_LOOP_BODY = (
    "def make_closures(model, seed, repo_root, llm_backend):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': 'stand-in'}\n"
    "    return test_author, judge\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    ctl = _ctl()\n"
    "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
    "    rel = 'gen/' + slug + '/' + slug.replace('-', '_') + '.py'\n"
    "    feedback = sorted(retry_feedback or [])\n"
    "    attempts = []\n"
    "    generation_result = None\n"
    "    verification_report = None\n"
    "    surface_report = None\n"
    "    passed = False\n"
    "    for number, plan in enumerate(ctl['attempts'][:max_attempts], start=1):\n"
    "        target = Path(repo_root) / rel\n"
    "        target.parent.mkdir(parents=True, exist_ok=True)\n"
    "        target.write_text(plan['code'], encoding='utf-8')\n"
    "        generation_result = {\n"
    "            'component_id': component_id,\n"
    "            'files': {rel: plan['code']},\n"
    "            'spec_bundle_hash': ctl['spec_bundle_hash'],\n"
    "            'model': model,\n"
    "            'prompt_version': 'v1',\n"
    "            'retry_feedback': list(feedback) if feedback else None,\n"
    "            'mode': mode,\n"
    "            'generator_version': 'generator@3.0.0+stand-in',\n"
    "            'transcript_sha256': None,\n"
    "            'turns': 1,\n"
    "            'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "            'model_call_error': None,\n"
    "            'refused': False,\n"
    "        }\n"
    "        surface_report = {'ok': True, 'problems': []}\n"
    "        ok = plan['verification'] == 'pass'\n"
    "        failed = [] if ok else ['R-FOO-001']\n"
    "        verification_report = {\n"
    "            'component_id': component_id,\n"
    "            'overall': 'pass' if ok else 'fail',\n"
    "            'criteria': [{'criterion_id': 'AC-FOO-001', 'covers': ['R-FOO-001'],\n"
    "                          'kind': 'generated-test', 'result': 'pass' if ok else 'fail'}],\n"
    "            'mutation_score': None,\n"
    "            'assets': [],\n"
    "            'drivers': [],\n"
    "            'screenshots': [],\n"
    "        }\n"
    "        entry = {\n"
    "            'number': number,\n"
    "            'outcome': 'passed' if ok else 'verification_failed',\n"
    "            'retry_feedback': list(feedback),\n"
    "            'error_category': None,\n"
    "            'failed_requirements': failed,\n"
    "            'transcript_sha256': None,\n"
    "        }\n"
    "        attempts.append(entry)\n"
    "        _log('attempt ' + str(number) + ' ' + entry['outcome'])\n"
    "        if on_attempt is not None:\n"
    "            on_attempt(entry, generation_result, verification_report)\n"
    "        if ok:\n"
    "            passed = True\n"
    "            break\n"
    "        feedback = sorted(set(feedback) | set(failed))\n"
    "    return {\n"
    "        'passed': passed,\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': verification_report,\n"
    "        'surface_report': surface_report,\n"
    "        'attempts': attempts,\n"
    "        'stop_reason': 'passed' if passed else 'max_attempts',\n"
    "    }\n"
)

PROVENANCE_TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    overall = 'none' if verification_report is None else str(_get(verification_report, 'overall'))\n"
    "    _log('write_attempt_record ' + component_id + ' ' + overall)\n"
    "    return None\n"
    "\n"
    "def check_readiness(*args, **kwargs):\n"
    "    root = Path(REPO_ROOT)\n"
    "    components = {}\n"
    "    for cid in COMPONENT_IDS:\n"
    "        slug = cid[len('comp-'):]\n"
    "        path = root / 'gen' / slug / '.provenance.json'\n"
    "        manifest = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None\n"
    "        license_scan = None if manifest is None else manifest.get('license_scan')\n"
    "        blocked = bool(license_scan and license_scan.get('blocked'))\n"
    "        components[cid] = {\n"
    "            'component_id': cid,\n"
    "            'ready': manifest is not None and not blocked,\n"
    "            'manifest_present': manifest is not None,\n"
    "            'spec_bundle_hash': None if manifest is None else manifest.get('spec_bundle_hash'),\n"
    "            'provenance_hit': False if manifest is None else manifest.get('provenance_hit'),\n"
    "            'verification_report': None if manifest is None else manifest.get('verification_report'),\n"
    "            'license_scan': license_scan,\n"
    "            'secret_scan': None if manifest is None else manifest.get('secret_scan'),\n"
    "            'gate_versions': {} if manifest is None else manifest.get('gate_versions'),\n"
    "            'problems': [],\n"
    "        }\n"
    "        _log('check_readiness ' + cid + ' blocked=' + str(blocked))\n"
    "    ready = all(entry['ready'] for entry in components.values())\n"
    "    return {\n"
    "        'ready': ready,\n"
    "        'overall': 'pass' if ready else 'fail',\n"
    "        'components': components,\n"
    "        'capabilities': {},\n"
    "        'problems': [],\n"
    "    }\n"
)

SECRET_SCANNER_BODY = (
    "from dataclasses import dataclass, field, asdict\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "@dataclass\n"
    "class SecretScanResult:\n"
    "    scope: str = 'full'\n"
    "    gate_version: str = 'secret_scanner@4.0.0+stand-in'\n"
    "    flagged: bool = False\n"
    "    matches: list = field(default_factory=list)\n"
    "    allowed: list = field(default_factory=list)\n"
    "    digests: list = field(default_factory=list)\n"
    "    unused_allowlist_entries: list = field(default_factory=list)\n"
    "    notified: bool = False\n"
    "    notification_delivery_error: object = None\n"
    "    cache_hit: bool = False\n"
    "\n"
    "    def to_dict(self):\n"
    "        return asdict(self)\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return SecretScanResult()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return SecretScanResult(scope='precommit', cache_hit=False)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+stand-in'\n"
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
    "    gate_type: str = ''\n"
    "    payload: object = None\n"
    "    stored_at: str = ''\n"
    "\n"
    "def get(cache_key, repo_root=None):\n"
    "    _log('cache_get')\n"
    "    return None\n"
    "\n"
    "def put(cache_key, cached_result, repo_root=None):\n"
    "    _log('cache_put')\n"
    "    return None\n"
)


def write_fake(repo_root, slug, body, ctl_path, log_path, extra=""):
    module_name = slug.replace("-", "_")
    target = repo_root / "gen" / slug / (module_name + ".py")
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "CTL_PATH = " + repr(str(ctl_path)) + "\n"
        + "LOG_PATH = " + repr(str(log_path)) + "\n"
        + extra
        + LOG_HELPERS
        + body
    )
    target.write_text(source, encoding="utf-8")


def write_spec_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A small fixture component.\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\nFoo MUST merge the given values into one weight.\n", encoding="utf-8"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven two value lists\nWhen foo merges them\nThen one weight is returned\n```\n",
        encoding="utf-8",
    )
    (comp / "interface" / "library.md").write_text(
        "# Library\n\n```\nmerge(values: list[int]) -> int\n```\n", encoding="utf-8"
    )
    (comp / "constraints.md").write_text("# Constraints\n\nNone.\n", encoding="utf-8")
    (repo_root / "specs" / "glossary.md").write_text("# Glossary\n\n- **Foo** — a fixture.\n", encoding="utf-8")


def git_init(repo_root):
    try:
        base = ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid"]
        subprocess.run(["git", "init", "-q"], cwd=repo_root, check=True, capture_output=True)
        subprocess.run(["git", "checkout", "-q", "-b", "main"], cwd=repo_root, capture_output=True)
        subprocess.run(["git", "add", "-A"], cwd=repo_root, check=True, capture_output=True)
        subprocess.run(base + ["commit", "-q", "-m", "fixture"], cwd=repo_root, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        pass


def read_log(log_path):
    if not log_path.is_file():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def license_entries_for(packet, component_id):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    return [e for e in entries if field(e, "component_id") == component_id]


def test_cs_compliance_001(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    state = repo_root / ".stand-in"
    state.mkdir()
    ctl_path = state / "ctl.json"
    log_path = state / "calls.log"

    write_spec_fixture(repo_root)

    # Reference corpus that fingerprints LICENSED_CODE in full.
    licensed_hashes = window_hashes(LICENSED_CODE)
    assert len(licensed_hashes) >= 10
    corpus_dir = repo_root / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "licensed.json").write_text(
        json.dumps({
            "corpus_version": 3,
            "block_threshold": 0.70,
            "entries": [{
                "reference_id": "ref-001",
                "license_family": "GPL",
                "risk_tier": "high",
                "hashes": licensed_hashes,
            }],
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", "corpus/licensed.json")
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    # Stand-in dependencies, each a flat module under <repo_root>/gen/<slug>/.
    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER_BODY, ctl_path, log_path)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER_BODY, ctl_path, log_path)
    write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER_BODY, ctl_path, log_path)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP_BODY, ctl_path, log_path)
    write_fake(
        repo_root, "provenance-tracker", PROVENANCE_TRACKER_BODY, ctl_path, log_path,
        extra=(
            "REPO_ROOT = " + repr(str(repo_root)) + "\n"
            + "COMPONENT_IDS = " + repr([COMPONENT_ID]) + "\n"
        ),
    )
    write_fake(repo_root, "secret-scanner", SECRET_SCANNER_BODY, ctl_path, log_path)
    write_fake(repo_root, "cache-manager", CACHE_MANAGER_BODY, ctl_path, log_path)

    git_init(repo_root)

    # ---------------- Run 1: retried, then a licensed candidate ----------------
    ctl_path.write_text(json.dumps({
        "spec_bundle_hash": "sha256:" + "1" * 64,
        "miss_reason": "no_manifest",
        "attempts": [
            {"code": FAILING_CODE, "verification": "fail"},
            {"code": LICENSED_CODE, "verification": "pass"},
        ],
    }), encoding="utf-8")

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL, max_attempts=3)

    assert field(result, "provenance_hit") is False
    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert field(attempts[0], "outcome") == "verification_failed"
    assert field(attempts[1], "outcome") == "passed"

    lines = read_log(log_path)
    records = [l for l in lines if l.startswith("write_attempt_record")]
    assert records == [
        "write_attempt_record comp-foo fail",
        "write_attempt_record comp-foo pass",
    ]

    scan1 = as_mapping(field(result, "license_scan"))
    assert scan1["evaluated"] is True
    assert scan1["blocked"] is True, "licensed-code match must block the merge"
    assert scan1["similarity_score"] >= scan1["block_threshold"]
    assert any(m["reference_id"] == "ref-001" for m in scan1["matches"])

    for manifest_path in (
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ):
        assert manifest_path.is_file(), manifest_path
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        ls = manifest["license_scan"]
        assert ls["blocked"] is True
        assert ls["evaluated"] is True
        assert ls["similarity_score"] == scan1["similarity_score"]
        assert manifest["attempts"] == 2
        assert manifest["attempt_history"][0]["outcome"] == "verification_failed"

    packet1 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    assert any(l.startswith("check_readiness") for l in read_log(log_path))
    entries1 = license_entries_for(packet1, COMPONENT_ID)
    blocked_entries = [e for e in entries1 if field(field(e, "result"), "blocked") is True]
    assert blocked_entries, "blocked license finding missing from review packet"
    assert field(field(blocked_entries[0], "result"), "similarity_score") == scan1["similarity_score"]

    # ---------------- Run 2: a later, separate run whose scan is clean ----------------
    log_path.write_text("", encoding="utf-8")
    ctl_path.write_text(json.dumps({
        "spec_bundle_hash": "sha256:" + "2" * 64,
        "miss_reason": "spec_bundle_hash_mismatch",
        "attempts": [
            {"code": CLEAN_CODE, "verification": "pass"},
        ],
    }), encoding="utf-8")

    result2 = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL, max_attempts=3)

    scan2 = as_mapping(field(result2, "license_scan"))
    assert scan2["evaluated"] is True
    assert scan2["blocked"] is False
    assert scan2["similarity_score"] < scan2["block_threshold"]

    manifest2 = json.loads((repo_root / "gen" / SLUG / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest2["license_scan"]["blocked"] is False
    assert manifest2["license_scan"]["evaluated"] is True
    assert manifest2["license_scan"]["similarity_score"] == scan2["similarity_score"]

    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    assert any(l.startswith("check_readiness") for l in read_log(log_path))
    entries2 = license_entries_for(packet2, COMPONENT_ID)
    for entry in entries2:
        res = field(entry, "result")
        assert field(res, "blocked") is False, "stale blocked finding shown after a clean run"
        assert field(res, "similarity_score") == scan2["similarity_score"]