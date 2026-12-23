# hotdocs-criterion: sha256:c325677ad7fb5846a18e387f9c41dc3a0426516516a211fa9e0e621881d39b5b
"""CS-COMPLIANCE-001: licensed-code risk never reaches main silently.

A generated candidate that matches a known-licensed-code fingerprint above
the similarity threshold is blocked by the license scan. The scan's result
is written into the provenance manifest's ``license_scan`` field and shows
up in the review packet built after that run. This holds even when the
run's generation loop first retried an attempt that failed verification.
A later, separate run whose scan is clean replaces the manifest's
``license_scan``, and its packet shows that clean result.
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


COMPONENT_ID = "comp-widget"
SLUG = "widget"
SPEC_HASH = "sha256:" + "c" * 64
SPEC_PART = "sha256:" + "a" * 64
DEP_PART = "sha256:" + "b" * 64


# Code fingerprinted in the reference corpus (no comments, no string literals).
LICENSED_CODE = (
    "def gpl_licensed_routine(alpha, beta, gamma):\n"
    "    total = alpha * 3 + beta * 7\n"
    "    for index in range(gamma):\n"
    "        total = total + index * 11\n"
    "        if total > 1000:\n"
    "            total = total - beta\n"
    "    return total\n"
    "\n"
    "\n"
    "def gpl_licensed_helper(values, scale):\n"
    "    result = []\n"
    "    for item in values:\n"
    "        result.append(item * scale + 5)\n"
    "    return result\n"
)

# An earlier draft that failed verification (before the blocked candidate).
EARLY_DRAFT_CODE = (
    "def early_draft_widget(first_input, second_input):\n"
    "    draft_value = first_input - second_input\n"
    "    draft_other = draft_value * 2\n"
    "    return draft_other - first_input\n"
)

# A clean, original candidate for the later, separate run.
CLEAN_CODE = (
    "def widget_sum_numbers(left_operand, right_operand):\n"
    "    combined_amount = left_operand + right_operand\n"
    "    adjusted_amount = combined_amount * 2\n"
    "    return adjusted_amount - right_operand\n"
    "\n"
    "\n"
    "def widget_describe(quantity_seen):\n"
    "    doubled_quantity = quantity_seen + quantity_seen\n"
    "    return doubled_quantity\n"
)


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
        window = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(window.encode("utf-8")).hexdigest())
    return sorted(hashes)


# ---------------------------------------------------------------------------
# Fake dependency modules (flat shape under <repo_root>/gen/<slug>/)
# ---------------------------------------------------------------------------

CACHE_MANAGER_SRC = (
    "class CacheKey:\n"
    "    def __init__(self, spec_bundle_hash=None, gate_inputs_hash=None, gate_version=None, model_pin=None):\n"
    "        self.spec_bundle_hash = spec_bundle_hash\n"
    "        self.gate_inputs_hash = gate_inputs_hash\n"
    "        self.gate_version = gate_version\n"
    "        self.model_pin = model_pin\n"
    "\n"
    "\n"
    "class CachedResult:\n"
    "    def __init__(self, gate_type=None, payload=None, stored_at=None):\n"
    "        self.gate_type = gate_type\n"
    "        self.payload = payload\n"
    "        self.stored_at = stored_at\n"
    "\n"
    "\n"
    "class Miss:\n"
    "    payload = None\n"
    "\n"
    "\n"
    "def get(cache_key, repo_root=None):\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, cached_result, repo_root=None):\n"
    "    return None\n"
)


def provenance_checker_src():
    return (
        "from pathlib import Path\n"
        "\n"
        "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "SPEC_PART = " + repr(SPEC_PART) + "\n"
        "DEP_PART = " + repr(DEP_PART) + "\n"
        "\n"
        "\n"
        "class ProvenanceKey(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return ProvenanceKey(\n"
        "        spec_bundle_hash=SPEC_HASH,\n"
        "        gate_versions={'compiler': '1.0.0'},\n"
        "        spec_bundle_parts={'spec': SPEC_PART, 'dependency_code': DEP_PART},\n"
        "    )\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    slug = component_id[len('comp-'):]\n"
        "    manifest = Path(repo_root) / 'gen' / slug / '.provenance.json'\n"
        "    reason = 'spec_bundle_hash_mismatch' if manifest.is_file() else 'no_manifest'\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': reason,\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'code_changes': [],\n"
        "    }\n"
    )


SPEC_REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    return []\n"
)


def spec_bundle_assembler_src():
    return (
        "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'mode': mode,\n"
        "        'files': {},\n"
        "        'bundle_hash': SPEC_HASH,\n"
        "    }\n"
    )


def generation_loop_src(plan_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "PLAN = " + repr(str(plan_path)) + "\n"
        "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend):\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return test_author, judge\n"
        "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    plan = json.loads(Path(PLAN).read_text())\n"
        "    slug = component_id[len('comp-'):]\n"
        "    module = slug.replace('-', '_')\n"
        "    rel = 'gen/' + slug + '/' + module + '.py'\n"
        "    attempts = []\n"
        "    feedback = sorted(retry_feedback or [])\n"
        "    generation_result = None\n"
        "    verification_report = None\n"
        "    for number, step in enumerate(plan['attempts'], start=1):\n"
        "        code_path = Path(repo_root) / rel\n"
        "        code_path.parent.mkdir(parents=True, exist_ok=True)\n"
        "        code_path.write_text(step['code'])\n"
        "        generation_result = {\n"
        "            'component_id': component_id,\n"
        "            'files': {rel: step['code']},\n"
        "            'spec_bundle_hash': SPEC_HASH,\n"
        "            'model': model,\n"
        "            'prompt_version': 'v1',\n"
        "            'retry_feedback': list(feedback),\n"
        "            'mode': mode,\n"
        "            'generator_version': 'generator@3.0.0+v11',\n"
        "            'transcript_sha256': None,\n"
        "            'turns': 1,\n"
        "            'tool_calls': 0,\n"
        "            'isolation': None,\n"
        "            'model_call_error': None,\n"
        "            'refused': False,\n"
        "        }\n"
        "        passed = step['overall'] == 'pass'\n"
        "        verification_report = {\n"
        "            'component_id': component_id,\n"
        "            'overall': step['overall'],\n"
        "            'criteria': [{\n"
        "                'criterion_id': 'AC-WIDGET-001',\n"
        "                'covers': ['R-WIDGET-001'],\n"
        "                'result': 'pass' if passed else 'fail',\n"
        "            }],\n"
        "            'assets': [],\n"
        "            'drivers': [],\n"
        "        }\n"
        "        failed = [] if passed else ['R-WIDGET-001']\n"
        "        entry = {\n"
        "            'number': number,\n"
        "            'outcome': 'passed' if passed else 'verification_failed',\n"
        "            'retry_feedback': list(feedback),\n"
        "            'error_category': None,\n"
        "            'failed_requirements': failed,\n"
        "            'transcript_sha256': None,\n"
        "        }\n"
        "        attempts.append(entry)\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(entry, generation_result, verification_report)\n"
        "        feedback = sorted(set(feedback) | set(failed))\n"
        "        if passed:\n"
        "            break\n"
        "    last_passed = bool(attempts) and attempts[-1]['outcome'] == 'passed'\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'passed': last_passed,\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': verification_report,\n"
        "        'surface_report': None,\n"
        "        'attempts': attempts,\n"
        "        'stop_reason': 'passed' if last_passed else 'max_attempts',\n"
        "    }\n"
    )


def provenance_tracker_src(log_path, repo_root):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPO_ROOT = " + repr(str(repo_root)) + "\n"
        "COMPONENT_ID = " + repr(COMPONENT_ID) + "\n"
        "\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    overall = None\n"
        "    if verification_report is not None:\n"
        "        overall = verification_report['overall'] if isinstance(verification_report, dict) else getattr(verification_report, 'overall')\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'overall': overall}) + '\\n')\n"
        "    return None\n"
        "\n"
        "\n"
        "def check_readiness(*args, **kwargs):\n"
        "    components = {}\n"
        "    slug = COMPONENT_ID[len('comp-'):]\n"
        "    manifest_path = Path(REPO_ROOT) / 'gen' / slug / '.provenance.json'\n"
        "    if manifest_path.is_file():\n"
        "        manifest = json.loads(manifest_path.read_text())\n"
        "        report = manifest.get('verification_report')\n"
        "        components[COMPONENT_ID] = {\n"
        "            'component_id': COMPONENT_ID,\n"
        "            'ready': bool(report) and report.get('overall') == 'pass',\n"
        "            'provenance_hit': manifest.get('provenance_hit', False),\n"
        "            'verification_report': report,\n"
        "            'license_scan': manifest.get('license_scan'),\n"
        "            'secret_scan': manifest.get('secret_scan'),\n"
        "            'reasons': [],\n"
        "        }\n"
        "    return {\n"
        "        'ready': all(c['ready'] for c in components.values()),\n"
        "        'components': components,\n"
        "        'capabilities': {},\n"
        "    }\n"
    )


SECRET_SCANNER_SRC = (
    "import dataclasses\n"
    "from dataclasses import dataclass, field\n"
    "\n"
    "GATE_VERSION = 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class SecretScanResult:\n"
    "    scope: str = 'full'\n"
    "    gate_version: str = GATE_VERSION\n"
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
    "        return dataclasses.asdict(self)\n"
    "\n"
    "\n"
    "def scan(repo_root):\n"
    "    return SecretScanResult()\n"
    "\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return SecretScanResult(scope='precommit')\n"
    "\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return GATE_VERSION\n"
    "\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


def write_module(repo_root, slug, source):
    path = repo_root / "gen" / slug / (slug.replace("-", "_") + ".py")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    return path


def write_fixture_specs(repo_root):
    comp_dir = repo_root / "specs" / "components" / SLUG
    (comp_dir / "requirements").mkdir(parents=True, exist_ok=True)
    (comp_dir / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp_dir / "interface").mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "Adds numbers.\n"
    )
    (comp_dir / "requirements" / "R-WIDGET-001.md").write_text(
        "# R-WIDGET-001\n"
        "\n"
        "The widget adds two numbers.\n"
    )
    (comp_dir / "acceptance" / "AC-WIDGET-001.md").write_text(
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given two numbers\n"
        "When the widget adds them\n"
        "Then it returns their sum\n"
        "```\n"
    )
    (comp_dir / "interface" / "library.md").write_text(
        "# Library\n"
        "\n"
        "`widget_sum_numbers(left_operand, right_operand) -> int`\n"
    )
    (comp_dir / "constraints.md").write_text("# Constraints\n\nNone.\n")


def try_git_init(repo_root):
    try:
        subprocess.run(["git", "init", "-q"], cwd=str(repo_root), check=True,
                       capture_output=True, timeout=30)
        subprocess.run(["git", "add", "specs"], cwd=str(repo_root), check=True,
                       capture_output=True, timeout=30)
        subprocess.run(
            ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
             "commit", "-q", "-m", "fixture"],
            cwd=str(repo_root), check=True, capture_output=True, timeout=30,
        )
    except Exception:
        pass


def write_plan(plan_path, steps):
    plan_path.write_text(json.dumps({"attempts": steps}))


def read_manifest(repo_root, area):
    path = repo_root / area / SLUG / ".provenance.json"
    assert path.is_file(), "manifest missing at " + str(path)
    return json.loads(path.read_text())


def run_cli(module, argv):
    try:
        code = module.main(argv)
    except SystemExit as exc:
        code = exc.code
    return code


def license_entries_for(packet):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    return [e for e in entries if field(e, "component_id") == COMPONENT_ID]


def test_cs_compliance_001_licensed_code_blocked_recorded_and_surfaced(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    plan_path = work / "plan.json"
    log_path = work / "attempt_records.log"

    # Reference corpus outside the repo, fingerprinting LICENSED_CODE.
    corpus_path = work / "corpus.json"
    corpus_path.write_text(json.dumps({
        "corpus_version": 1,
        "block_threshold": 0.70,
        "entries": [{
            "reference_id": "ref-gpl-001",
            "license_family": "gpl-3.0",
            "risk_tier": "high",
            "hashes": window_hashes(LICENSED_CODE),
        }],
    }))
    assert window_hashes(CLEAN_CODE), "clean code must yield windows"
    assert not set(window_hashes(CLEAN_CODE)) & set(window_hashes(LICENSED_CODE))

    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    write_fixture_specs(repo_root)
    try_git_init(repo_root)

    write_module(repo_root, "cache-manager", CACHE_MANAGER_SRC)
    write_module(repo_root, "provenance-checker", provenance_checker_src())
    write_module(repo_root, "spec-reviewer", SPEC_REVIEWER_SRC)
    write_module(repo_root, "spec-bundle-assembler", spec_bundle_assembler_src())
    write_module(repo_root, "generation-loop", generation_loop_src(plan_path))
    write_module(repo_root, "provenance-tracker", provenance_tracker_src(log_path, repo_root))
    write_module(repo_root, "secret-scanner", SECRET_SCANNER_SRC)

    # ---------------- Run 1: retry, then a licensed candidate ----------------
    write_plan(plan_path, [
        {"code": EARLY_DRAFT_CODE, "overall": "fail"},
        {"code": LICENSED_CODE, "overall": "pass"},
    ])

    result1 = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "anthropic:claude-sonnet-5",
    )

    # The loop retried: an attempt failed verification before the scanned one.
    attempts1 = field(result1, "attempts")
    assert len(attempts1) == 2
    assert field(attempts1[0], "outcome") == "verification_failed"
    assert field(attempts1[1], "outcome") == "passed"
    log_lines = [l for l in log_path.read_text().splitlines() if l.strip()]
    assert len(log_lines) == 2, log_lines
    assert [json.loads(l)["overall"] for l in log_lines] == ["fail", "pass"]

    # The license scan blocks the merge.
    scan1 = field(result1, "license_scan")
    assert field(scan1, "evaluated") is True
    assert field(scan1, "blocked") is True
    assert field(scan1, "similarity_score") >= field(scan1, "block_threshold")
    assert len(field(scan1, "matches")) >= 1
    assert run_cli(license_scanner, [COMPONENT_ID, "--repo-root=" + str(repo_root), "--format=json"]) == 1

    # The result is written into the manifest's license_scan field.
    for area in ("gen", "verification"):
        manifest1 = read_manifest(repo_root, area)
        ls = manifest1["license_scan"]
        assert ls["blocked"] is True
        assert ls["evaluated"] is True
        assert ls["similarity_score"] == field(scan1, "similarity_score")
        assert ls["gate_version"] == field(scan1, "gate_version")
        assert manifest1["attempts"] == 2
        assert manifest1["attempt_history"][0]["outcome"] == "verification_failed"
    manifest1 = read_manifest(repo_root, "gen")

    # The finding appears in the review packet built after that run.
    packet1 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    entries1 = license_entries_for(packet1)
    assert entries1, "blocked license finding missing from the review packet"
    blocked_entries = [e for e in entries1 if field(field(e, "result"), "blocked") is True]
    assert blocked_entries, entries1
    assert field(field(blocked_entries[0], "result"), "similarity_score") == manifest1["license_scan"]["similarity_score"]

    # ------------- Run 2: a later, separate run whose scan is clean ------------
    write_plan(plan_path, [{"code": CLEAN_CODE, "overall": "pass"}])

    result2 = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "anthropic:claude-sonnet-5",
    )

    scan2 = field(result2, "license_scan")
    assert field(scan2, "evaluated") is True
    assert field(scan2, "blocked") is False
    assert field(scan2, "similarity_score") < field(scan2, "block_threshold")
    assert run_cli(license_scanner, [COMPONENT_ID, "--repo-root=" + str(repo_root), "--format=json"]) == 0

    # The clean result replaces the manifest's license_scan.
    for area in ("gen", "verification"):
        manifest2 = read_manifest(repo_root, area)
        ls2 = manifest2["license_scan"]
        assert ls2["blocked"] is False
        assert ls2["evaluated"] is True
        assert ls2["similarity_score"] == field(scan2, "similarity_score")
        assert ls2["similarity_score"] != manifest1["license_scan"]["similarity_score"]
    manifest2 = read_manifest(repo_root, "gen")

    # Its packet shows that clean result, not the earlier block.
    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    entries2 = license_entries_for(packet2)
    for entry in entries2:
        result = field(entry, "result")
        assert field(result, "blocked") is False, entries2
        assert field(result, "similarity_score") == manifest2["license_scan"]["similarity_score"]