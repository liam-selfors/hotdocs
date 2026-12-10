# hotdocs-criterion: sha256:3c6550f66ce5a1f9b1d0ce711fae29c2de95b912ae2a27f060d6f03cc3a5c46a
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
    "criterion_text": "Given qux When it runs Then it passes",
    "requirement_text": "R-QUX-001 text",
    "interface": "bar_value(x)",
    "glossary": "Glossary text.",
    "testing": "",
}

PASSING_TEST = (
    "def test_passes():\n"
    "    assert 1 + 1 == 2\n"
)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_for_bundle():
    canonical = json.dumps(
        {k: BUNDLE_TEXTS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def python_adapter_source(mode, repo_root):
    src = (
        "KIND = 'python'\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return {'names': []}\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def strength_sites(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "def apply_site(*args, **kwargs):\n"
        "    return None\n"
        "\n"
    )
    if mode == "failing":
        src += (
            "def provision(repo_root):\n"
            "    return {'ok': False, 'reason': 'python environment: broken', 'versions': {}, "
            "'lockfile_sha256': None, 'interpreter': None}\n"
        )
    else:
        wrapper = str((Path(repo_root) / "wrapper.sh").resolve())
        src += (
            "def provision(repo_root):\n"
            "    return {'ok': True, 'reason': '', 'versions': {'python': '0.0'}, "
            "'lockfile_sha256': None, 'interpreter': " + repr(wrapper) + "}\n"
        )
    return src


def build_fixture(repo_root, mode):
    repo_root = Path(repo_root)

    # Product capability the unsealed component realizes.
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux values can be read.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")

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
        "Returns a qux value.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar_value(x)\n"
        "```\n"
        "\n"
        "Returns an object whose `value` is `x`.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The qux suite MUST pass.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — `bar_value(x)` MUST return an object whose `value` is `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given qux\n"
        "When it runs\n"
        "Then it passes\n"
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
        "Given a n is 2\n"
        "When bar_value is invoked with {\"x\": n}\n"
        "Then value equals 2\n"
        "```\n",
    )

    # Code under test.
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "import types\n"
        "\n"
        "\n"
        "def bar_value(x):\n"
        "    return types.SimpleNamespace(value=x)\n",
    )

    # Spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "TEXTS = " + repr(BUNDLE_TEXTS) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': criterion_id.replace('AC-', 'R-', 1),\n"
        "        'criterion_text': TEXTS['criterion_text'],\n"
        "        'requirement_text': TEXTS['requirement_text'],\n"
        "        'interface': TEXTS['interface'],\n"
        "        'glossary': TEXTS['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': TEXTS['testing'],\n"
        "    }\n"
        "    return bundle\n",
    )

    # Test-probe stand-in: always ok.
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

    # Real criterion-compiler copied into repo_root.
    live = (Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler").resolve().parents[1]
    shutil.copytree(
        live / "pipeline" / "criterion-compiler",
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    # Cached passing generated test with a correct header.
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_for_bundle() + "\n" + PASSING_TEST,
    )

    # The python adapter: failing or wrapped.
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter_source(mode, repo_root))

    if mode == "wrapped":
        wrapper = repo_root / "wrapper.sh"
        log = (repo_root / "wrapper.log").resolve()
        wrapper.write_text(
            "#!/bin/sh\n"
            "echo called >> " + str(log) + "\n"
            "exec " + sys.executable + " \"$@\"\n",
            encoding="utf-8",
        )
        os.chmod(wrapper, 0o755)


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
            "file": {"path": "ignored.py", "content": PASSING_TEST},
        }

    return test_author


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failing_python_adapter_fails_both_criteria_with_environment_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "failing")

    report = verifier_orchestrator.verify(
        "comp-qux",
        repo_root,
        test_author=make_test_author(tmp_path / "author.log"),
    )

    by_id = criteria_by_id(report)
    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = by_id[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        detail = field(c, "failure_detail")
        assert field(detail, "message") == "python environment: broken", (cid, c)


def test_wrapped_python_adapter_runs_every_test_under_its_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "wrapped")

    report = verifier_orchestrator.verify(
        "comp-qux",
        repo_root,
        test_author=make_test_author(tmp_path / "author.log"),
    )

    by_id = criteria_by_id(report)
    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = by_id[cid]
        assert field(c, "result") == "pass", (cid, c)

    log = repo_root / "wrapper.log"
    assert log.is_file(), "wrapper.sh was never run"
    called = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(called) >= 2, called