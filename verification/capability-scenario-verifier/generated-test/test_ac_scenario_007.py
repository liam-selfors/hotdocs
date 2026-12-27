# hotdocs-criterion: sha256:fc3dc0a7dc07dbdb9741113ac836ee9f1b6e3d9c529e765b5c5701fd790ed1ee
import json
import shutil
from pathlib import Path

import capability_scenario_verifier


CAP = "P-X"
SCENARIO = "CS-X-001"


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
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": "
        + repr(versions)
        + ", \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def _product_source(cap_id, scenario_id, title):
    return (
        "---\n"
        "id: " + cap_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + cap_id + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n"
    )


def _component_source(slug, realizes):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug + " component\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [" + realizes + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug + "\n"
    )


def _build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author.log"
    run_log = tmp_path / "run.log"

    # Planted python adapter.
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _adapter_source({}))

    # Capabilities.
    _write(repo_root / "specs" / "product" / "x.md", _product_source(CAP, SCENARIO, "X capability"))
    _write(repo_root / "specs" / "product" / "y.md", _product_source("P-Y", "CS-Y-001", "Y capability"))

    # Realizing component and a non-realizing one.
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_source("foo", CAP))
    _write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")
    _write(repo_root / "specs" / "components" / "bar" / "component.md", _component_source("bar", "P-Y"))
    _write(repo_root / "gen" / "bar" / "bar.py", "OTHER = 1\n")

    # The generated test logs every run of itself.
    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(run_log)) + ", \"a\") as handle:\n"
        "        handle.write(\"ran\\n\")\n"
        "    assert True\n"
    )
    test_path = "verification/capabilities/" + CAP + "/generated-test/test_cs_x_001.py"

    author_src = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(author_log)) + ", \"a\") as handle:\n"
        "        handle.write(str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\", \"\") if isinstance(bundle, dict) else \"\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(test_path) + ", \"content\": " + repr(test_content) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")
    record_path = repo_root / "verification" / "capabilities" / CAP / ".provenance.json"
    assert record_path.is_file()

    first = capability_scenario_verifier.check_capability_provenance(CAP, repo_root)
    assert field(first, "hit") is True
    return repo_root, run_log


def _record(repo_root):
    path = repo_root / "verification" / "capabilities" / CAP / ".provenance.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _check(repo_root):
    return capability_scenario_verifier.check_capability_provenance(CAP, repo_root)


def test_code_byte_change_is_content_differs(tmp_path):
    repo_root, _ = _build(tmp_path)
    code = repo_root / "gen" / "foo" / "foo.py"
    data = code.read_bytes()
    assert data == b"VALUE = 1\n"
    code.write_bytes(b"VALUE = 2\n")
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "content differs"


def test_capability_spec_change_is_miss(tmp_path):
    repo_root, _ = _build(tmp_path)
    product = repo_root / "specs" / "product" / "x.md"
    product.write_text(product.read_text(encoding="utf-8") + "\nMore text.\n", encoding="utf-8")
    result = _check(repo_root)
    assert field(result, "hit") is False


def test_environment_versions_change(tmp_path):
    repo_root, _ = _build(tmp_path)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _adapter_source({"python": "3.14.7"}))
    result = _check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: python changed"]


def test_unrelated_changes_still_hit(tmp_path):
    repo_root, _ = _build(tmp_path)
    (repo_root / "gen" / "bar" / "bar.py").write_bytes(b"OTHER = 2\n")
    result = _check(repo_root)
    assert field(result, "hit") is True

    pycache = repo_root / "gen" / "foo" / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "foo.cpython-314.pyc").write_bytes(b"\x00\x01junk")
    result = _check(repo_root)
    assert field(result, "hit") is True
    shutil.rmtree(pycache)


def test_gates_after_change_rerun_and_new_hash(tmp_path):
    repo_root, run_log = _build(tmp_path)
    before_hash = _record(repo_root)["content_hash"]
    assert isinstance(before_hash, str) and before_hash.startswith("sha256:")
    runs_before = run_log.read_text(encoding="utf-8").count("ran\n") if run_log.exists() else 0
    assert runs_before >= 1

    (repo_root / "gen" / "foo" / "foo.py").write_bytes(b"VALUE = 2\n")
    miss = _check(repo_root)
    assert field(miss, "hit") is False
    assert field(miss, "reason") == "content differs"

    result = capability_scenario_verifier.run_capability_gates(CAP, repo_root, "m")
    assert field(result, "hit") is False

    runs_after = run_log.read_text(encoding="utf-8").count("ran\n")
    assert runs_after > runs_before

    after_hash = _record(repo_root)["content_hash"]
    assert isinstance(after_hash, str) and after_hash.startswith("sha256:")
    assert after_hash != before_hash