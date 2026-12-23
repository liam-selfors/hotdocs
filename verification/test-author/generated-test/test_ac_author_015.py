# hotdocs-criterion: sha256:1330832d0e88cd63f95ce3f0b9929854bbf1ef6c1e61544aefeaeb7d1253eaad
import re

import test_author


PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "        self.tests_run = 1\n"
    "        self.tests_reached = 1\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {\n"
    "            'ok': self.ok,\n"
    "            'findings': list(self.findings),\n"
    "            'tests_run': self.tests_run,\n"
    "            'tests_reached': self.tests_reached,\n"
    "        }\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

NONCE_RE = re.compile(r"-----BEGIN FILE ([0-9a-f]{32})-----")

TEST_BODY = "def test_something():\n    assert True\n"


def _plant_probe(repo_root):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    (probe_dir / "test_probe.py").write_text(PROBE_SOURCE, encoding="utf-8")


def _make_mock(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = NONCE_RE.findall(prompt)[-1]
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


def _bundle(**extra):
    bundle = {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 The widget maker MUST make widgets.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }
    bundle.update(extra)
    return bundle


def _run(tmp_path, monkeypatch, bundle):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    _plant_probe(repo_root)
    prompts = []
    test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=_make_mock(prompts)
    )
    assert prompts, "the mock model was never called"
    return prompts[0]


def test_lint_block_with_derived_module_name(tmp_path, monkeypatch):
    prompt = _run(tmp_path, monkeypatch, _bundle(dependency_interfaces={}))
    lines = prompt.splitlines()
    assert "    import widget_maker" in lines
    assert "    assert spec_linter.lint(None, repo_root).hard_failures == 0" in lines
    assert "@MODULE@" not in prompt


def test_lint_block_uses_first_module_name(tmp_path, monkeypatch):
    prompt = _run(
        tmp_path, monkeypatch, _bundle(module_names=["alpha_mod", "beta_mod"])
    )
    lines = prompt.splitlines()
    assert "    import alpha_mod" in lines
    assert "    import widget_maker" not in lines