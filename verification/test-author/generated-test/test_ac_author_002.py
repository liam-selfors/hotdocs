# hotdocs-criterion: sha256:5f5abde429f1213e63d008ed6c973eef7f2eeb68121b6effe35cc8cd576a5388
import json
import re
from pathlib import Path

import test_author


GEN_SENTINEL = "GEN_SOURCE_SENTINEL_7f3c91d2e8a4"
GEN_FUNC_SENTINEL = "hidden_impl_sentinel_b61e0c55"
GEN_README_SENTINEL = "GEN_README_SENTINEL_0d9a2fe713"

INTERFACE_TEXT = "# Library\n\n```\nmake_widget(name: str) -> dict\n```\n"

CRITERION_BUNDLE_KEYS = {
    "component_id",
    "criterion_id",
    "covers",
    "criterion_text",
    "requirement_text",
    "interface",
    "glossary",
    "dependency_interfaces",
    "module_names",
    "testing",
    "fixtures",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


def _plant_target_gen(repo_root):
    gen_dir = repo_root / "gen" / "widget-maker"
    gen_dir.mkdir(parents=True)
    source = (
        "# " + GEN_SENTINEL + "\n"
        "\n"
        "def " + GEN_FUNC_SENTINEL + "():\n"
        "    return " + repr(GEN_SENTINEL) + "\n"
        "\n"
        "\n"
        "def make_widget(name):\n"
        "    return {'name': name, 'tag': " + repr(GEN_SENTINEL) + "}\n"
    )
    (gen_dir / "widget_maker.py").write_text(source, encoding="utf-8")
    (gen_dir / "README.md").write_text(GEN_README_SENTINEL + "\n", encoding="utf-8")
    (gen_dir / ".provenance.json").write_text(
        json.dumps({"note": GEN_README_SENTINEL}), encoding="utf-8"
    )


def _plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True)
    source = (
        "import json\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _as_dict(b):\n"
        "    if isinstance(b, dict):\n"
        "        return dict(b)\n"
        "    try:\n"
        "        return {k: b[k] for k in b.keys()}\n"
        "    except Exception:\n"
        "        pass\n"
        "    return dict(vars(b))\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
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
        "def probe(test_source, criterion_bundle, module_name, *, timeout=60.0,\n"
        "          interpreter=None, assets=None, drivers=None):\n"
        "    record = {'bundle': _as_dict(criterion_bundle),\n"
        "              'bundle_repr': repr(criterion_bundle),\n"
        "              'test_source': test_source}\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(record, default=repr) + '\\n')\n"
        "    return ProbeReport()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def test_criterion_bundle_carries_no_gen_component_content(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    _plant_target_gen(repo_root)
    probe_log = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, probe_log)

    bundle = {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a name\nWhen make_widget is called\nThen it returns a widget",
        "requirement_text": "R-WIDGET-MAKER-001 make_widget MUST return a widget dict.",
        "interface": INTERFACE_TEXT,
        "glossary": "",
        "dependency_interfaces": {},
    }

    reply_file = (
        "import widget_maker\n"
        "\n"
        "\n"
        "def test_make_widget():\n"
        "    assert widget_maker.make_widget('a') is not None\n"
    )

    prompts = []

    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + reply_file
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    result = test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    assert field(result, "model_call_error") is None
    assert prompts, "the mock model was never called"

    # The prompt is built from the bundle: it carries the interface contract...
    for prompt in prompts:
        assert "make_widget(name: str) -> dict" in prompt
        # ...but nothing derived from the target's gen/<component>/ content.
        assert GEN_SENTINEL not in prompt
        assert GEN_FUNC_SENTINEL not in prompt
        assert GEN_README_SENTINEL not in prompt

    # The bundle handed on to test-probe, inspected directly.
    lines = [l for l in probe_log.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert lines, "the test-probe stand-in was never called"
    for line in lines:
        record = json.loads(line)
        seen = json.dumps(record["bundle"], default=repr) + record["bundle_repr"]
        assert GEN_SENTINEL not in seen
        assert GEN_FUNC_SENTINEL not in seen
        assert GEN_README_SENTINEL not in seen
        extra = set(record["bundle"].keys()) - CRITERION_BUNDLE_KEYS
        assert not extra, "bundle has fields beyond CriterionBundle's: " + repr(sorted(extra))
        assert record["bundle"].get("interface", "") == INTERFACE_TEXT

    # The written test is the model's reply only, with no gen/ source mixed in.
    file_info = field(result, "file")
    assert file_info is not None
    content = file_info["content"]
    assert body(content) == reply_file
    assert GEN_SENTINEL not in content
    written = (repo_root / file_info["path"]).read_text(encoding="utf-8")
    assert written == content