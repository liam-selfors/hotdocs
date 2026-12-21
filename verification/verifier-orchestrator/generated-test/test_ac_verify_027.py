# hotdocs-criterion: sha256:d606ee5b47ae8ffbf73686bd6f9743258d5b2898285dd283e13086dfcbdf4e2c
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


HASH_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")

INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```"
GLOSSARY_TEXT = "# Glossary"

CRITERIA = {
    "AC-QUX-001": {
        "covers": "R-QUX-001",
        "criterion_text": "Given comp-qux\nWhen qux is invoked\nThen it returns 4",
        "requirement_text": "**R-QUX-001** — qux() MUST return 4.",
    },
    "AC-QUX-002": {
        "covers": "R-QUX-002",
        "criterion_text": "Given comp-qux\nWhen qux is invoked\nThen it returns 4 and specs is a directory",
        "requirement_text": "**R-QUX-002** — qux() MUST return 4 where specs exists.",
    },
}

TEST_BODIES = {
    "AC-QUX-001": (
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n"
    ),
    "AC-QUX-002": (
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_with_specs():\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / \"specs\").is_dir()\n"
    ),
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_for(criterion_id):
    c = CRITERIA[criterion_id]
    return {
        "component_id": "comp-qux",
        "criterion_id": criterion_id,
        "covers": c["covers"],
        "criterion_text": c["criterion_text"],
        "requirement_text": c["requirement_text"],
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in HASH_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload).hexdigest()


def cached_content(criterion_id):
    return header_for(bundle_for(criterion_id)) + "\n" + TEST_BODIES[criterion_id]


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
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Users get four.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    for cid, c in CRITERIA.items():
        rid = c["covers"]
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n" + c["requirement_text"] + "\n",
        )
        write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n"
            "\n"
            "Covers: " + rid + "\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n" + c["criterion_text"] + "\n```\n",
        )

    # Code under test.
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def qux():\n"
        "    return 2 * 2\n",
    )

    # spec-bundle-assembler stand-in.
    bundles = {cid: bundle_for(cid) for cid in CRITERIA}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
    )

    # test-probe stand-in: every test is sound.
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

    # Fresh cached tests with correct headers.
    vdir = repo_root / "verification" / "qux" / "generated-test"
    for cid in CRITERIA:
        write(vdir / ("test_" + cid.lower().replace("-", "_") + ".py"), cached_content(cid))
    return vdir


def make_test_author(log_path):
    def test_author(bundle):
        cid = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_" + cid.lower().replace("-", "_") + ".py",
                "content": cached_content(cid),
            },
        }

    return test_author


def test_faulty_test_in_mutation_sandbox_fails_with_test_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    vdir = build_fixture(repo_root)
    second_file = vdir / "test_ac_qux_002.py"
    assert second_file.is_file()

    log_path = tmp_path / "author.log"
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    first = criteria["AC-QUX-001"]
    second = criteria["AC-QUX-002"]

    assert field(first, "result") == "pass"

    assert field(second, "result") == "fail"
    assert field(second, "failure_origin") == "test"
    detail = field(second, "failure_detail")
    assert field(detail, "message") == "test fails in the mutation sandbox"
    assert not second_file.exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None