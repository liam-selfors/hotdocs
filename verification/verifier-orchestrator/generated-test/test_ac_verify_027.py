# hotdocs-criterion: sha256:5e50a3eb69aab1771d7bdbe9667e8981cc436df14b0721e33f9a615b07844665
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given comp-qux When qux runs Then it returns 4",
    "requirement_text": "R-QUX: qux() MUST return 4.",
    "interface": "qux() -> int",
    "glossary": "Glossary text.",
    "testing": "",
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns four.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux returns four.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a fixture.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nqux() -> int\n```\n",
    )
    for n in ("001", "002"):
        write(
            comp / "requirements" / ("R-QUX-" + n + ".md"),
            "# R-QUX-" + n + "\n\n**R-QUX-" + n + "** — qux() MUST return 4.\n",
        )
        write(
            comp / "acceptance" / ("AC-QUX-" + n + ".md"),
            "# AC-QUX-" + n + "\n"
            "\n"
            "Covers: R-QUX-" + n + "\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n"
            "Given comp-qux\n"
            "When qux is called\n"
            "Then it returns 4\n"
            "```\n",
        )

    write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 2 * 2\n")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "FIELDS = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    d = dict(FIELDS)\n"
        "    d['component_id'] = component_id\n"
        "    d['criterion_id'] = criterion_id\n"
        "    d['covers'] = 'R-QUX-' + criterion_id.rsplit('-', 1)[1]\n"
        "    d['dependency_interfaces'] = {}\n"
        "    d['fixtures'] = {}\n"
        "    return d\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    tests_dir = repo_root / "verification" / "qux" / "generated-test"
    first = tests_dir / "test_ac_qux_001.py"
    second = tests_dir / "test_ac_qux_002.py"
    write(
        first,
        header_line() + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        second,
        header_line() + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_from_repo_root():\n"
        "    print(" + repr("WHERE-AM-I") + ")\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n",
    )
    return first, second


def test_ac_verify_027_test_failing_only_in_mutation_sandbox_is_faulty(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    first, second = build_fixture(repo_root)

    author_log = tmp_path.resolve() / "author.log"

    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "unavailable", "message": "stand-in author"},
            "file": None,
        }

    report = verifier_orchestrator.verify("comp-qux", repo_root, None, test_author)

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    c1 = criteria["AC-QUX-001"]
    c2 = criteria["AC-QUX-002"]

    assert field(c1, "result") == "pass", c1

    assert field(c2, "result") == "fail", c2
    assert c2.get("failure_origin") == "test", c2
    detail = c2.get("failure_detail")
    assert detail is not None, c2
    message = field(detail, "message")
    assert message.startswith("test fails in the mutation sandbox: "), message
    assert "WHERE-AM-I" in message, message

    assert not second.exists(), "the faulty test's committed file should be discarded"

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None