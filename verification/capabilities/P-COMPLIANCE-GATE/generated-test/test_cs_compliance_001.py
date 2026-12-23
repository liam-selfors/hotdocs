# hotdocs-criterion: sha256:e19e89800ecd26e26215e35d73ce4ad77b4958f920c90ba81d16b57446b9c1bb
import dataclasses
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import component_gate_runner
import license_scanner
import provenance_writer
import review_packet_builder
import secret_scanner


COMPONENT_ID = "comp-compliance-probe"
SLUG = "compliance-probe"
MODULE_NAME = "compliance_probe"
REQ_ID = "R-PROBE-001"
AC_ID = "AC-PROBE-001"
MODEL = "anthropic:claude-sonnet-5"
REFERENCE_ID = "ref-licensed-001"


LICENSED_CODE = (
    "def licensed_quartz_blend(samples, weight):\n"
    "    accumulator = 0\n"
    "    for sample in samples:\n"
    "        accumulator = accumulator + sample * weight\n"
    "    return accumulator\n"
    "\n"
    "\n"
    "def licensed_ember_fold(rows, columns):\n"
    "    grid = []\n"
    "    for row in range(rows):\n"
    "        grid.append([row * columns + column for column in range(columns)])\n"
    "    return grid\n"
    "\n"
    "\n"
    "def licensed_harbor_sieve(limit):\n"
    "    marks = [True] * (limit + 1)\n"
    "    primes = []\n"
    "    for candidate in range(2, limit + 1):\n"
    "        if marks[candidate]:\n"
    "            primes.append(candidate)\n"
    "            for multiple in range(candidate * candidate, limit + 1, candidate):\n"
    "                marks[multiple] = False\n"
    "    return primes\n"
    "\n"
    "\n"
    "def licensed_willow_merge(left_items, right_items):\n"
    "    merged = []\n"
    "    left_index = 0\n"
    "    right_index = 0\n"
    "    while left_index < len(left_items) and right_index < len(right_items):\n"
    "        if left_items[left_index] <= right_items[right_index]:\n"
    "            merged.append(left_items[left_index])\n"
    "            left_index = left_index + 1\n"
    "        else:\n"
    "            merged.append(right_items[right_index])\n"
    "            right_index = right_index + 1\n"
    "    merged.extend(left_items[left_index:])\n"
    "    merged.extend(right_items[right_index:])\n"
    "    return merged\n"
)

EARLY_CODE = (
    "def early_draft_value(alpha):\n"
    "    return alpha\n"
)

CLEAN_CODE = (
    "class OriginalCobaltLedger:\n"
    "    def __init__(self, opening_balance):\n"
    "        self.balance_now = opening_balance\n"
    "\n"
    "    def deposit_amount(self, extra_funds):\n"
    "        self.balance_now += extra_funds\n"
    "        return self.balance_now\n"
    "\n"
    "\n"
    "def original_cobalt_report(ledger_instance):\n"
    "    return ledger_instance.balance_now\n"
)


# --------------------------------------------------------------------------
# helpers


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plain(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if hasattr(value, "to_dict"):
        return plain(value.to_dict())
    if dataclasses.is_dataclass(value):
        return plain(dataclasses.asdict(value))
    return plain(dict(vars(value)))


def window_hashes(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'""".*?"""', " ", text, flags=re.S)
    text = re.sub(r"'''.*?'''", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"#[^\n]*", " ", text)
    tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", text)]
    hashes = set()
    for i in range(len(tokens) - 9 + 1):
        joined = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(joined.encode("utf-8")).hexdigest())
    return hashes


def log_path(repo_root):
    return repo_root / "fake-calls.log"


def config_path(repo_root):
    return repo_root / "fake-generation-config.json"


def read_log(repo_root):
    path = log_path(repo_root)
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def prelude(repo_root):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "REPO_ROOT = " + repr(str(repo_root)) + "\n"
        "LOG_PATH = " + repr(str(log_path(repo_root))) + "\n"
        "CONFIG_PATH = " + repr(str(config_path(repo_root))) + "\n"
        "COMPONENT_ID = " + repr(COMPONENT_ID) + "\n"
        "SLUG = " + repr(SLUG) + "\n"
        "REQ_ID = " + repr(REQ_ID) + "\n"
        "AC_ID = " + repr(AC_ID) + "\n"
        "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "\n"
        "def _get(value, name, default=None):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name, default)\n"
        "    return getattr(value, name, default)\n"
        "\n"
        "\n"
    )


PROVENANCE_CHECKER_BODY = r'''
SPEC_BUNDLE_HASH = "sha256:" + "1" * 64


def current_sealed_key(component_id, repo_root):
    _log({"dep": "provenance-checker", "call": "current_sealed_key", "component_id": component_id})
    return None


def current_provenance_key(component_id, repo_root):
    _log({"dep": "provenance-checker", "call": "current_provenance_key", "component_id": component_id})
    return {
        "component_id": component_id,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "gate_versions": {
            "license_scanner": "license_scanner@4.0.3+000000000000",
            "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        },
        "spec_bundle_parts": {
            "spec": "sha256:" + "2" * 64,
            "dependency_code": "sha256:" + "3" * 64,
        },
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log({"dep": "provenance-checker", "call": "check_provenance", "component_id": component_id})
    return {
        "hit": False,
        "reason": "spec_bundle_hash differs",
        "code_changes": [],
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
'''


SPEC_REVIEWER_BODY = r'''
def open_contradictions(component_id, repo_root):
    _log({"dep": "spec-reviewer", "call": "open_contradictions", "component_id": component_id})
    return []
'''


SPEC_BUNDLE_ASSEMBLER_BODY = r'''
def assemble(component_id, repo_root=None, mode="cold"):
    _log({"dep": "spec-bundle-assembler", "call": "assemble", "component_id": component_id, "mode": mode})
    return {
        "component_id": component_id,
        "mode": mode,
        "spec_bundle_hash": "sha256:" + "1" * 64,
        "files": {},
    }
'''


GENERATION_LOOP_BODY = r'''
def make_closures(model, seed, repo_root, llm_backend):
    _log({"dep": "generation-loop", "call": "make_closures"})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": "stand-in judge"}

    return test_author, judge


def run_attempts(component_id, bundle, repo_root, model, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    config = json.loads(Path(CONFIG_PATH).read_text(encoding="utf-8"))
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    module_name = slug.replace("-", "_")
    code_dir = Path(repo_root) / "gen" / slug
    code_dir.mkdir(parents=True, exist_ok=True)
    rel = "gen/" + slug + "/" + module_name + ".py"
    feedback = sorted(retry_feedback or [])
    attempts = []
    generation_result = None
    verification_report = None
    passed = False
    for index, planned in enumerate(config["attempts"], start=1):
        if index > max_attempts:
            break
        (code_dir / (module_name + ".py")).write_text(planned["code"], encoding="utf-8")
        ok = planned["outcome"] == "passed"
        generation_result = {
            "component_id": component_id,
            "files": {rel: planned["code"]},
            "spec_bundle_hash": "sha256:" + "1" * 64,
            "model": model,
            "prompt_version": "v1",
            "retry_feedback": list(feedback),
            "mode": mode,
            "generator_version": "generator@3.0.0+v11",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
            "model_call_error": None,
            "refused": False,
        }
        verification_report = {
            "component_id": component_id,
            "overall": "pass" if ok else "fail",
            "criteria": [
                {
                    "criterion_id": AC_ID,
                    "covers": [REQ_ID],
                    "kind": "judged",
                    "result": "pass" if ok else "fail",
                }
            ],
            "assets": [],
            "drivers": [],
        }
        attempt = {
            "number": index,
            "outcome": planned["outcome"],
            "retry_feedback": list(feedback),
            "error_category": None,
            "failed_requirements": [] if ok else [REQ_ID],
            "transcript_sha256": None,
        }
        attempts.append(attempt)
        _log({"dep": "generation-loop", "call": "attempt", "number": index, "outcome": planned["outcome"]})
        if on_attempt is not None:
            on_attempt(attempt, generation_result, verification_report)
        if ok:
            passed = True
            break
        feedback = sorted(set(feedback) | set(attempt["failed_requirements"]))
    return {
        "component_id": component_id,
        "passed": passed,
        "attempts": attempts,
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": None,
        "stop_reason": "passed" if passed else "max_attempts",
    }
'''


PROVENANCE_TRACKER_BODY = r'''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    overall = None
    if verification_report is not None:
        overall = _get(verification_report, "overall")
    _log({
        "dep": "provenance-tracker",
        "call": "write_attempt_record",
        "component_id": component_id,
        "overall": overall,
        "spec_bundle_hash": spec_bundle_hash,
    })
    return None


def check_readiness(*args, **kwargs):
    _log({"dep": "provenance-tracker", "call": "check_readiness"})
    path = Path(REPO_ROOT) / "gen" / SLUG / ".provenance.json"
    manifest = None
    if path.is_file():
        manifest = json.loads(path.read_text(encoding="utf-8"))
    license_scan = manifest.get("license_scan") if manifest else None
    secret_scan = manifest.get("secret_scan") if manifest else None
    report = manifest.get("verification_report") if manifest else None
    verified = bool(report) and report.get("overall") == "pass"
    license_blocked = bool(license_scan) and license_scan.get("blocked") is True
    secret_flagged = bool(secret_scan) and secret_scan.get("flagged") is True
    ready = bool(manifest) and verified and not license_blocked and not secret_flagged
    problems = []
    if license_blocked:
        problems.append("license_scan blocked")
    entry = {
        "component_id": COMPONENT_ID,
        "ready": ready,
        "status": "ready" if ready else "not_ready",
        "manifest_path": "gen/" + SLUG + "/.provenance.json",
        "provenance_hit": bool(manifest.get("provenance_hit")) if manifest else False,
        "attempts": manifest.get("attempts") if manifest else 0,
        "verification_report": report,
        "license_scan": license_scan,
        "secret_scan": secret_scan,
        "problems": problems,
    }
    return {
        "ready": ready,
        "components": {COMPONENT_ID: entry},
        "capabilities": {},
        "problems": problems,
    }
'''


SECRET_SCANNER_BODY = r'''
import dataclasses
from typing import Any


@dataclasses.dataclass
class SecretScanResult:
    scope: Any = "full"
    gate_version: Any = "secret_scanner@4.0.0+detect-secrets.1.5.0"
    flagged: Any = False
    matches: Any = dataclasses.field(default_factory=list)
    allowed: Any = dataclasses.field(default_factory=list)
    digests: Any = dataclasses.field(default_factory=list)
    unused_allowlist_entries: Any = dataclasses.field(default_factory=list)
    notified: Any = False
    notification_delivery_error: Any = None
    cache_hit: Any = False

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


class AllowlistInvalidError(Exception):
    pass


def scan(repo_root):
    _log({"dep": "secret-scanner", "call": "scan"})
    return SecretScanResult()


def scan_files(paths, repo_root=None):
    return SecretScanResult(scope="precommit")


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


CACHE_MANAGER_BODY = r'''
import dataclasses
from typing import Any


@dataclasses.dataclass(frozen=True)
class CacheKey:
    spec_bundle_hash: Any = None
    gate_inputs_hash: Any = None
    gate_version: Any = None
    model_pin: Any = None


@dataclasses.dataclass
class CachedResult:
    gate_type: Any = None
    payload: Any = None
    stored_at: Any = None


@dataclasses.dataclass
class Miss:
    reason: Any = "not-found"
    payload: Any = None


def get(cache_key, repo_root=None):
    return Miss()


def put(cache_key, cached_result, repo_root=None):
    return None
'''


def write_fake(repo_root, slug, body):
    module_name = slug.replace("-", "_")
    write_file(repo_root / "gen" / slug / (module_name + ".py"), prelude(repo_root) + body)


def build_repo(repo_root):
    comp_dir = repo_root / "specs" / "components" / SLUG
    write_file(
        comp_dir / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Compliance Probe\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Compliance Probe\n"
        "\n"
        "A small stand-in component whose generated code is license-scanned.\n",
    )
    write_file(
        comp_dir / "requirements" / (REQ_ID + ".md"),
        "# " + REQ_ID + "\n\nThe probe MUST provide its transform functions.\n",
    )
    write_file(
        comp_dir / "acceptance" / (AC_ID + ".md"),
        "# " + AC_ID + "\n"
        "\n"
        "Covers: " + REQ_ID + "\n"
        "Kind: judged\n"
        "\n"
        "```gherkin\n"
        "Given the probe\n"
        "When it is imported\n"
        "Then its transform functions exist\n"
        "```\n",
    )
    write_file(
        comp_dir / "interface" / "library.md",
        "# Library\n\nTransform functions over lists of numbers.\n",
    )
    write_file(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")

    corpus = {
        "corpus_version": 3,
        "block_threshold": 0.70,
        "entries": [
            {
                "reference_id": REFERENCE_ID,
                "license_family": "GPL",
                "risk_tier": "high",
                "hashes": sorted(window_hashes(LICENSED_CODE)),
            }
        ],
    }
    corpus_file = repo_root / "license-corpus.json"
    write_file(corpus_file, json.dumps(corpus, indent=2))

    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER_BODY)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER_BODY)
    write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER_BODY)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP_BODY)
    write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER_BODY)
    write_fake(repo_root, "secret-scanner", SECRET_SCANNER_BODY)
    write_fake(repo_root, "cache-manager", CACHE_MANAGER_BODY)

    if shutil.which("git"):
        try:
            subprocess.run(["git", "init", "-q"], cwd=repo_root, check=True, capture_output=True)
            subprocess.run(["git", "add", "specs"], cwd=repo_root, check=True, capture_output=True)
            subprocess.run(
                ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                 "commit", "-q", "-m", "fixture"],
                cwd=repo_root, check=True, capture_output=True,
            )
        except (subprocess.CalledProcessError, OSError):
            pass
    return corpus_file


def set_attempts(repo_root, attempts):
    write_file(config_path(repo_root), json.dumps({"attempts": attempts}))


def read_manifest(repo_root):
    path = repo_root / "gen" / SLUG / ".provenance.json"
    assert path.is_file(), "provenance manifest was not written at gen/<slug>/.provenance.json"
    return json.loads(path.read_text(encoding="utf-8"))


def packet_license_entries(packet):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    assert isinstance(entries, list)
    return [e for e in entries if field(e, "component_id") == COMPONENT_ID]


def match_ids(scan):
    return {m["reference_id"] for m in (scan.get("matches") or [])}


# --------------------------------------------------------------------------
# the test


@pytest.mark.parametrize(
    "first_run_attempts",
    [
        pytest.param(
            [{"code": LICENSED_CODE, "outcome": "passed"}],
            id="single-attempt",
        ),
        pytest.param(
            [
                {"code": EARLY_CODE, "outcome": "verification_failed"},
                {"code": LICENSED_CODE, "outcome": "passed"},
            ],
            id="retried-after-verification-failure",
        ),
    ],
)
def test_cs_compliance_001_license_flag_blocks_records_and_surfaces(tmp_path, monkeypatch, first_run_attempts):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    corpus_file = build_repo(repo_root)
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_file))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.chdir(repo_root)

    # ---- run 1: the generated code matches the licensed fingerprint ----
    set_attempts(repo_root, first_run_attempts)
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, seed=0, max_attempts=3,
    )

    attempts = field(result, "attempts")
    assert [field(a, "outcome") for a in attempts] == [a["outcome"] for a in first_run_attempts]

    log = read_log(repo_root)
    records = [e for e in log if e.get("call") == "write_attempt_record"]
    expected_overalls = ["pass" if a["outcome"] == "passed" else "fail" for a in first_run_attempts]
    assert [r["overall"] for r in records] == expected_overalls

    scan = plain(field(result, "license_scan"))
    assert scan["evaluated"] is True
    assert scan["blocked"] is True, "merge must be blocked by the license scan"
    assert scan["similarity_score"] >= scan["block_threshold"]
    assert REFERENCE_ID in match_ids(scan)

    manifest = read_manifest(repo_root)
    recorded = manifest["license_scan"]
    assert recorded["blocked"] is True
    assert recorded["evaluated"] is True
    assert recorded["similarity_score"] == pytest.approx(scan["similarity_score"])
    assert recorded["gate_version"] == scan["gate_version"]
    assert recorded["component_id"] == scan["component_id"]
    assert REFERENCE_ID in match_ids(recorded)
    assert manifest["attempts"] == len(first_run_attempts)
    assert [h["outcome"] for h in manifest["attempt_history"]] == [a["outcome"] for a in first_run_attempts]

    other_manifest = repo_root / "verification" / SLUG / ".provenance.json"
    if other_manifest.is_file():
        other = json.loads(other_manifest.read_text(encoding="utf-8"))
        assert other["license_scan"]["blocked"] is True

    readiness_before = len([e for e in read_log(repo_root) if e.get("call") == "check_readiness"])
    packet = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    readiness_after = len([e for e in read_log(repo_root) if e.get("call") == "check_readiness"])
    assert readiness_after > readiness_before, "review packet must read provenance-tracker's check_readiness"

    entries = packet_license_entries(packet)
    assert entries, "the license finding must appear in the review packet"
    flagged = [plain(field(e, "result")) for e in entries]
    assert any(r.get("blocked") is True for r in flagged)
    assert any(REFERENCE_ID in match_ids(r) for r in flagged if r.get("blocked") is True)

    # ---- run 2: a later, separate run whose scan is clean ----
    set_attempts(repo_root, [{"code": CLEAN_CODE, "outcome": "passed"}])
    result2 = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, seed=0, max_attempts=3,
    )
    scan2 = plain(field(result2, "license_scan"))
    assert scan2["evaluated"] is True
    assert scan2["blocked"] is False
    assert scan2["similarity_score"] < scan2["block_threshold"]

    manifest2 = read_manifest(repo_root)
    recorded2 = manifest2["license_scan"]
    assert recorded2["blocked"] is False, "a clean run must replace the manifest's license_scan"
    assert recorded2["similarity_score"] == pytest.approx(scan2["similarity_score"])
    assert REFERENCE_ID not in match_ids(recorded2) or recorded2["similarity_score"] < recorded2["block_threshold"]

    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    entries2 = packet_license_entries(packet2)
    for entry in entries2:
        r = plain(field(entry, "result"))
        assert r.get("blocked") is False, "the packet after the clean run must show the clean result"
        assert r.get("similarity_score") == pytest.approx(recorded2["similarity_score"])