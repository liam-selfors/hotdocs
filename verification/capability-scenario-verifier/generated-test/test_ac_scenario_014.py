# hotdocs-criterion: sha256:952aeae23fe2af60bdf53d46f69352c2d64cbd89d157332a557b34a5e5fca718
import hashlib
import json
import os
import sys
from pathlib import Path

import capability_scenario_verifier


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    # The planted python adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # The realizing component comp-foo.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        "FOO_IFACE",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def foo():\n    return 1\n",
    )

    # The glossary.
    write(repo_root / "specs" / "glossary.md", "GLOSS")

    # The capability P-X with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Given a foo\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )

    calls = repo_root / "calls.jsonl"
    result = {
        "model_call_error": None,
        "file": {"path": TEST_REL, "content": TEST_BODY},
    }

    # Fake test-author.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "CALLS = " + repr(str(calls)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(CALLS, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(bundle, default=str) + \"\\n\")\n"
        "    return {\"model_call_error\": RESULT[\"model_call_error\"],\n"
        "            \"file\": dict(RESULT[\"file\"])}\n",
    )

    # Fake llm-endpoint (unused by a generated-test scenario).
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    assert not (repo_root / "verification" / "capabilities" / "P-X").exists()
    return repo_root, calls


def read_calls(calls):
    if not calls.exists():
        return []
    return [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines() if line.strip()]


def criterion_hex(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    text = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_steps(repo_root, calls, header_for):
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    recorded = read_calls(calls)
    assert len(recorded) == 1, recorded
    bundle = recorded[0]

    header = header_for(bundle)
    test_path = repo_root / TEST_REL
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_path.write_text(header + "\n" + TEST_BODY, encoding="utf-8")

    record = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    if record.exists():
        os.remove(record)
    assert not record.exists()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    return read_calls(calls)


def test_current_committed_test_is_reused(tmp_path):
    repo_root, calls = build_repo(tmp_path / "repo")
    recorded = run_steps(
        repo_root,
        calls,
        lambda bundle: "# hotdocs-criterion: sha256:" + criterion_hex(bundle),
    )
    assert len(recorded) == 1, recorded


def test_stale_committed_test_is_authored_again(tmp_path):
    repo_root, calls = build_repo(tmp_path / "repo")
    recorded = run_steps(
        repo_root,
        calls,
        lambda bundle: "# hotdocs-criterion: sha256:0000",
    )
    assert len(recorded) == 2, recorded