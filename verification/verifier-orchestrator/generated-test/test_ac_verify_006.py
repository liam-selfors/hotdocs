# hotdocs-criterion: sha256:d1cb11def2cf3524fcabe98d8074a35781ba2f2834003b59ab9d2ea18809ec33
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given comp-qux whose g(a, b) returns a < b\n"
    "When verify runs\n"
    "Then the cached test passes"
)


def build_bundle():
    return {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": "R-QUX-001 g(a, b) MUST return a < b.",
        "interface": "g(a, b) -> bool\nh(a, b) -> int",
        "glossary": "Glossary.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def bundle_header(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


TEST_BODY = (
    "import qux\n"
    "\n"
    "\n"
    "def test_g():\n"
    "    assert qux.g(1, 2) is True\n"
    "    assert qux.g(2, 1) is False\n"
)


def build_fixture(repo_root):
    bundle = build_bundle()

    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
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
        "Compares and divides.\n",
    )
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
        "Compares and divides two numbers.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - g(a, b) MUST return a < b, and h(a, b) MUST return a // b.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "g(a, b) -> bool\n"
        "h(a, b) -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT
        + "\n```\n",
    )

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def g(a, b):\n"
        "    return a < b\n"
        "\n"
        "\n"
        "def h(a, b):\n"
        "    return a // b\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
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

    cached = bundle_header(bundle) + "\n" + TEST_BODY
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached,
    )
    return cached


def make_test_author(log_path, content):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "test_ac_qux_001.py", "content": content},
        }

    return test_author


def test_ac_verify_006_mutation_score_below_threshold_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    cached = build_fixture(repo_root)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path, cached)
    )

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") == 0.5
    assert field(report, "mutation_threshold") == 0.8

    mutants = field(report, "mutation_mutants")
    killed = field(report, "mutation_killed")
    assert isinstance(mutants, int)
    assert isinstance(killed, int)
    assert mutants >= 2
    assert killed * 2 == mutants

    criteria = field(report, "criteria")
    entries = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(entries) == 1
    assert field(entries[0], "result") == "pass"

    assert field(report, "overall") == "fail"