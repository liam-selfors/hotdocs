# hotdocs-criterion: sha256:78b4fe8a3cc59ce89e71fa98717258e77c3cbd3cacdc31d543fea6fa89639c5f
import importlib.util
import sys
from pathlib import Path

import spec_completeness_assistant


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _linter_source(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('lint\\n')\n"
        "    return {\n"
        "        'findings': [],\n"
        "        'summary': {'hard_failures': 0, 'warnings': 0, 'skipped': 0},\n"
        "    }\n"
    )


def _impact_source(log_path, component_id, tag):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "COMPONENT_ID = " + repr(component_id) + "\n"
        "TAG = " + repr(tag) + "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('impact ' + TAG + '\\n')\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': COMPONENT_ID, 'reason': 'direct', 'via': None},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )


def _reviewer_source(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class _ReviewReport:\n"
        "    def __init__(self, targets):\n"
        "        self.targets = list(targets)\n"
        "        self.criteria_checked = []\n"
        "        self.findings = []\n"
        "        self.gaps = []\n"
        "        self.writable = {}\n"
        "        self.lint_findings = []\n"
        "        self.proposals = []\n"
        "        self.cached = []\n"
        "        self.degraded = True\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'targets': list(self.targets),\n"
        "            'criteria_checked': list(self.criteria_checked),\n"
        "            'findings': list(self.findings),\n"
        "            'gaps': list(self.gaps),\n"
        "            'writable': dict(self.writable),\n"
        "            'lint_findings': list(self.lint_findings),\n"
        "            'proposals': list(self.proposals),\n"
        "            'cached': list(self.cached),\n"
        "            'degraded': self.degraded,\n"
        "        }\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return self.to_dict()[key]\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('check ' + ','.join(targets) + '\\n')\n"
        "    return _ReviewReport(targets)\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('glossary_judge\\n')\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
    )


def _endpoint_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {\n"
        "        'text': None,\n"
        "        'model': model,\n"
        "        'backend': 'mock',\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "    }\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_tool_root(tmp_path, log_path):
    tool = tmp_path / "tool"
    gen = tool / "gen"
    own_src = Path(spec_completeness_assistant.__file__).resolve().read_bytes()
    copy_path = gen / "spec-completeness-assistant" / "spec_completeness_assistant.py"
    copy_path.parent.mkdir(parents=True, exist_ok=True)
    copy_path.write_bytes(own_src)
    _write(gen / "spec-linter" / "spec_linter.py", _linter_source(log_path))
    _write(
        gen / "impact-analyzer" / "impact_analyzer.py",
        _impact_source(log_path, "comp-tool", "tool"),
    )
    _write(gen / "spec-reviewer" / "spec_reviewer.py", _reviewer_source(log_path))
    _write(gen / "llm-endpoint" / "llm_endpoint.py", _endpoint_source(log_path))
    return copy_path


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line]


def test_dependencies_fall_back_to_tool_root(tmp_path):
    log_path = tmp_path / "calls.log"
    copy_path = _build_tool_root(tmp_path, log_path)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    assert not (repo_root / "gen").exists()

    copy = load_module(copy_path, "spec_completeness_assistant_ac011_copy_a")
    report = copy.assist(["R-FOO-001"], repo_root)

    assert list(field(report, "predicted_blast_radius")) == ["comp-tool"]
    lines = _log_lines(log_path)
    assert "impact tool" in lines
    assert "impact mine" not in lines
    assert not (repo_root / "gen").exists()


def test_repo_root_dependency_directory_takes_precedence(tmp_path):
    log_path = tmp_path / "calls.log"
    copy_path = _build_tool_root(tmp_path, log_path)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(
        repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        _impact_source(log_path, "comp-mine", "mine"),
    )

    copy = load_module(copy_path, "spec_completeness_assistant_ac011_copy_b")
    report = copy.assist(["R-FOO-001"], repo_root)

    assert list(field(report, "predicted_blast_radius")) == ["comp-mine"]
    lines = _log_lines(log_path)
    assert "impact mine" in lines
    assert "impact tool" not in lines