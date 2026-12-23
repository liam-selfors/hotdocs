# hotdocs-criterion: sha256:1ae0ed02db707fe25ce455cb4bc642b193dc856930fbb677f93c1c726144883e
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-ZERO"
TEST_REL = "verification/capabilities/P-ZERO/generated-test/test_cs_zero_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _adapter_source(versions):
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": " + repr(versions) + ", "
        "\"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def _build_fixture(repo_root, author_log, run_log):
    # The capability
    _write(
        repo_root / "specs" / "product" / "zero-edit.md",
        "---\n"
        "id: P-ZERO\n"
        "title: Zero Edit\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-ZERO\n"
        "\n"
        "A capability.\n"
        "\n"
        "### CS-ZERO-001\n"
        "\n"
        "Covers: P-ZERO\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )

    # A realizing component
    _write(
        repo_root / "specs" / "components" / "alpha" / "component.md",
        "---\n"
        "id: comp-alpha\n"
        "title: Alpha\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-ZERO]\n"
        "sealed: false\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Alpha\n",
    )
    (repo_root / "gen" / "alpha").mkdir(parents=True, exist_ok=True)
    (repo_root / "gen" / "alpha" / "alpha.py").write_bytes(b"VALUE = 1\n")

    # A component that does not realize the capability
    _write(
        repo_root / "specs" / "components" / "beta" / "component.md",
        "---\n"
        "id: comp-beta\n"
        "title: Beta\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: []\n"
        "sealed: false\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Beta\n",
    )
    (repo_root / "gen" / "beta").mkdir(parents=True, exist_ok=True)
    (repo_root / "gen" / "beta" / "beta.py").write_bytes(b"OTHER = 1\n")

    # Planted python adapter
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _adapter_source({}))

    # The generated test: records each run in run_log
    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(run_log)) + ", \"a\") as f:\n"
        "        f.write(\"ran\\n\")\n"
        "    assert True\n"
    )

    # Fake test-author
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "PATH = " + repr(TEST_REL) + "\n"
        "\n"
        "\n"
        "def _get(value, name):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name)\n"
        "    return getattr(value, name, None)\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, \"a\") as f:\n"
        "        f.write(str(_get(bundle, \"criterion_id\")) + \"\\n\")\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding=\"utf-8\")\n"
        "    return {\n"
        "        \"component_id\": _get(bundle, \"component_id\"),\n"
        "        \"criterion_id\": _get(bundle, \"criterion_id\"),\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": PATH, \"content\": CONTENT},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _record(repo_root):
    path = repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _runs(run_log):
    if not run_log.exists():
        return 0
    return len([l for l in run_log.read_text().splitlines() if l.strip()])


def test_ac_scenario_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    author_log = logs / "author.log"
    run_log = logs / "run.log"
    _build_fixture(repo_root, author_log, run_log)

    # A current record
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    assert _runs(run_log) >= 1

    first = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(first, "hit") is True
    before_hash = _record(repo_root)["content_hash"]
    assert isinstance(before_hash, str) and before_hash.startswith("sha256:")

    alpha = repo_root / "gen" / "alpha" / "alpha.py"
    product = repo_root / "specs" / "product" / "zero-edit.md"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"

    # Product file change -> miss
    original_product = product.read_bytes()
    product.write_bytes(original_product + b"\nMore description.\n")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is False
    product.write_bytes(original_product)
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is True

    # Environment change -> miss with environment differs
    adapter.write_text(_adapter_source({"python": "3.14.7"}), encoding="utf-8")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is False
    assert field(res, "reason") == "environment differs"
    assert list(field(res, "environment_changes")) == ["python: python changed"]
    adapter.write_text(_adapter_source({}), encoding="utf-8")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is True

    # Non-realizing component change -> still hit
    (repo_root / "gen" / "beta" / "beta.py").write_bytes(b"OTHER = 2\n")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is True

    # __pycache__ file in a realizing component -> still hit
    pyc_dir = repo_root / "gen" / "alpha" / "__pycache__"
    pyc_dir.mkdir(parents=True, exist_ok=True)
    (pyc_dir / "alpha.cpython-314.pyc").write_bytes(b"\x00\x01\x02junk")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is True

    # One byte of a realizing component's code changes -> content differs
    assert alpha.read_bytes() == b"VALUE = 1\n"
    alpha.write_bytes(b"VALUE = 2\n")
    res = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    assert field(res, "hit") is False
    assert field(res, "reason") == "content differs"

    # Re-run after the change: scenarios re-run, new content_hash recorded
    runs_before = _runs(run_log)
    capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, "m")
    assert _runs(run_log) > runs_before
    after_hash = _record(repo_root)["content_hash"]
    assert isinstance(after_hash, str) and after_hash.startswith("sha256:")
    assert after_hash != before_hash