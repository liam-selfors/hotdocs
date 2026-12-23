# hotdocs-criterion: sha256:5bec9b467ec149d2792d472f832b23cd81b0c155e6a0be62d8aa6e37eb9706df
import re

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "        self.tests_run = 1\n"
    "        self.tests_reached = 1\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings),\n"
    "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    with open(LOG_PATH, 'a') as fh:\n"
    "        fh.write('probe\\n')\n"
    "    return _Report()\n"
)

TEST_BODY = "def test_placeholder():\n    assert True\n"


def _plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n\n" + PROBE_SOURCE
    (probe_dir / "test_probe.py").write_text(source)


def _make_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + TEST_BODY
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def _bundle(component_id, criterion_id, covers, module_names):
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": "Given an input\nWhen it is processed\nThen a result is produced",
        "requirement_text": "The component MUST produce a result.",
        "interface": "process(value: str) -> str",
        "glossary": "",
        "dependency_interfaces": {},
        "module_names": module_names,
    }


def _run(tmp_path, monkeypatch, name, bundle):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_path = tmp_path / (name + "-probe.log")
    _plant_probe(repo_root, log_path)
    monkeypatch.chdir(repo_root)
    prompts = []
    result = test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root, llm_backend=_make_backend(prompts)
    )
    assert field(result, "model_call_error") is None
    assert prompts, "the mock model was never called"
    return prompts


def test_module_names_replace_derived_import(tmp_path, monkeypatch):
    bundle = _bundle(
        "capabilities/P-SLUGS",
        "AC-SLUGS-001",
        "R-SLUGS-001",
        ["slugify", "url_tools"],
    )
    prompts = _run(tmp_path, monkeypatch, "scenario_a", bundle)
    first = prompts[0]
    assert "import slugify" in first
    assert "import url_tools" in first
    for prompt in prompts:
        assert "import capabilities" not in prompt


def test_empty_module_names_uses_derived_name(tmp_path, monkeypatch):
    bundle = _bundle("comp-semver", "AC-SEMVER-001", "R-SEMVER-001", [])
    prompts = _run(tmp_path, monkeypatch, "scenario_b", bundle)
    assert "import semver" in prompts[0]