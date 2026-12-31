# hotdocs-criterion: sha256:f22cf39b6e5d9b54d99c94bb80368132490a20ac3607d1c70cb5e54d2001e776
import hashlib
import json
from pathlib import Path

import llm_vision
import provenance_tracker
import provenance_tracker_ui
import ui_style


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt_field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


SLUGS = ["alpha", "beta", "gamma"]
UPPER = {"alpha": "ALPHA", "beta": "BETA", "gamma": "GAMMA"}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def spec_hash(repo_root, slug):
    base = repo_root / "specs" / "components" / slug
    h = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(base)).encode("utf-8"))
            h.update(p.read_bytes())
    return "sha256:" + h.hexdigest()


def build_component(repo_root, slug):
    up = UPPER[slug]
    base = repo_root / "specs" / "components" / slug
    write(
        base / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: false\n"
        "depends_on: []\n"
        "---\n\n"
        "# " + slug.capitalize() + "\n\n"
        "A small fixture component.\n",
    )
    write(
        base / "requirements" / ("R-" + up + "-001.md"),
        "# R-" + up + "-001\n\n"
        "The component returns a greeting.\n",
    )
    write(
        base / "acceptance" / ("AC-" + up + "-001.md"),
        "# AC-" + up + "-001\n\n"
        "Covers: R-" + up + "-001\n"
        "Kind: compiled\n\n"
        "Given nothing, when greet is called, then it returns hello.\n",
    )
    write(
        base / "interface" / "library.md",
        "# Library\n\n"
        "```\ngreet() -> str\n```\n",
    )
    write(base / "constraints.md", "# Constraints\n\nNone.\n")


FAKE_CHECKER = (
    "import hashlib\n"
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "STATE_PATH = Path(__STATE__)\n"
    "LOG_PATH = Path(__LOG__)\n"
    "\n"
    "\n"
    "def _log(line):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
    "\n"
    "def _get(value, name, default=None):\n"
    "    if isinstance(value, dict):\n"
    "        return value.get(name, default)\n"
    "    return getattr(value, name, default)\n"
    "\n"
    "\n"
    "def _component_id(args, kwargs):\n"
    "    if 'component_id' in kwargs:\n"
    "        return kwargs['component_id']\n"
    "    for a in list(args) + list(kwargs.values()):\n"
    "        if isinstance(a, str) and a.startswith('comp-'):\n"
    "            return a\n"
    "        cid = _get(a, 'component_id')\n"
    "        if isinstance(cid, str):\n"
    "            return cid\n"
    "    return None\n"
    "\n"
    "\n"
    "def _repo_root(args, kwargs):\n"
    "    if 'repo_root' in kwargs:\n"
    "        return Path(kwargs['repo_root'])\n"
    "    for a in args:\n"
    "        if isinstance(a, Path):\n"
    "            return a\n"
    "    return STATE_PATH.parent\n"
    "\n"
    "\n"
    "def _spec_hash(repo_root, component_id):\n"
    "    slug = component_id[len('comp-'):]\n"
    "    base = Path(repo_root) / 'specs' / 'components' / slug\n"
    "    h = hashlib.sha256()\n"
    "    for p in sorted(base.rglob('*')):\n"
    "        if p.is_file():\n"
    "            h.update(str(p.relative_to(base)).encode('utf-8'))\n"
    "            h.update(p.read_bytes())\n"
    "    return 'sha256:' + h.hexdigest()\n"
    "\n"
    "\n"
    "def _key(component_id, repo_root):\n"
    "    slug = component_id[len('comp-'):]\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': _spec_hash(repo_root, component_id),\n"
    "        'indirect_code': 'sha256:ic-' + slug,\n"
    "        'testing_hash': 'sha256:th-' + slug,\n"
    "        'environment': {'python': 'fake'},\n"
    "    }\n"
    "\n"
    "\n"
    "def current_sealed_key(*args, **kwargs):\n"
    "    _log('current_sealed_key ' + str(_component_id(args, kwargs)))\n"
    "    return None\n"
    "\n"
    "\n"
    "def current_provenance_key(*args, **kwargs):\n"
    "    cid = _component_id(args, kwargs)\n"
    "    _log('current_provenance_key ' + str(cid))\n"
    "    return _key(cid, _repo_root(args, kwargs))\n"
    "\n"
    "\n"
    "def _miss(cid, key, reason):\n"
    "    return {\n"
    "        'component_id': cid,\n"
    "        'hit': False,\n"
    "        'reason': reason,\n"
    "        'miss_reason': reason,\n"
    "        'provenance_key': key,\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_only': False,\n"
    "    }\n"
    "\n"
    "\n"
    "def check_provenance(*args, **kwargs):\n"
    "    cid = _component_id(args, kwargs)\n"
    "    _log('check_provenance ' + str(cid))\n"
    "    key = _key(cid, _repo_root(args, kwargs))\n"
    "    state = json.loads(STATE_PATH.read_text(encoding='utf-8'))\n"
    "    rec = state.get(cid)\n"
    "    if rec is None:\n"
    "        return _miss(cid, key, 'no provenance for current spec state (no manifest)')\n"
    "    if rec['spec_bundle_hash'] != key['spec_bundle_hash']:\n"
    "        return _miss(cid, key, 'no provenance for current spec state (spec changed)')\n"
    "    return {\n"
    "        'component_id': cid,\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'miss_reason': None,\n"
    "        'provenance_key': key,\n"
    "        'verification_report': {'overall': rec['overall'], 'requirement_results': rec['requirement_results'], 'criteria': []},\n"
    "        'license_scan': {'blocked': False, 'findings': []},\n"
    "        'secret_scan': {'flagged': False, 'matches': []},\n"
    "        'environment_only': False,\n"
    "    }\n"
    "\n"
    "\n"
    "def check_sealed_provenance(*args, **kwargs):\n"
    "    cid = _component_id(args, kwargs)\n"
    "    _log('check_sealed_provenance ' + str(cid))\n"
    "    return _miss(cid, None, 'not sealed')\n"
)


FAKE_SCANNER = (
    "def scan(repo_root):\n"
    "    return {'flagged': False, 'matches': []}\n"
)


FAKE_ORCHESTRATOR = (
    "from pathlib import Path\n"
    "\n"
    "LOG_PATH = Path(__LOG__)\n"
    "\n"
    "\n"
    "def verify(component_id, repo_root, mutate=False):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write('verify ' + str(component_id) + '\\n')\n"
    "    return {'component_id': component_id, 'overall': 'pass', 'requirement_results': {}, 'criteria': []}\n"
)


FAKE_ASSEMBLER = (
    "def criterion_headers(component_id, repo_root):\n"
    "    return {}\n"
)


def write_manifest(repo_root, slug):
    cid = "comp-" + slug
    write(
        repo_root / "gen" / slug / ".provenance.json",
        json.dumps(
            {
                "component_id": cid,
                "spec_bundle_hash": spec_hash(repo_root, cid[len("comp-"):]),
                "indirect_code": "sha256:ic-" + slug,
                "testing_hash": "sha256:th-" + slug,
            },
            indent=2,
        ),
    )
    write(repo_root / "gen" / slug / (slug + ".py"), "def greet():\n    return 'hello'\n")


def generation_result(cid):
    return {
        "component_id": cid,
        "model": "anthropic:claude-opus-5-5",
        "files": ["gen/" + cid[len("comp-"):] + "/" + cid[len("comp-"):] + ".py"],
        "model_call_error": None,
    }


def verification_report(cid, passed):
    up = UPPER[cid[len("comp-"):]]
    rid = "R-" + up + "-001"
    result = "pass" if passed else "fail"
    crit = {"criterion_id": "AC-" + up + "-001", "covers": rid, "result": result}
    if not passed:
        crit["failure_origin"] = "implementation"
    return {
        "component_id": cid,
        "overall": result,
        "requirement_results": {rid: result},
        "criteria": [crit],
    }


def simulate_generate(repo_root, state_path, slug, passed):
    cid = "comp-" + slug
    h = spec_hash(repo_root, slug)
    provenance_tracker.write_attempt_record(
        cid, generation_result(cid), verification_report(cid, passed), h, repo_root
    )
    if passed:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        up = UPPER[slug]
        state[cid] = {
            "spec_bundle_hash": h,
            "overall": "pass",
            "requirement_results": {"R-" + up + "-001": "pass"},
        }
        state_path.write_text(json.dumps(state), encoding="utf-8")
        write_manifest(repo_root, slug)


def attempt_count(repo_root, cid):
    d = repo_root / ".hotdocs" / "attempts" / cid
    if not d.is_dir():
        return 0
    return len(list(d.glob("*.json")))


def comp_hit(report, cid):
    comps = field(report, "components")
    entry = comps[cid]
    return bool(field(entry, "hit"))


def comp_overall(report, cid):
    entry = field(report, "components")[cid]
    vr = opt_field(entry, "verification_report")
    return None if vr is None else opt_field(vr, "overall")


def test_cs_merge_visibility_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "checker.log"
    log_path.write_text("", encoding="utf-8")
    state_path = tmp_path / "provenance-state.json"
    state_path.write_text("{}", encoding="utf-8")

    for slug in SLUGS:
        build_component(repo_root, slug)

    write(
        repo_root / "verification" / "corpus-graph.json",
        json.dumps(
            {
                "nodes": [{"id": "comp-" + s, "kind": "component"} for s in SLUGS],
                "edges": [],
            }
        ),
    )

    checker_src = FAKE_CHECKER.replace("__STATE__", repr(str(state_path))).replace(
        "__LOG__", repr(str(log_path))
    )
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", FAKE_SCANNER)
    write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        FAKE_ORCHESTRATOR.replace("__LOG__", repr(str(log_path))),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        FAKE_ASSEMBLER,
    )

    # Step 1: a change touching all three; alpha and beta generate and
    # verify, gamma fails verification.
    simulate_generate(repo_root, state_path, "alpha", True)
    simulate_generate(repo_root, state_path, "beta", True)
    simulate_generate(repo_root, state_path, "gamma", False)

    first = provenance_tracker.check_readiness(repo_root)

    assert field(first, "ready") is False
    assert comp_hit(first, "comp-alpha")
    assert comp_hit(first, "comp-beta")
    assert comp_overall(first, "comp-alpha") == "pass"
    assert comp_overall(first, "comp-beta") == "pass"
    gamma_entry = field(first, "components")["comp-gamma"]
    gamma_ok = field(gamma_entry, "hit") and comp_overall(first, "comp-gamma") == "pass"
    assert not gamma_ok

    reasons = list(field(first, "not_ready_reasons"))
    gamma_reasons = [r for r in reasons if "comp-gamma" in r]
    assert gamma_reasons, reasons
    assert all(r.strip() for r in gamma_reasons)
    assert not any("comp-alpha" in r for r in reasons), reasons
    assert not any("comp-beta" in r for r in reasons), reasons

    # The failing requirement is recoverable from durable records alone.
    assert provenance_tracker.last_requirement_failures("comp-gamma", repo_root) == [
        "R-GAMMA-001"
    ]

    # Step 2: edit gamma's spec, regenerate only gamma.
    req = repo_root / "specs" / "components" / "gamma" / "requirements" / "R-GAMMA-001.md"
    req.write_text(
        "# R-GAMMA-001\n\nThe component returns a greeting, exactly the string hello.\n",
        encoding="utf-8",
    )
    simulate_generate(repo_root, state_path, "gamma", True)

    second = provenance_tracker.check_readiness(repo_root)

    assert comp_hit(second, "comp-alpha")
    assert comp_hit(second, "comp-beta")
    assert comp_overall(second, "comp-alpha") == "pass"
    assert comp_overall(second, "comp-beta") == "pass"
    assert comp_hit(second, "comp-gamma")
    assert comp_overall(second, "comp-gamma") == "pass"
    second_reasons = list(field(second, "not_ready_reasons"))
    assert not any("comp-" in r for r in second_reasons), second_reasons
    assert field(second, "ready") is True

    # Unchanged components were not regenerated: one attempt each.
    assert attempt_count(repo_root, "comp-alpha") == 1
    assert attempt_count(repo_root, "comp-beta") == 1
    assert attempt_count(repo_root, "comp-gamma") == 2

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-alpha" in log_lines
    assert "check_provenance comp-beta" in log_lines
    assert "check_provenance comp-gamma" in log_lines