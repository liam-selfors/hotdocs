# hotdocs-criterion: sha256:56b6c98d0968d1a4c471efc3aeb41844898b0019e527df5d98c5a60ff481840e
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


HASH_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")

INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```"
GLOSSARY_TEXT = "# Glossary\n\n- **qux** - the fixture function."


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in HASH_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def criterion_text_for(cid, then_text):
    return (
        "# " + cid + "\n\n"
        "Covers: R-QUX-" + cid[-3:] + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given comp-qux whose qux() returns 4\n"
        "When qux is called\n"
        "Then " + then_text + "\n"
        "```\n"
    )


def requirement_text_for(rid):
    return "# " + rid + "\n\n**" + rid + "** - qux() MUST return 4.\n"


def bundle_for(cid, rid, then_text):
    return {
        "component_id": "comp-qux",
        "criterion_id": cid,
        "covers": rid,
        "criterion_text": criterion_text_for(cid, then_text).strip(),
        "requirement_text": requirement_text_for(rid).strip(),
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def test_body_plain():
    return (
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n"
    )


def test_body_where():
    return (
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_where():\n"
        "    print(\"WHERE-AM-I\")\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / \"specs\").is_dir(), \"WHERE-AM-I\"\n"
    )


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
        "---\n\n"
        "# Qux\n\n"
        "## Purpose\n\n"
        "Returns four.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n\n"
        "# Qux capability\n\n"
        "Users can get four.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(comp / "requirements" / "R-QUX-001.md", requirement_text_for("R-QUX-001"))
    write(comp / "requirements" / "R-QUX-002.md", requirement_text_for("R-QUX-002"))

    then1 = "qux.qux() == 4"
    then2 = "qux.qux() == 4 and specs/ is in the working directory"
    write(comp / "acceptance" / "AC-QUX-001.md", criterion_text_for("AC-QUX-001", then1))
    write(comp / "acceptance" / "AC-QUX-002.md", criterion_text_for("AC-QUX-002", then2))

    bundles = {
        "AC-QUX-001": bundle_for("AC-QUX-001", "R-QUX-001", then1),
        "AC-QUX-002": bundle_for("AC-QUX-002", "R-QUX-002", then2),
    }

    write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 2 * 2\n")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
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

    contents = {
        "AC-QUX-001": header_for(bundles["AC-QUX-001"]) + "\n" + test_body_plain(),
        "AC-QUX-002": header_for(bundles["AC-QUX-002"]) + "\n" + test_body_where(),
    }
    gt = repo_root / "verification" / "qux" / "generated-test"
    write(gt / "test_ac_qux_001.py", contents["AC-QUX-001"])
    write(gt / "test_ac_qux_002.py", contents["AC-QUX-002"])
    return contents


def make_test_author(log_path, contents):
    def test_author(bundle):
        cid = bundle["criterion_id"] if isinstance(bundle, dict) or hasattr(bundle, "__getitem__") else getattr(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_" + str(cid).lower().replace("-", "_") + ".py",
                "content": contents[cid],
            },
        }

    return test_author


def test_ac_verify_027_faulty_test_in_mutation_sandbox(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    contents = build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path, contents)
    )

    criteria = {c["id"]: c for c in field(report, "criteria")}
    assert set(criteria) == {"AC-QUX-001", "AC-QUX-002"}

    first = criteria["AC-QUX-001"]
    assert first["result"] == "pass", first

    second = criteria["AC-QUX-002"]
    assert second["result"] == "fail", second
    assert second["failure_origin"] == "test", second
    message = second["failure_detail"]["message"]
    assert message.startswith("test fails in the mutation sandbox: "), message
    assert "WHERE-AM-I" in message, message

    gt = repo_root / "verification" / "qux" / "generated-test"
    assert not (gt / "test_ac_qux_002.py").exists()
    assert (gt / "test_ac_qux_001.py").exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None