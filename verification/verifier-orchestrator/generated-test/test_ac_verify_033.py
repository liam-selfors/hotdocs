# hotdocs-criterion: sha256:efa58d4ab20bb7139d5a2cae95c6fe4126fefe44c4bd592f4569d36818f96af1
import hashlib
import json
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_FIELDS = {
    "criterion_text": "Given a ready qux When the test runs Then it passes",
    "requirement_text": "R-QUX-001 qux works.",
    "interface": "bar_value(x)",
    "glossary": "Glossary text.",
    "testing": "",
}

COVERS = {"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}

PASSING_TEST_BODY = "def test_qux_ok():\n    assert 1 + 1 == 2\n"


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


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]


def assembler_source():
    return (
        "FIELDS = " + repr(BUNDLE_FIELDS) + "\n"
        "COVERS = " + repr(COVERS) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'dependency_interfaces': {},\n"
        "        'fixtures': {},\n"
        "    }\n"
        "    bundle.update(FIELDS)\n"
        "    return bundle\n"
    )


def probe_source():
    return (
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
        "    return ProbeReport()\n"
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


QUX_MODULE = (
    "class Box(dict):\n"
    "    def __getattr__(self, name):\n"
    "        try:\n"
    "            return self[name]\n"
    "        except KeyError:\n"
    "            raise AttributeError(name)\n"
    "\n"
    "\n"
    "def bar_value(x):\n"
    "    return Box(value=x)\n"
)


def build_fixture(repo_root, provision_result):
    repo_root.mkdir(parents=True, exist_ok=True)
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
        "Qux returns a box holding its value.\n",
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
        "Qux boxes values.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — Qux MUST work.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — `bar_value(x)` MUST return a box whose `value` is `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar_value(x)\n```\n\nReturns a box whose `value` is `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a ready qux\n"
        "When the test runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n\n"
        "Covers: R-QUX-002\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 5\n"
        "When bar_value is invoked with [n]\n"
        "Then value equals 5\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", QUX_MODULE)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(provision_result),
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n\n\n" + PASSING_TEST_BODY,
    )
    compiler_src = live_root() / "pipeline" / "criterion-compiler"
    shutil.copytree(
        compiler_src,
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def make_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "ignored.py", "content": PASSING_TEST_BODY},
        }

    return author


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failing_python_adapter_fails_both_criteria_as_environment(tmp_path):
    repo_root = tmp_path / "failing"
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
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_author(tmp_path / "author_failing.log")
    )
    crits = criteria_by_id(report)
    assert set(crits) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = crits[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        assert field(field(c, "failure_detail"), "message") == "python environment: broken", (cid, c)


def test_wrapped_python_adapter_runs_every_criterion_under_its_interpreter(tmp_path):
    repo_root = tmp_path / "wrapped"
    repo_root.mkdir(parents=True)
    wrapper = (repo_root / "wrapper.sh").resolve()
    log = (repo_root / "wrapper.log").resolve()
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
        + "echo called >> " + str(log) + "\n"
        + "exec " + sys.executable + ' "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_author(tmp_path / "author_wrapped.log")
    )
    crits = criteria_by_id(report)
    assert set(crits) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        assert field(crits[cid], "result") == "pass", (cid, crits[cid])
    assert log.is_file()
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(lines) >= 2, lines