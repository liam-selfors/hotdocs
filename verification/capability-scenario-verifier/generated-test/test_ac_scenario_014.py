# hotdocs-criterion: sha256:b820530a04b0ed39cb347fef6afa097e7cf230744a055b0c4aadd903579a1924
import hashlib
import json
from pathlib import Path

import capability_scenario_verifier


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    repo_root = Path(repo_root)

    # Planted python kind adapter, as the test spec gives it.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # The realizing component comp-foo.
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
    _write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    # Glossary.
    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    # The capability P-X with one generated-test scenario.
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

    # Fake test-author: logs each bundle as JSON, returns the fixed result.
    log = repo_root / "calls.jsonl"
    result = {
        "component_id": "capabilities/P-X",
        "criterion_id": "CS-X-001",
        "model": "m",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": {"path": TEST_REL, "content": TEST_CONTENT},
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(dict(bundle), default=str) + '\\n')\n"
        "    return " + repr(result) + "\n",
    )

    # Fake llm-endpoint (never expected to be needed here).
    response = {
        "text": "ok",
        "model": "m",
        "backend": "fake",
        "model_call_error": None,
    }
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return " + repr(response) + "\n",
    )

    # No file under verification/capabilities/P-X/.
    assert not (repo_root / "verification" / "capabilities" / "P-X").exists()
    return log


def _read_bundles(log):
    if not Path(log).exists():
        return []
    return [
        json.loads(line)
        for line in Path(log).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _criterion_hex(bundle):
    keyed = {
        k: bundle[k]
        for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    }
    text = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _run_steps(repo_root, header_for):
    repo_root = Path(repo_root)
    log = _build_fixture(repo_root)

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    bundles = _read_bundles(log)
    assert len(bundles) >= 1
    header = header_for(bundles[0])

    test_path = repo_root / TEST_REL
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_path.write_text(header + "\n" + TEST_CONTENT, encoding="utf-8")

    prov = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    if prov.exists():
        prov.unlink()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    return _read_bundles(log)


def test_current_committed_test_is_reused(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    bundles = _run_steps(
        repo_root,
        lambda bundle: "# hotdocs-criterion: sha256:" + _criterion_hex(bundle),
    )

    assert len(bundles) == 1


def test_stale_committed_test_is_authored_again(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    bundles = _run_steps(
        repo_root,
        lambda bundle: "# hotdocs-criterion: sha256:0000",
    )

    assert len(bundles) == 2