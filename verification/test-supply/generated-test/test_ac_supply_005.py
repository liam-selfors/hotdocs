# hotdocs-criterion: sha256:7b9f218469c77a889c6b94371b7bd733e692c0877f2c76ad15512c1179bbe379
import hashlib
import json
from pathlib import Path

import pytest

import test_supply


A = {"model": "m", "seed": 0, "prompt_version": "v1", "cache_hit": False}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def normalize_authoring(value):
    if value is None:
        return None
    return {k: field(value, k) for k in ("model", "seed", "prompt_version", "cache_hit")}


def write_assembler(repo_root, criterion_text):
    base = repo_root / "gen" / "spec-bundle-assembler"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "CRITERION_TEXT = " + repr(criterion_text) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        \"component_id\": component_id,\n"
        "        \"criterion_id\": criterion_id,\n"
        "        \"covers\": \"R-FOO-001\",\n"
        "        \"criterion_text\": CRITERION_TEXT,\n"
        "        \"requirement_text\": \"r\",\n"
        "        \"interface\": \"i\",\n"
        "        \"glossary\": \"g\",\n"
        "        \"dependency_interfaces\": {},\n"
        "        \"testing\": \"\",\n"
        "        \"fixtures\": {},\n"
        "    }\n"
    )
    (base / "spec_bundle_assembler.py").write_text(source, encoding="utf-8")


def write_probe(repo_root, ok):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "OK = " + repr(ok) + "\n"
        "LOG = " + repr(str(repo_root / "probe.log")) + "\n"
        "GATE_VERSION = \"test-probe@1.6.0\"\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self, ok, findings, tests_run, tests_reached):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "        self.tests_run = tests_run\n"
        "        self.tests_reached = tests_reached\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            \"ok\": self.ok,\n"
        "            \"findings\": [dict(f) for f in self.findings],\n"
        "            \"tests_run\": self.tests_run,\n"
        "            \"tests_reached\": self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps({\"module_name\": module_name, \"kwargs\": kwargs}, default=str) + \"\\n\")\n"
        "    if OK:\n"
        "        return ProbeReport(True, [], 1, 1)\n"
        "    return ProbeReport(False, [{\"kind\": \"test_bug\", \"severity\": \"error\", \"line\": 1,\n"
        "                                \"message\": \"test_x failed before reaching the code under test\"}], 1, 0)\n"
    )
    (base / "test_probe.py").write_text(source, encoding="utf-8")


def header_for(criterion_text):
    bundle = {
        "criterion_text": criterion_text,
        "requirement_text": "r",
        "interface": "i",
        "glossary": "g",
        "testing": "",
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write_committed(repo_root, criterion_text):
    target = repo_root / "verification" / "foo" / "generated-test"
    target.mkdir(parents=True, exist_ok=True)
    content = (
        header_for(criterion_text) + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo.thing() is not None\n"
    )
    (target / "test_ac_foo_001.py").write_text(content, encoding="utf-8")


def make_author(repo_root, model_call_error, file):
    log = repo_root / "author.log"

    def author(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": model_call_error,
            "file": file,
        }

    return author


AUTHORED_CONTENT = (
    "import foo\n"
    "\n"
    "\n"
    "def test_x():\n"
    "    assert foo.thing() is not None\n"
)


@pytest.mark.parametrize(
    "case, expected_authored, expected_authoring",
    [
        ("current_committed_passing", False, None),
        ("no_committed_no_author", False, None),
        ("auth_error_author", True, A),
        ("probe_always_fails", True, A),
    ],
)
def test_authored_and_test_authoring(tmp_path, case, expected_authored, expected_authoring):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_assembler(repo_root, "c")

    if case == "current_committed_passing":
        write_probe(repo_root, True)
        write_committed(repo_root, "c")
        author = make_author(repo_root, None, {"path": "x", "content": AUTHORED_CONTENT})
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)
    elif case == "no_committed_no_author":
        write_probe(repo_root, True)
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root)
    elif case == "auth_error_author":
        write_probe(repo_root, True)
        author = make_author(repo_root, {"category": "auth", "message": "bad key"}, None)
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)
    else:
        write_probe(repo_root, False)
        author = make_author(repo_root, None, {"path": "x", "content": AUTHORED_CONTENT})
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)

    assert field(result, "authored") is expected_authored
    assert normalize_authoring(field(result, "test_authoring")) == expected_authoring


def test_non_ascii_criterion_text_header_is_current(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_assembler(repo_root, "café")
    write_probe(repo_root, True)
    write_committed(repo_root, "café")
    author = make_author(repo_root, None, {"path": "x", "content": AUTHORED_CONTENT})

    result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)

    assert not (repo_root / "author.log").exists()
    assert field(result, "authored") is False