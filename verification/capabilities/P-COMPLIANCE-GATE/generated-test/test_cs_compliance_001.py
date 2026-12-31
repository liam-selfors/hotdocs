# hotdocs-criterion: sha256:edaa4932f6550335c5594445ad82e84b10c3a63cb4509327f528066fc8d1dfac
"""CS-COMPLIANCE-001: licensed-code risk never reaches main silently.

A generated candidate that matches a known-licensed-code fingerprint above
the block threshold is scanned by the pipeline's license scan. The scan's
blocking result is recorded in the provenance manifest's ``license_scan``
field and surfaced in the review packet built after that run, also when the
generation loop retried an earlier attempt that failed verification. A later,
separate run whose scan is clean replaces the manifest's ``license_scan``,
and its packet shows that clean result.
"""

import hashlib
import json
import re
from pathlib import Path

import component_gate_runner
import license_scanner
import provenance_writer
import review_packet_builder
import secret_scanner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODEL = "anthropic:claude-sonnet-5"


LICENSED_CODE = (
    "def reticulate_splines(matrix_values, damping_factor):\n"
    "    accumulated_tension = []\n"
    "    for row_index, row_values in enumerate(matrix_values):\n"
    "        smoothed_row = []\n"
    "        for column_index, cell_value in enumerate(row_values):\n"
    "            neighbour_weight = damping_factor * cell_value\n"
    "            smoothed_row.append(neighbour_weight + row_index - column_index)\n"
    "        accumulated_tension.append(smoothed_row)\n"
    "    return accumulated_tension\n"
)

CLEAN_CODE = (
    "def greet_visitor(visitor_name):\n"
    "    salutation_prefix = visitor_name.strip()\n"
    "    if not salutation_prefix:\n"
    "        return None\n"
    "    return salutation_prefix.title()\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plain(value):
    if value is None or isinstance(value, dict):
        return value
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return to_dict()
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
        window = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(window.encode("utf-8")).hexdigest())
    return sorted(hashes)


# ---------------------------------------------------------------- fakes

LOG_HELPER = (
    "def _log(line):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
)

PROVENANCE_CHECKER_BODY = '''
import json


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key " + component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key " + component_id)
    return {
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "gate_versions": {"license_scanner": "license_scanner@stand-in",
                          "secret_scanner": "secret_scanner@stand-in"},
        "spec_bundle_parts": {"spec": "sha256:" + "b" * 64,
                              "dependency_code": "sha256:" + "c" * 64},
        "indirect_code": None,
        "testing_hash": None,
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance " + component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance " + component_id)
    return {"hit": False, "reason": "no manifest", "notes": []}
'''

SPEC_REVIEWER_BODY = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions " + component_id)
    return []
'''

SPEC_BUNDLE_ASSEMBLER_BODY = '''

def assemble(component_id, repo_root=None, mode="cold"):
    _log("assemble " + component_id + " " + str(mode))
    return {
        "component_id": component_id,
        "mode": mode,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "files": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers " + component_id)
    return []
'''

GENERATION_LOOP_BODY = '''
import json
from pathlib import Path


def make_closures(model, seed, repo_root, llm_backend):
    _log("make_closures")

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": "stand-in"}

    return test_author, judge


def _report(component_id, passed):
    result = "pass" if passed else "fail"
    return {
        "component_id": component_id,
        "overall": result,
        "criteria": [{
            "criterion_id": "AC-WIDGET-001",
            "covers": ["R-WIDGET-001"],
            "kind": "generated-test",
            "result": result,
            "failure_origin": None if passed else "code",
            "rationale": "stand-in",
        }],
        "mutation_score": 1.0,
        "assets": [],
        "drivers": [],
        "screenshots": [],
    }


def run_attempts(component_id, bundle, repo_root, model, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    config = json.loads(Path(CONFIG).read_text(encoding="utf-8"))
    slug = component_id[len("comp-"):]
    rel = "gen/" + slug + "/" + slug.replace("-", "_") + ".py"
    if isinstance(bundle, dict):
        spec_bundle_hash = bundle.get("spec_bundle_hash")
    else:
        spec_bundle_hash = getattr(bundle, "spec_bundle_hash", None)
    feedback = sorted(retry_feedback or [])
    attempts = []
    generation_result = None
    verification_report = None
    for number, outcome in enumerate(config["outcomes"], start=1):
        target = Path(repo_root) / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(config["code"], encoding="utf-8")
        passed = outcome == "passed"
        generation_result = {
            "component_id": component_id,
            "files": {rel: config["code"]},
            "spec_bundle_hash": spec_bundle_hash,
            "model": model,
            "prompt_version": "v1",
            "retry_feedback": list(feedback),
            "mode": mode,
            "generator_version": "generator@3.0.0+stand-in",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
            "model_call_error": None,
            "refused": False,
        }
        verification_report = _report(component_id, passed)
        attempt = {
            "number": number,
            "outcome": outcome,
            "retry_feedback": list(feedback),
            "error_category": None,
            "failed_requirements": [] if passed else ["R-WIDGET-001"],
            "transcript_sha256": None,
        }
        attempts.append(attempt)
        _log("attempt " + json.dumps([number, outcome]))
        on_attempt(attempt, generation_result, verification_report)
        if passed:
            break
        feedback = sorted(set(feedback) | {"R-WIDGET-001"})
    passed_all = attempts[-1]["outcome"] == "passed"
    return {
        "component_id": component_id,
        "passed": passed_all,
        "stop_reason": "passed" if passed_all else "max_attempts",
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": {"component_id": component_id, "passed": True,
                           "missing": [], "unexpected": []},
        "attempts": attempts,
    }
'''

PROVENANCE_TRACKER_BODY = '''
import json
from pathlib import Path


def write_attempt_record(component_id, generation_result, verification_report,
                         spec_bundle_hash, repo_root):
    overall = None
    if verification_report is not None:
        if isinstance(verification_report, dict):
            overall = verification_report.get("overall")
        else:
            overall = getattr(verification_report, "overall", None)
    _log("write_attempt_record " + json.dumps([component_id, overall]))
    return None


def check_readiness(*args, **kwargs):
    _log("check_readiness")
    components = {}
    for cid in COMPONENTS:
        slug = cid[len("comp-"):]
        path = Path(REPO_ROOT) / "gen" / slug / ".provenance.json"
        manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        m = manifest or {}
        components[cid] = {
            "component_id": cid,
            "ready": manifest is not None,
            "status": "fresh" if manifest is not None else "missing",
            "reasons": [],
            "provenance_hit": m.get("provenance_hit", False),
            "verification_report": m.get("verification_report"),
            "verification": m.get("verification_report"),
            "license_scan": m.get("license_scan"),
            "secret_scan": m.get("secret_scan"),
            "screenshots": [],
        }
    return {
        "ready": True,
        "overall": "pass",
        "components": components,
        "capabilities": {},
    }
'''

SECRET_SCANNER_BODY = '''

class AllowlistInvalidError(Exception):
    pass


class SecretScanResult:
    def __init__(self, scope="full", gate_version="secret_scanner@stand-in", flagged=False,
                 matches=None, allowed=None, digests=None, unused_allowlist_entries=None,
                 notified=False, notification_delivery_error=None, cache_hit=False):
        self.scope = scope
        self.gate_version = gate_version
        self.flagged = flagged
        self.matches = list(matches or [])
        self.allowed = list(allowed or [])
        self.digests = list(digests or [])
        self.unused_allowlist_entries = list(unused_allowlist_entries or [])
        self.notified = notified
        self.notification_delivery_error = notification_delivery_error
        self.cache_hit = cache_hit

    def to_dict(self):
        return {
            "scope": self.scope,
            "gate_version": self.gate_version,
            "flagged": self.flagged,
            "matches": list(self.matches),
            "allowed": list(self.allowed),
            "digests": list(self.digests),
            "unused_allowlist_entries": list(self.unused_allowlist_entries),
            "notified": self.notified,
            "notification_delivery_error": self.notification_delivery_error,
            "cache_hit": self.cache_hit,
        }


def gate_version(repo_root):
    return "secret_scanner@stand-in"


def scan(repo_root):
    _log("secret_scan")
    return SecretScanResult()


def scan_files(paths, repo_root=None):
    return SecretScanResult(scope="precommit")


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

CACHE_MANAGER_BODY = '''

class CacheKey:
    def __init__(self, spec_bundle_hash=None, gate_inputs_hash=None, gate_version=None, model_pin=None):
        self.spec_bundle_hash = spec_bundle_hash
        self.gate_inputs_hash = gate_inputs_hash
        self.gate_version = gate_version
        self.model_pin = model_pin


class CachedResult:
    def __init__(self, gate_type=None, payload=None, stored_at=None):
        self.gate_type = gate_type
        self.payload = payload
        self.stored_at = stored_at


def get(cache_key, repo_root=None):
    return CachedResult(gate_type=None, payload=None, stored_at=None)


def put(cache_key, cached_result, repo_root=None):
    return None
'''


def write_fake(repo_root, slug, header, body):
    module_name = slug.replace("-", "_")
    path = repo_root / "gen" / slug / (module_name + ".py")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + LOG_HELPER + body, encoding="utf-8")
    return path


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(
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
        "A generated fixture component.\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-WIDGET-001.md").write_text(
        "# R-WIDGET-001\n\nThe widget MUST reticulate splines.\n", encoding="utf-8"
    )
    (comp / "acceptance" / "AC-WIDGET-001.md").write_text(
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a matrix\n"
        "When the splines are reticulated\n"
        "Then a matrix of the same shape is returned\n"
        "```\n",
        encoding="utf-8",
    )
    (comp / "interface" / "library.md").write_text(
        "# Library\n\n`reticulate_splines(matrix_values, damping_factor) -> list`\n",
        encoding="utf-8",
    )


def read_log(path):
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


def license_entries(packet, component_id):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    assert isinstance(entries, list)
    return [plain(field(e, "result")) for e in entries
            if field(e, "component_id") == component_id]


def test_cs_compliance_001(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log = tmp_path / "calls.log"
    config = tmp_path / "loop-config.json"
    header = "LOG = " + repr(str(log)) + "\n"

    write_fake(repo_root, "provenance-checker", header, PROVENANCE_CHECKER_BODY)
    write_fake(repo_root, "spec-reviewer", header, SPEC_REVIEWER_BODY)
    write_fake(repo_root, "spec-bundle-assembler", header, SPEC_BUNDLE_ASSEMBLER_BODY)
    write_fake(repo_root, "generation-loop",
               header + "CONFIG = " + repr(str(config)) + "\n", GENERATION_LOOP_BODY)
    write_fake(repo_root, "provenance-tracker",
               header + "REPO_ROOT = " + repr(str(repo_root)) + "\n"
               + "COMPONENTS = " + repr([COMPONENT_ID]) + "\n",
               PROVENANCE_TRACKER_BODY)
    write_fake(repo_root, "secret-scanner", header, SECRET_SCANNER_BODY)
    write_fake(repo_root, "cache-manager", header, CACHE_MANAGER_BODY)

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    corpus_path = corpus_dir / "licensed.json"
    corpus_path.write_text(json.dumps({
        "corpus_version": 1,
        "block_threshold": 0.70,
        "entries": [{
            "reference_id": "ref-licensed-001",
            "license_family": "GPL-3.0",
            "risk_tier": "high",
            "hashes": window_hashes(LICENSED_CODE),
        }],
    }), encoding="utf-8")
    assert not set(window_hashes(CLEAN_CODE)) & set(window_hashes(LICENSED_CODE))

    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    gen_manifest = repo_root / "gen" / SLUG / ".provenance.json"
    ver_manifest = repo_root / "verification" / SLUG / ".provenance.json"

    # ---- run 1: a retried loop whose final candidate is licensed code
    config.write_text(json.dumps({
        "code": LICENSED_CODE,
        "outcomes": ["verification_failed", "passed"],
    }), encoding="utf-8")

    result1 = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, max_attempts=3
    )

    lines = read_log(log)
    assert "attempt " + json.dumps([1, "verification_failed"]) in lines
    assert "attempt " + json.dumps([2, "passed"]) in lines
    records = [l for l in lines if l.startswith("write_attempt_record ")]
    assert records == [
        "write_attempt_record " + json.dumps([COMPONENT_ID, "fail"]),
        "write_attempt_record " + json.dumps([COMPONENT_ID, "pass"]),
    ]

    attempts1 = field(result1, "attempts")
    assert [field(a, "outcome") for a in attempts1] == ["verification_failed", "passed"]
    assert field(result1, "provenance_hit") is False

    scan1 = plain(field(result1, "license_scan"))
    assert scan1["evaluated"] is True
    assert scan1["blocked"] is True, "the merge must be blocked by the license scan"
    assert scan1["similarity_score"] >= scan1["block_threshold"]

    assert gen_manifest.is_file()
    manifest1 = json.loads(gen_manifest.read_text(encoding="utf-8"))
    assert manifest1["license_scan"]["blocked"] is True
    assert manifest1["license_scan"]["evaluated"] is True
    assert manifest1["license_scan"]["similarity_score"] == scan1["similarity_score"]
    assert manifest1["license_scan"]["gate_version"] == license_scanner.gate_version(repo_root)
    assert manifest1["attempts"] == 2
    assert [h["outcome"] for h in manifest1["attempt_history"]] == ["verification_failed", "passed"]
    assert ver_manifest.is_file()
    assert json.loads(ver_manifest.read_text(encoding="utf-8"))["license_scan"]["blocked"] is True

    readiness_before = len([l for l in read_log(log) if l == "check_readiness"])
    packet1 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    readiness_after = len([l for l in read_log(log) if l == "check_readiness"])
    assert readiness_after > readiness_before, "the packet must read the stand-in tracker"

    flagged1 = license_entries(packet1, COMPONENT_ID)
    assert flagged1, "the blocking license finding must appear in the review packet"
    assert any(r["blocked"] is True
               and r["similarity_score"] == manifest1["license_scan"]["similarity_score"]
               for r in flagged1)

    # ---- run 2: a later, separate run whose scan is clean
    config.write_text(json.dumps({
        "code": CLEAN_CODE,
        "outcomes": ["passed"],
    }), encoding="utf-8")

    result2 = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, max_attempts=3
    )
    scan2 = plain(field(result2, "license_scan"))
    assert scan2["evaluated"] is True
    assert scan2["blocked"] is False

    manifest2 = json.loads(gen_manifest.read_text(encoding="utf-8"))
    assert manifest2["license_scan"]["blocked"] is False
    assert manifest2["license_scan"]["evaluated"] is True
    assert manifest2["license_scan"]["similarity_score"] == scan2["similarity_score"]
    assert manifest2["license_scan"]["similarity_score"] < manifest2["license_scan"]["block_threshold"]
    assert manifest2["attempts"] == 1

    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    entries2 = license_entries(packet2, COMPONENT_ID)
    assert all(r["blocked"] is False for r in entries2), (
        "the packet after a clean run must show the clean result, not the stale block"
    )
    for r in entries2:
        assert r["similarity_score"] == manifest2["license_scan"]["similarity_score"]