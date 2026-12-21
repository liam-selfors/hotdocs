# hotdocs-criterion: sha256:3266b685b737f2d93a067c065a21d20ea821495a07babe410f8c5c1a82669792
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_FIELDS = {
    "criterion_text": "Given a qux fixture When bar runs Then it passes",
    "requirement_text": "R-QUX: bar MUST return its argument.",
    "interface": "# Library\n\nbar(x)",
    "glossary": "Glossary text.",
    "testing": "",
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE_FIELDS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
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
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-' + criterion_id.split('-')[-1],\n"
        "        'criterion_text': " + repr(BUNDLE_FIELDS["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_FIELDS["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_FIELDS["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_FIELDS["glossary"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(BUNDLE_FIELDS["testing"]) + ",\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def python_adapter_source(provision_result):
    return (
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
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def copy_compiler(repo_root):
    live = (Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler").resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def build_fixture(repo_root, provision_result):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x)\n```\n\n`bar` returns an object whose `value` is `x`.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — `bar` MUST return its argument.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — `bar(x).value` MUST equal `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux fixture\n"
        "When bar runs\n"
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
        "Given a n is 1\n"
        "When bar is invoked with [n]\n"
        "Then value equals 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "class Result:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "\n"
        "def bar(x):\n"
        "    return Result(x)\n",
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter_source(provision_result))

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert 1 + 1 == 2\n",
    )

    copy_compiler(repo_root)


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failing_python_adapter_fails_both_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(
        repo_root,
        {
            "ok": False,
            "reason": "python environment: broken",
            "versions": {},
            "lockfile_sha256": None,
            "interpreter": None,
        },
    )

    report = verifier_orchestrator.verify("comp-qux", repo_root)
    by_id = criteria_by_id(report)

    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = by_id[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        detail = field(c, "failure_detail")
        assert field(detail, "message") == "python environment: broken", (cid, c)


def test_wrapped_python_adapter_runs_under_wrapper(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    repo_root = repo_root.absolute()
    wrapper = repo_root / "wrapper.sh"
    log = repo_root / "wrapper.log"

    build_fixture(
        repo_root,
        {
            "ok": True,
            "reason": "",
            "versions": {"python": "0.0"},
            "lockfile_sha256": None,
            "interpreter": str(wrapper),
        },
    )
    wrapper.write_text(
        "#!/bin/sh\n"
        "echo called >> " + str(log) + "\n"
        "exec " + sys.executable + ' "$@"\n',
        encoding="utf-8",
    )
    os.chmod(wrapper, 0o755)

    report = verifier_orchestrator.verify("comp-qux", repo_root)
    by_id = criteria_by_id(report)

    assert field(by_id["AC-QUX-001"], "result") == "pass", by_id["AC-QUX-001"]
    assert field(by_id["AC-QUX-002"], "result") == "pass", by_id["AC-QUX-002"]

    assert log.is_file()
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(lines) >= 2, lines