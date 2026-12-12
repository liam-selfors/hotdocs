# hotdocs-criterion: sha256:919f7de853950fe5a490092bd3441c53c0863bb930d212652dd6d79f11fe29f1
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
MODEL = "claude-sonnet-5"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def kind_python_source(versions):
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": " + repr(versions) + ", "
        "\"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def build_fixture(repo_root, author_log, run_log):
    # Capability
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # Realizing component
    write(
        repo_root / "specs" / "components" / "zero-impl" / "component.md",
        "---\n"
        "id: comp-zero-impl\n"
        "title: Zero Impl\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Zero Impl\n",
    )
    write(repo_root / "gen" / "zero-impl" / "zero_impl.py", "VALUE = 1\n")

    # Non-realizing component
    write(
        repo_root / "specs" / "components" / "other" / "component.md",
        "---\n"
        "id: comp-other\n"
        "title: Other\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: []\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Other\n",
    )
    write(repo_root / "gen" / "other" / "other.py", "OTHER = 1\n")

    # Planted python adapter
    write(repo_root / "gen" / "kind-python" / "kind_python.py", kind_python_source({}))

    # Generated test content: records each time it actually runs
    generated_content = (
        "def test_x():\n"
        "    with open(" + repr(str(run_log)) + ", \"a\") as f:\n"
        "        f.write(\"ran\\n\")\n"
        "    assert True\n"
    )

    # Fake test-author
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"] if isinstance(bundle, dict) else getattr(bundle, \"criterion_id\")\n"
        "    with open(" + repr(str(author_log)) + ", \"a\") as f:\n"
        "        f.write(str(cid) + \"\\n\")\n"
        "    name = \"test_\" + str(cid).lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": \"comp-zero-impl\",\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/\" + name,\n"
        "                 \"content\": " + repr(generated_content) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"


def read_record(repo_root):
    return json.loads(record_path(repo_root).read_text(encoding="utf-8"))


def check_hit(repo_root):
    result = capability_scenario_verifier.check_capability_provenance(CAP_ID, repo_root)
    return field(result, "hit"), result


def count_lines(path):
    p = Path(path)
    if not p.exists():
        return 0
    return len([line for line in p.read_text(encoding="utf-8").splitlines() if line.strip()])


def test_ac_scenario_007_content_hash_tracks_code_spec_and_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    author_log = logs / "author.log"
    run_log = logs / "run.log"
    build_fixture(repo_root, author_log, run_log)

    # Establish a committed record that is a hit.
    first = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, MODEL, 0, None)
    assert field(first, "hit") is False
    first_report = field(first, "capability_scenario_report")
    assert first_report is not None
    assert field(first_report[CAP_ID], "overall") == "pass", first_report
    assert record_path(repo_root).is_file()
    hash_before = read_record(repo_root)["content_hash"]
    assert isinstance(hash_before, str) and hash_before.startswith("sha256:")
    runs_after_first = count_lines(run_log)
    assert runs_after_first >= 1

    hit, result = check_hit(repo_root)
    assert hit is True
    assert field(result, "capability_scenario_report") is not None

    # A non-realizing component's file changes: still a hit.
    other_file = repo_root / "gen" / "other" / "other.py"
    other_file.write_text("OTHER = 2\n", encoding="utf-8")
    hit, _ = check_hit(repo_root)
    assert hit is True

    # A __pycache__ file appears in a realizing component: still a hit.
    pyc = repo_root / "gen" / "zero-impl" / "__pycache__" / "zero_impl.cpython-314.pyc"
    pyc.parent.mkdir(parents=True, exist_ok=True)
    pyc.write_bytes(b"\x00\x01\x02junk")
    hit, _ = check_hit(repo_root)
    assert hit is True

    # One byte of a realizing component's code changes: miss.
    code_file = repo_root / "gen" / "zero-impl" / "zero_impl.py"
    original_code = code_file.read_bytes()
    changed_code = original_code.replace(b"1", b"2", 1)
    assert len(changed_code) == len(original_code) and changed_code != original_code
    code_file.write_bytes(changed_code)
    hit, result = check_hit(repo_root)
    assert hit is False
    code_file.write_bytes(original_code)
    hit, _ = check_hit(repo_root)
    assert hit is True

    # The capability's own specs/product file changes: miss.
    product_file = repo_root / "specs" / "product" / "x.md"
    original_product = product_file.read_bytes()
    product_file.write_bytes(original_product + b"\n")
    hit, _ = check_hit(repo_root)
    assert hit is False
    product_file.write_bytes(original_product)
    hit, _ = check_hit(repo_root)
    assert hit is True

    # The planted python adapter reports different versions: miss.
    adapter_file = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter_file.write_text(kind_python_source({"python": "3.14.7"}), encoding="utf-8")
    hit, _ = check_hit(repo_root)
    assert hit is False
    adapter_file.write_text(kind_python_source({}), encoding="utf-8")
    hit, _ = check_hit(repo_root)
    assert hit is True

    # After the first change, run_capability_gates re-runs the scenarios
    # and records a different content_hash.
    code_file.write_bytes(changed_code)
    second = capability_scenario_verifier.run_capability_gates(CAP_ID, repo_root, MODEL, 0, None)
    assert field(second, "hit") is False
    assert count_lines(run_log) > runs_after_first
    hash_after = read_record(repo_root)["content_hash"]
    assert isinstance(hash_after, str) and hash_after.startswith("sha256:")
    assert hash_after != hash_before