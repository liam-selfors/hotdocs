# hotdocs-criterion: sha256:ee88abcc3c7c88397536428b1f5ec8687110d529913509d1c47801245a60c230
import hashlib
import json
from pathlib import Path

import capability_scenario_verifier


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    repo_root = Path(repo_root)
    calls = repo_root / "calls.jsonl"

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        "FOO_IFACE",
    )
    _write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)

    result = {
        "component_id": "capabilities/P-X",
        "criterion_id": "CS-X-001",
        "model": "m",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": {"path": TEST_REL, "content": TEST_BODY},
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }
    author_src = (
        "import json\n"
        "\n"
        "CALLS = " + repr(str(calls)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(bundle) + '\\n')\n"
        "    out = dict(RESULT)\n"
        "    out['file'] = dict(RESULT['file'])\n"
        "    out['model'] = model\n"
        "    out['seed'] = seed\n"
        "    return out\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)
    return calls


def _read_calls(calls):
    if not calls.exists():
        return []
    return [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines() if line.strip()]


def _criterion_hex(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    text = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _run(tmp_path, header_for):
    repo_root = Path(tmp_path)
    calls = _build_fixture(repo_root)

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    recorded = _read_calls(calls)
    assert len(recorded) == 1, recorded
    bundle = recorded[0]

    header = header_for(bundle)
    test_path = repo_root / TEST_REL
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_path.write_text(header + "\n" + TEST_BODY, encoding="utf-8")

    prov = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    prov.unlink(missing_ok=True)

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    return _read_calls(calls)


def test_current_committed_test_is_reused(tmp_path):
    bundles = _run(
        tmp_path,
        lambda bundle: "# hotdocs-criterion: sha256:" + _criterion_hex(bundle),
    )
    assert len(bundles) == 1


def test_stale_committed_test_is_authored_again(tmp_path):
    bundles = _run(tmp_path, lambda bundle: "# hotdocs-criterion: sha256:0000")
    assert len(bundles) == 2