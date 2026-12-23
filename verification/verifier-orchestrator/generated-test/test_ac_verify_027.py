# hotdocs-criterion: sha256:a36b376b1b8989fb8c1e15ccce0bedcf7de0f3c0f433b1056d080d47f846beef
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


HEADER_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in HEADER_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```\n"
GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture term.\n"


def criterion_text(cid, then_text):
    return (
        "# " + cid + "\n\n"
        "Covers: R-" + cid[3:] + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given comp-qux\n"
        "When qux is called\n"
        "Then " + then_text + "\n"
        "```\n"
    )


def requirement_text(rid):
    return "# " + rid + "\n\n**" + rid + "** - `qux()` MUST return 4.\n"


def build_bundles():
    bundles = {}
    specs = [
        ("AC-QUX-001", "R-QUX-001", "it returns 4"),
        ("AC-QUX-002", "R-QUX-002", "it returns 4 and specs is a directory"),
    ]
    for cid, rid, then_text in specs:
        bundles[cid] = {
            "component_id": "comp-qux",
            "criterion_id": cid,
            "covers": rid,
            "criterion_text": criterion_text(cid, then_text),
            "requirement_text": requirement_text(rid),
            "interface": INTERFACE_TEXT,
            "glossary": GLOSSARY_TEXT,
            "dependency_interfaces": {},
            "testing": "",
            "fixtures": {},
        }
    return bundles


def build_fixture(repo_root, log_path):
    bundles = build_bundles()

    # Product capability (for realizes on an unsealed component)
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n\n"
        "# Qux capability\n\nQux computes a number.\n",
    )

    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)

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
        "---\n\n"
        "# Qux\n\n## Purpose\n\nQux computes a number.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    for cid, bundle in bundles.items():
        rid = bundle["covers"]
        write(comp / "requirements" / (rid + ".md"), bundle["requirement_text"])
        write(comp / "acceptance" / (cid + ".md"), bundle["criterion_text"])

    # Code under test
    write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 2 * 2\n")

    # spec-bundle-assembler stand-in
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
    )

    # test-probe stand-in: always ok
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # Cached generated tests with correct headers
    gt = repo_root / "verification" / "qux" / "generated-test"
    first = gt / "test_ac_qux_001.py"
    second = gt / "test_ac_qux_002.py"
    write(
        first,
        header_for(bundles["AC-QUX-001"]) + "\n"
        "import qux\n"
        "\n\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        second,
        header_for(bundles["AC-QUX-002"]) + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n\n"
        "def test_qux_returns_four_with_specs():\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / \"specs\").is_dir()\n",
    )

    def test_author_stub(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stub",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": {"category": "stub", "message": "stub author not expected"},
            "file": None,
        }

    return first, second, test_author_stub


def test_ac_verify_027(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    first, second, test_author_stub = build_fixture(repo_root, log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author_stub)

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert "AC-QUX-001" in criteria
    assert "AC-QUX-002" in criteria

    c1 = criteria["AC-QUX-001"]
    assert field(c1, "result") == "pass", c1

    c2 = criteria["AC-QUX-002"]
    assert field(c2, "result") == "fail", c2
    assert field(c2, "failure_origin") == "test", c2
    assert field(field(c2, "failure_detail"), "message") == "test fails in the mutation sandbox", c2

    assert not second.exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None