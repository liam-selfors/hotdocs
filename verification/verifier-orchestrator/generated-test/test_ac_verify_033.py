# hotdocs-criterion: sha256:c44d094a907d670a71b309484cc2e9822c340698625a772ded5c28123d675f35
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXTS = {
    "criterion_text": "Given a value\nWhen it is checked\nThen it holds",
    "requirement_text": "R-QUX-001 - qux MUST hold.",
    "interface": "# Library\n\nbar(x)",
    "glossary": "Glossary text.",
    "testing": "",
}

PASSING_TEST_BODY = (
    "def test_holds():\n"
    "    assert 1 + 1 == 2\n"
)


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXTS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(repo_root, python_mode):
    repo_root = Path(repo_root)

    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux does things.\n",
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
        "Qux computes a value.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar(x)\n"
        "```\n"
        "\n"
        "`bar` returns an object whose `value` is `x` plus one.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - qux MUST hold.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - `bar(x)` MUST return an object whose `value` is `x` plus one.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value\n"
        "When it is checked\n"
        "Then it holds\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 5\n"
        "When bar is invoked with [n]\n"
        "Then value equals 6\n"
        "```\n",
    )

    # Code under test.
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "class Out:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "\n"
        "def bar(x):\n"
        "    return Out(x + 1)\n",
    )

    # Cached passing generated test with a correct header.
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + PASSING_TEST_BODY,
    )

    # spec-bundle-assembler stand-in with known texts.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE_TEXTS = " + repr(BUNDLE_TEXTS) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-' + criterion_id.rsplit('-', 1)[-1],\n"
        "        'dependency_interfaces': {},\n"
        "        'fixtures': {},\n"
        "    }\n"
        "    bundle.update(BUNDLE_TEXTS)\n"
        "    return bundle\n",
    )

    # test-probe stand-in: every test is sound.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )

    # The real criterion-compiler, copied into repo_root.
    src_compiler = live_root() / "pipeline" / "criterion-compiler"
    dst_compiler = repo_root / "pipeline" / "criterion-compiler"
    dst_compiler.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_compiler, dst_compiler, ignore=shutil.ignore_patterns("__pycache__"))

    # Fake python adapter.
    common = (
        "KIND = 'python'\n"
        "\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def strength_sites(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(*args, **kwargs):\n"
        "    return None\n"
        "\n"
        "\n"
    )
    if python_mode == "failing":
        provision = (
            "def provision(repo_root):\n"
            "    return {'ok': False, 'reason': 'python environment: broken', 'versions': {},"
            " 'lockfile_sha256': None, 'interpreter': None}\n"
        )
    else:
        wrapper = (repo_root / "wrapper.sh").resolve()
        log = (repo_root / "wrapper.log").resolve()
        wrapper.write_text(
            "#!/bin/sh\n"
            + "echo called >> " + str(log) + "\n"
            + "exec " + sys.executable + ' "$@"\n',
            encoding="utf-8",
        )
        os.chmod(wrapper, 0o755)
        provision = (
            "def provision(repo_root):\n"
            "    return {'ok': True, 'reason': '', 'versions': {'python': '0.0'},"
            " 'lockfile_sha256': None, 'interpreter': " + repr(str(wrapper)) + "}\n"
        )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", common + provision)


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "ignored.py", "content": PASSING_TEST_BODY},
        }

    return test_author


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def run_verify(repo_root):
    author_log = Path(repo_root) / "author.log"
    return verifier_orchestrator.verify(
        "comp-qux", Path(repo_root), judge=None, test_author=make_test_author(author_log)
    )


def test_failing_python_adapter_fails_both_criteria_as_environment(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    build_fixture(repo_root, "failing")

    report = run_verify(repo_root)
    by_id = criteria_by_id(report)

    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}, by_id
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = by_id[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        detail = field(c, "failure_detail")
        assert field(detail, "message") == "python environment: broken", (cid, c)


def test_wrapped_python_adapter_runs_both_criteria_under_its_interpreter(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    build_fixture(repo_root, "wrapped")

    report = run_verify(repo_root)
    by_id = criteria_by_id(report)

    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}, by_id
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = by_id[cid]
        assert field(c, "result") == "pass", (cid, c)

    log = repo_root / "wrapper.log"
    assert log.is_file(), "wrapper.log was never written"
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(lines) >= 2, lines