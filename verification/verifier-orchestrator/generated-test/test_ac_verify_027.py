# hotdocs-criterion: sha256:53345f0f393c3b154a2fc6bdeca9590b0632b853b71f081ba8683ee4496d5795
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```\n"
GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture term.\n"
TESTING_TEXT = ""


def requirement_text_for(criterion_id):
    return "R-QUX requirement for " + criterion_id


def criterion_text_for(criterion_id):
    return "Given qux\nWhen it runs\nThen it returns 4 (" + criterion_id + ")"


def header_for(criterion_id):
    bundle = {
        "criterion_text": criterion_text_for(criterion_id),
        "requirement_text": requirement_text_for(criterion_id),
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = 'R-QUX-' + criterion_id.split('-')[-1]\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': " + repr("Given qux\nWhen it runs\nThen it returns 4 (") + " + criterion_id + ')',\n"
        "        'requirement_text': " + repr("R-QUX requirement for ") + " + criterion_id,\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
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
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    for n in ("001", "002"):
        write(
            comp / "requirements" / ("R-QUX-" + n + ".md"),
            "# R-QUX-" + n + "\n\n**R-QUX-" + n + "** - `qux()` MUST return 4.\n",
        )
        write(
            comp / "acceptance" / ("AC-QUX-" + n + ".md"),
            "# AC-QUX-" + n + "\n"
            "\n"
            "Covers: R-QUX-" + n + "\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n"
            "Given qux\n"
            "When qux() is called\n"
            "Then it returns 4\n"
            "```\n",
        )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)
    write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 2 * 2\n")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    tests_dir = repo_root / "verification" / "qux" / "generated-test"
    first = tests_dir / "test_ac_qux_001.py"
    second = tests_dir / "test_ac_qux_002.py"
    write(
        first,
        header_for("AC-QUX-001") + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        second,
        header_for("AC-QUX-002") + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_where_am_i():\n"
        "    print(" + repr("WHERE-AM-I") + ")\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n",
    )
    return first, second


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "fake", "message": "no model in this test"},
            "file": None,
        }

    return test_author


def test_test_failing_only_in_mutation_sandbox_is_faulty_and_discarded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    first, second = build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    c1 = criteria["AC-QUX-001"]
    c2 = criteria["AC-QUX-002"]

    assert field(c1, "result") == "pass", c1

    assert field(c2, "result") == "fail", c2
    assert field(c2, "failure_origin") == "test", c2
    detail = field(c2, "failure_detail")
    message = field(detail, "message")
    assert message.startswith("test fails in the mutation sandbox: "), message
    assert "WHERE-AM-I" in message, message

    assert not second.exists(), "the faulty test's committed file should be discarded"
    assert first.exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None