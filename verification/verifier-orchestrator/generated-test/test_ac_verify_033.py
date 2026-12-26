# hotdocs-criterion: sha256:e4d605829f52137d5ea4276017595efa1a6a874723b52cb7f2fff00c047383db
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = "Given a number\nWhen it is doubled\nThen the result is twice it"
REQUIREMENT_TEXT = "R-QUX-001 - double returns twice its argument."
INTERFACE_TEXT = "# Library\n\n```\ndouble(x)\n```"
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""


def bundle_hash():
    bundle = {
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    text = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def passing_test_source():
    return (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert 1 + 1 == 2\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "CRITERION_TEXT = " + repr(CRITERION_TEXT) + "\n"
        "REQUIREMENT_TEXT = " + repr(REQUIREMENT_TEXT) + "\n"
        "INTERFACE_TEXT = " + repr(INTERFACE_TEXT) + "\n"
        "GLOSSARY_TEXT = " + repr(GLOSSARY_TEXT) + "\n"
        "TESTING_TEXT = " + repr(TESTING_TEXT) + "\n"
        "COVERS = " + repr({"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': CRITERION_TEXT,\n"
        "        'requirement_text': REQUIREMENT_TEXT,\n"
        "        'interface': INTERFACE_TEXT,\n"
        "        'glossary': GLOSSARY_TEXT,\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': TESTING_TEXT,\n"
        "        'fixtures': {},\n"
        "    }\n"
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


def python_adapter_source(provision_result_expr):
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
        "def guidance(*args, **kwargs):\n"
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
        "    return " + provision_result_expr + "\n"
    )


def build_fixture(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Numbers can be doubled.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "realizes: [P-QUX]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Doubles numbers.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\ndouble(x)\n```\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - `double` MUST return twice its argument.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - `double(2)` MUST give a value of 4.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a number\n"
        "When it is doubled\n"
        "Then the result is twice it\n"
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
        "When double is invoked with [n]\n"
        "Then value equals 4\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "import types\n"
        "\n"
        "\n"
        "def double(x):\n"
        "    return types.SimpleNamespace(value=x * 2)\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        passing_test_source(),
    )
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]
    shutil.copytree(
        live / "pipeline" / "criterion-compiler",
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def make_test_author(log_path):
    content = passing_test_source()

    def author(bundle):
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

    return author


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failing_python_environment_fails_every_run_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(
            repr(
                {
                    "ok": False,
                    "reason": "python environment: broken",
                    "versions": {},
                    "lockfile_sha256": None,
                    "interpreter": None,
                }
            )
        ),
    )
    author_log = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(author_log)
    )

    criteria = criteria_by_id(report)
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        assert cid in criteria, cid
        c = criteria[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        assert field(field(c, "failure_detail"), "message") == "python environment: broken", (cid, c)


def test_wrapped_python_interpreter_runs_every_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    repo_root = repo_root.resolve()
    wrapper = repo_root / "wrapper.sh"
    wrapper_log = repo_root / "wrapper.log"
    wrapper.write_text(
        "#!/bin/sh\n"
        + "echo called >> " + str(wrapper_log) + "\n"
        + "exec " + str(Path(sys.executable).absolute()) + ' "$@"\n',
        encoding="utf-8",
    )
    os.chmod(wrapper, 0o755)
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(
            repr(
                {
                    "ok": True,
                    "reason": "",
                    "versions": {"python": "0.0"},
                    "lockfile_sha256": None,
                    "interpreter": str(wrapper),
                }
            )
        ),
    )
    author_log = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(author_log)
    )

    criteria = criteria_by_id(report)
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        assert cid in criteria, cid
        assert field(criteria[cid], "result") == "pass", (cid, criteria[cid])

    assert wrapper_log.is_file()
    lines = wrapper_log.read_text(encoding="utf-8").splitlines()
    assert sum(1 for line in lines if line == "called") >= 2, lines