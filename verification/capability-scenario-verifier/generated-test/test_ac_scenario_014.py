# hotdocs-criterion: sha256:526af3b2e53e28602d4742f84204116a46b905313debc9daef5d55df3dcabfb7
import hashlib
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    # planted python adapter
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # realizing component comp-foo
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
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

    # glossary
    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    # capability P-X with one generated-test scenario
    _write(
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
        "Given a running system\n"
        "When it is exercised\n"
        "Then it passes\n"
        "```\n",
    )

    # fake test-author
    log_path = str(repo_root / "calls.jsonl")
    result = {
        "model_call_error": None,
        "file": {"path": TEST_REL, "content": TEST_BODY},
    }
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "LOG = " + repr(log_path) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as f:\n"
        "        f.write(json.dumps(bundle, default=str) + \"\\n\")\n"
        "    return " + repr(result) + "\n",
    )

    # fake llm-endpoint
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _read_calls(repo_root):
    path = repo_root / "calls.jsonl"
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _criterion_hex(bundle):
    keyed = {
        k: bundle[k]
        for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    }
    text = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("header_kind,expected_calls", [("current", 1), ("stale", 2)])
def test_committed_current_test_is_reused(tmp_path, header_kind, expected_calls):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    assert not (repo_root / "verification" / "capabilities" / "P-X").exists()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    calls = _read_calls(repo_root)
    assert len(calls) == 1, "author_test was expected to be called once on the first run"

    if header_kind == "current":
        header = "# hotdocs-criterion: sha256:" + _criterion_hex(calls[0])
    else:
        header = "# hotdocs-criterion: sha256:0000"

    test_file = repo_root / TEST_REL
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(header + "\n" + TEST_BODY, encoding="utf-8")

    provenance = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    if provenance.exists():
        provenance.unlink()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    assert len(_read_calls(repo_root)) == expected_calls