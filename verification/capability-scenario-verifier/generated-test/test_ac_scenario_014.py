# hotdocs-criterion: sha256:ca278cebd90eddb44860ce7dcb0015af571df94a53de8801836792351f58d244
import hashlib
import json
import sys
from pathlib import Path

import capability_scenario_verifier


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
    _write(repo_root / "gen" / "foo" / "foo.py", "def f():\n    return 1\n")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    calls_path = str(repo_root / "calls.jsonl")
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "CALLS = " + repr(calls_path) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(CALLS, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(bundle, default=str) + \"\\n\")\n"
        "    return {\"model_call_error\": None, \"file\": {\"path\": "
        + repr(TEST_REL)
        + ", \"content\": "
        + repr(TEST_CONTENT)
        + "}}\n",
    )


def _bundles(repo_root):
    path = repo_root / "calls.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _hex_for(bundle):
    keyed = {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")}
    text = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _run_scenario(tmp_path, header_for):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    assert not (repo_root / "verification" / "capabilities" / "P-X").exists()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    first = _bundles(repo_root)
    assert len(first) == 1
    header = header_for(first[0])

    test_file = repo_root / TEST_REL
    _write(test_file, header + "\n" + TEST_CONTENT)
    (repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json").unlink(missing_ok=True)

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    return _bundles(repo_root)


def test_current_committed_test_is_reused(tmp_path):
    bundles = _run_scenario(
        tmp_path, lambda bundle: "# hotdocs-criterion: sha256:" + _hex_for(bundle)
    )
    assert len(bundles) == 1


def test_stale_committed_test_is_authored_again(tmp_path):
    bundles = _run_scenario(tmp_path, lambda bundle: "# hotdocs-criterion: sha256:0000")
    assert len(bundles) == 2