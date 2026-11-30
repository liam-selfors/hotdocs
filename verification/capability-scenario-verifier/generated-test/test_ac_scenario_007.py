# hotdocs-criterion: sha256:abc42e4e2e97a2e0acdf37a4d15416444381561893e8800fe2ba17eac7547757
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
MODEL = "claude-sonnet-5"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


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


def _test_author_source():
    content = "def test_x():\n    assert True\n"
    return (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    path = " + repr("verification/capabilities/" + CAPABILITY_ID + "/generated-test/test_")
        + " + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        \"component_id\": " + repr(CAPABILITY_ID) + ",\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": path, \"content\": " + repr(content) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


def _llm_endpoint_source():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )


def _component_md(slug, title, realizes):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: " + realizes + "\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "A fixture component.\n"
    )


def _product_md():
    return (
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n"
    )


def _build_repo(repo_root):
    repo_root = Path(repo_root)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _adapter_source({}))
    _write(repo_root / "gen" / "test-author" / "test_author.py", _test_author_source())
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source())
    _write(repo_root / "specs" / "product" / "x.md", _product_md())

    _write(repo_root / "specs" / "components" / "alpha" / "component.md",
           _component_md("alpha", "Alpha", "[" + CAPABILITY_ID + "]"))
    _write(repo_root / "gen" / "alpha" / "alpha.py", "VALUE = 1\n")

    _write(repo_root / "specs" / "components" / "beta" / "component.md",
           _component_md("beta", "Beta", "[]"))
    _write(repo_root / "gen" / "beta" / "beta.py", "OTHER = 1\n")
    return repo_root


def _record_path(repo_root):
    return Path(repo_root) / "verification" / "capabilities" / CAPABILITY_ID / ".provenance.json"


def _committed_hit(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")
    capability_scenario_verifier.run_capability_gates(
        CAPABILITY_ID, repo_root, MODEL, 0, None)
    assert _record_path(repo_root).is_file()
    check = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(check, "hit") is True
    return repo_root


def _change_one_byte(repo_root):
    path = Path(repo_root) / "gen" / "alpha" / "alpha.py"
    data = bytearray(path.read_bytes())
    index = data.index(b"1")
    data[index] = ord("2")
    path.write_bytes(bytes(data))


def test_code_byte_change_in_realizing_component_is_a_miss(tmp_path):
    repo_root = _committed_hit(tmp_path)
    _change_one_byte(repo_root)
    check = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(check, "hit") is False


def test_capability_product_spec_change_is_a_miss(tmp_path):
    repo_root = _committed_hit(tmp_path)
    product = Path(repo_root) / "specs" / "product" / "x.md"
    product.write_text(product.read_text() + "\nAn added line.\n")
    check = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(check, "hit") is False


def test_environment_versions_change_is_a_miss(tmp_path):
    repo_root = _committed_hit(tmp_path)
    _write(Path(repo_root) / "gen" / "kind-python" / "kind_python.py",
           _adapter_source({"python": "3.14.7"}))
    check = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(check, "hit") is False


def test_non_realizing_component_change_still_hits(tmp_path):
    repo_root = _committed_hit(tmp_path)
    path = Path(repo_root) / "gen" / "beta" / "beta.py"
    path.write_text("OTHER = 2\n")
    check = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(check, "hit") is True


def test_pycache_in_realizing_component_still_hits(tmp_path):
    repo_root = _committed_hit(tmp_path)
    pyc = Path(repo_root) / "gen" / "alpha" / "__pycache__" / "alpha.cpython-314.pyc"
    pyc.parent.mkdir(parents=True, exist_ok=True)
    pyc.write_bytes(b"\x00\x01fake bytecode\x02")
    check = capability_scenario_verifier.check_capability_provenance(CAPABILITY_ID, repo_root)
    assert field(check, "hit") is True


def test_run_after_change_reruns_and_records_new_content_hash(tmp_path):
    repo_root = _committed_hit(tmp_path)
    before = json.loads(_record_path(repo_root).read_text())["content_hash"]

    _change_one_byte(repo_root)
    result = capability_scenario_verifier.run_capability_gates(
        CAPABILITY_ID, repo_root, MODEL, 0, None)

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert report is not None
    assert CAPABILITY_ID in report
    entry = report[CAPABILITY_ID]
    scenario_ids = [field(s, "id") for s in field(entry, "scenarios")]
    assert "CS-X-001" in scenario_ids

    after = json.loads(_record_path(repo_root).read_text())["content_hash"]
    assert isinstance(after, str) and after.startswith("sha256:")
    assert after != before