# hotdocs-criterion: sha256:01d6f29f2b5acd4e52336ca567e507f7377657c5ab5e8cc6bec00df4e7bfe6e5
import json
from pathlib import Path

import capability_scenario_verifier


CAP = "P-X"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ADAPTER_EMPTY = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

ADAPTER_VERSIONED = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"python\": \"3.14.7\"},\n"
    "            \"lockfile_sha256\": None, \"interpreter\": sys.executable}\n"
)


def component_md(slug, realizes):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + realizes + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )


def product_md(pid, suffix):
    sid = "CS-" + suffix + "-001"
    return (
        "---\n"
        "id: " + pid + "\n"
        "title: Capability " + suffix + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability " + suffix + "\n"
        "\n"
        "### " + sid + "\n"
        "\n"
        "Covers: " + pid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a fixture\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n"
    )


def build_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "author.log"

    write(repo / "specs" / "product" / "x.md", product_md("P-X", "X"))
    write(repo / "specs" / "product" / "y.md", product_md("P-Y", "Y"))

    write(repo / "specs" / "components" / "foo" / "component.md", component_md("foo", "P-X"))
    write(repo / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    write(repo / "specs" / "components" / "bar" / "component.md", component_md("bar", "P-Y"))
    write(repo / "gen" / "bar" / "bar.py", "OTHER = 1\n")

    write(repo / "gen" / "kind-python" / "kind_python.py", ADAPTER_EMPTY)

    author_src = (
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log)) + ", \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": None,\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\n"
        "            \"path\": \"verification/capabilities/\" + " + repr(CAP) + " + \"/generated-test/\" + name,\n"
        "            \"content\": \"def test_x():\\n    assert True\\n\",\n"
        "        },\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )
    write(repo / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )
    write(repo / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)
    return repo, log


def record_path(repo):
    return repo / "verification" / "capabilities" / CAP / ".provenance.json"


def check(repo):
    return capability_scenario_verifier.check_capability_provenance(CAP, repo)


def test_ac_scenario_007(tmp_path):
    repo, log = build_repo(tmp_path)

    first = capability_scenario_verifier.run_capability_gates(CAP, repo, "m")
    assert field(first, "hit") is False
    rec_file = record_path(repo)
    assert rec_file.is_file()
    record = json.loads(rec_file.read_text(encoding="utf-8"))
    assert record["realizing_components"] == ["comp-foo"]
    old_hash = record["content_hash"]
    assert isinstance(old_hash, str) and old_hash.startswith("sha256:")

    # The hit.
    base = check(repo)
    assert field(base, "hit") is True
    assert field(base, "reason") is None

    # 1. One byte of a realizing component's code changes.
    foo = repo / "gen" / "foo" / "foo.py"
    foo_orig = foo.read_bytes()
    foo.write_bytes(b"VALUE = 2\n")
    r = check(repo)
    assert field(r, "hit") is False
    assert field(r, "reason") == "content differs"
    foo.write_bytes(foo_orig)
    assert field(check(repo), "hit") is True

    # 2. The capability's own specs/product file changes.
    prod = repo / "specs" / "product" / "x.md"
    prod_orig = prod.read_bytes()
    prod.write_bytes(prod_orig + b"\n")
    r = check(repo)
    assert field(r, "hit") is False
    prod.write_bytes(prod_orig)
    assert field(check(repo), "hit") is True

    # 3. The planted python adapter reports different versions.
    adapter = repo / "gen" / "kind-python" / "kind_python.py"
    adapter.write_text(ADAPTER_VERSIONED, encoding="utf-8")
    r = check(repo)
    assert field(r, "hit") is False
    assert field(r, "reason") == "environment differs"
    assert list(field(r, "environment_changes")) == ["python: python changed"]
    adapter.write_text(ADAPTER_EMPTY, encoding="utf-8")
    assert field(check(repo), "hit") is True

    # 4. A non-realizing component's file, or a __pycache__ file, changes.
    bar = repo / "gen" / "bar" / "bar.py"
    bar.write_bytes(b"OTHER = 2\n")
    r = check(repo)
    assert field(r, "hit") is True
    pyc = repo / "gen" / "foo" / "__pycache__" / "foo.cpython-314.pyc"
    pyc.parent.mkdir(parents=True, exist_ok=True)
    pyc.write_bytes(b"\x00junk")
    r = check(repo)
    assert field(r, "hit") is True

    # 5. run_capability_gates after the first change re-runs the scenarios.
    foo.write_bytes(b"VALUE = 2\n")
    fresh = capability_scenario_verifier.run_capability_gates(CAP, repo, "m")
    assert field(fresh, "hit") is False
    assert field(fresh, "reason") == "content differs"
    report = field(fresh, "capability_scenario_report")
    assert report is not None
    entry = report[CAP] if isinstance(report, dict) else getattr(report, CAP)
    scenarios = field(entry, "scenarios")
    assert [field(s, "id") for s in scenarios] == ["CS-X-001"]

    new_record = json.loads(rec_file.read_text(encoding="utf-8"))
    assert new_record["content_hash"] != old_hash
    assert field(check(repo), "hit") is True