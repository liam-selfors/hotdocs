"""component-gate-runner: run one component through its gates (`hotdocs generate`)."""
from __future__ import annotations

import dataclasses
import enum
import importlib.util
import itertools
import json
import math
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path, PurePath

_LOAD_COUNTER = itertools.count()

_REVERIFY_ONLY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "tests differ",
    "records differ",
)
_REVERIFY_REASONS = _REVERIFY_ONLY_REASONS + ("spec_bundle_hash differs",)
_PREDATES = "the record predates indirect dependency hashes"


# ---------------------------------------------------------------------------
# helpers


def _get(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def to_json(value):
    """Convert a value to plain JSON values (specs/architecture/json-values.md)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {(k if isinstance(k, str) else str(k)): to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(v) for v in value]
        return sorted(items, key=lambda i: json.dumps(i, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return to_json(value.value)
    if callable(getattr(value, "to_dict", None)):
        return to_json(value.to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "__dict__"):
        return {
            k: to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load(slug, repo_root):
    module = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.exists():
        base = _tool_root() / "gen" / slug
    name = f"_component_gate_runner_{module}_{next(_LOAD_COUNTER)}"
    spec = importlib.util.spec_from_file_location(name, base / f"{module}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _frontmatter(path):
    import yaml

    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), len(lines))
    data = yaml.safe_load("\n".join(lines[1:end]))
    return data if isinstance(data, dict) else {}


def _is_generated_test(path):
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return any(line.strip() == "Kind: generated-test" for line in text.splitlines())


def _test_name(criterion_id):
    return f"test_{criterion_id.lower().replace('-', '_')}.py"


def _first_line(path):
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]


def _failing(report):
    return [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]


def _env_only(fails):
    return bool(fails) and all(_get(c, "failure_origin") == "environment" for c in fails)


def _env_message(fails):
    msg = _get(_get(fails[0], "failure_detail"), "message")
    return "unknown" if msg is None else msg


def _passes(report, license_scan):
    return _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True


def _block_reason(attempts, report):
    outcome = _get(attempts[-1], "outcome") if attempts else None
    if outcome == "verification_failed":
        fails = _failing(report)
        if fails and all(_get(c, "failure_origin") == "test" for c in fails):
            return "test_authoring_failed"
        return "verification_failed"
    return {"generation_failed": "model_call_error", "surface_failed": "surface_check_failed"}.get(
        outcome, outcome
    )


def _depends_on(root, slug):
    fm = _frontmatter(root / "specs" / "components" / slug / "component.md")
    return list(fm.get("depends_on") or [])


def _cause(root, slug, k_ind, m_ind):
    """R-GATE-019's <dep> and <cause> (R-TRACK-022)."""
    if m_ind is None:
        return None, _PREDATES

    def differs(s):
        return s in k_ind and m_ind.get(s) != k_ind[s]

    seen = {slug}

    def walk(cur, path):
        for dep_id in _depends_on(root, cur):
            s = dep_id[len("comp-"):] if dep_id.startswith("comp-") else dep_id
            if s in seen:
                continue
            seen.add(s)
            if differs(s):
                return s, path
            found = walk(s, path + [s])
            if found:
                return found
        return None

    found = walk(slug, [])
    if found:
        dep, path = found
        return dep, f"{dep}, reached through {', '.join(path)}, changed its code since the record"
    dep = sorted(s for s in set(k_ind) | set(m_ind) if k_ind.get(s) != m_ind.get(s))[0]
    return dep, f"{dep}, no longer reached, changed its code since the record"


class _Snapshot:
    """R-GATE-013: keep the last verified gen/<slug>/ and verification/<slug>/."""

    def __init__(self, root, slug, component_id):
        self.root = root
        self.component_id = component_id
        self.dirs = (("gen", root / "gen" / slug), ("verification", root / "verification" / slug))
        self.tmp = None

    def take(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name, d in self.dirs:
            if d.exists():
                shutil.copytree(d, self.tmp / name, symlinks=True)

    def fail_and_restore(self):
        failed = self.root / ".hotdocs" / "failed" / self.component_id
        shutil.rmtree(failed, ignore_errors=True)
        failed.mkdir(parents=True)
        for name, d in self.dirs:
            if d.exists():
                shutil.copytree(d, failed / name, symlinks=True)
        for name, d in self.dirs:
            if d.exists():
                shutil.rmtree(d)
            if (self.tmp / name).exists():
                shutil.copytree(self.tmp / name, d, symlinks=True)

    def cleanup(self):
        if self.tmp is not None:
            shutil.rmtree(self.tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# the run


class _Run:
    def __init__(self, component_id, repo_root, model, seed, llm_backend, retry_feedback,
                 max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps, reverify_only):
        self.cid = component_id
        self.rr = repo_root
        self.root = Path(repo_root)
        self.slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
        self.model = model
        self.seed = seed
        self.llm_backend = llm_backend
        self.retry_feedback = retry_feedback
        self.max_attempts = max_attempts
        self.mode = mode
        self.allow_unisolated_exec = allow_unisolated_exec
        self.reauthor = reauthor
        self.allow_gaps = allow_gaps
        self.reverify_only = reverify_only
        self.mods = {}
        self.removed = []
        self.notes = []
        self.key = None
        self.tests_dir = self.root / "verification" / self.slug / "generated-test"
        self.snap = _Snapshot(self.root, self.slug, component_id)

    def dep(self, slug):
        if slug not in self.mods:
            self.mods[slug] = _load(slug, self.rr)
        return self.mods[slug]

    def result(self, **kw):
        r = {
            "component_id": self.cid,
            "provenance_hit": False,
            "reverified": False,
            "blocked": False,
            "block_reason": None,
            "model_call_error": None,
            "surface_report": None,
            "verification": None,
            "attempts": [],
            "contradictions": [],
            "license_scan": None,
            "secret_scan": None,
            "removed_tests": list(self.removed),
            "miss_reason": None,
            "notes": [],
        }
        r.update(kw)
        return r

    def run(self):
        pc = self.dep("provenance-checker")
        sealed_key = pc.current_sealed_key(self.cid, self.rr)
        if sealed_key is not None:
            return self.sealed(pc, sealed_key)
        try:
            result = self.nonsealed(pc)
            if result["blocked"]:
                self.snap.fail_and_restore()
            return result
        finally:
            self.snap.cleanup()

    # -- sealed ------------------------------------------------------------

    def sealed(self, pc, sealed_key):
        if self.reverify_only:
            sc = pc.check_sealed_provenance(self.cid, self.rr)
            if _get(sc, "hit"):
                return self.result(
                    provenance_hit=True,
                    verification=_get(sc, "verification_report"),
                    license_scan=_get(sc, "license_scan"),
                    secret_scan=_get(sc, "secret_scan"),
                )
        rep, lic, sec = self.reverify()
        inputs = {
            "component_id": self.cid,
            "owners": _get(sealed_key, "owners"),
            "source_path": _get(sealed_key, "source_path"),
            "source_hash": _get(sealed_key, "source_hash"),
            "verifier_version": _get(sealed_key, "verifier_version"),
            "verification_report": rep,
        }
        self.dep("provenance-writer").write_sealed_provenance(self.cid, inputs, self.rr)
        blocked = _get(rep, "overall") == "fail"
        return self.result(
            blocked=blocked,
            block_reason="verification_failed" if blocked else None,
            verification=rep,
            license_scan=lic,
            secret_scan=sec,
        )

    # -- non-sealed --------------------------------------------------------

    def remove_unasked(self):
        acceptance = self.root / "specs" / "components" / self.slug / "acceptance"
        keep = {_test_name(p.stem) for p in acceptance.glob("*.md") if _is_generated_test(p)}
        removed = []
        for p in sorted(self.tests_dir.glob("test_*.py")):
            if p.name not in keep and p.is_file():
                p.unlink()
                removed.append(f"verification/{self.slug}/generated-test/{p.name}")
        return removed

    def remove_changed(self, code_changes):
        prefix = f"verification/{self.slug}/generated-test/"
        removed = []
        for p in code_changes:
            path = self.root / p
            if str(p).startswith(prefix) and path.exists():
                path.unlink()
                removed.append(str(p))
        return removed

    def nonsealed(self, pc):
        key = pc.current_provenance_key(self.cid, self.rr)
        self.key = key
        check = pc.check_provenance(
            self.cid,
            _get(key, "spec_bundle_hash"),
            _get(key, "gate_versions"),
            self.rr,
            _get(key, "spec_bundle_parts"),
        )
        if self.reverify_only:
            self.snap.take()
        removed = self.remove_unasked()
        short = (
            bool(_get(check, "hit"))
            and _get(_get(check, "verification_report"), "overall") == "pass"
            and _get(_get(check, "license_scan"), "blocked") is not True
        )
        reason = _get(check, "reason")
        code_changes = _get(check, "code_changes") or []
        self.notes = list(_get(check, "notes") or [])
        if not short:
            removed += self.remove_changed(code_changes)
        self.removed = sorted(removed)
        if not self.reverify_only:
            self.snap.take()

        if short and not self.reauthor:
            return self.hit_path(check)
        if short:
            reason = "environment differs"

        for criterion_id in self.reauthor or []:
            path = self.tests_dir / _test_name(criterion_id)
            if path.exists():
                path.unlink()

        try:
            contradictions = self.dep("spec-reviewer").open_contradictions(self.cid, self.rr)
        except Exception:
            contradictions = []
        if contradictions and not self.allow_gaps:
            return self.result(
                blocked=True,
                block_reason="spec_contradiction",
                contradictions=contradictions,
                miss_reason=reason,
                notes=self.notes,
            )

        gen_changed = any(str(p).startswith(f"gen/{self.slug}/") for p in code_changes)
        allowed = _REVERIFY_ONLY_REASONS if self.reverify_only else _REVERIFY_REASONS
        if reason in allowed and not gen_changed:
            rep, lic, sec = self.reverify()
            if _passes(rep, lic):
                self.write_from_manifest(self.read_manifest(), rep, lic, sec)
                return self.result(
                    reverified=True,
                    verification=rep,
                    license_scan=lic,
                    secret_scan=sec,
                    contradictions=contradictions,
                    miss_reason=reason,
                    notes=self.notes,
                )
            if self.reverify_only:
                return self.result(
                    blocked=True,
                    block_reason="reverify_failed",
                    verification=rep,
                    license_scan=lic,
                    secret_scan=sec,
                    contradictions=contradictions,
                    miss_reason=reason,
                    notes=self.notes,
                )
        elif self.reverify_only:
            return self.result(
                blocked=True,
                block_reason="reverify_refused",
                contradictions=contradictions,
                miss_reason=reason,
                notes=self.notes,
            )
        return self.generate(reason, self.notes, contradictions)

    def read_manifest(self):
        path = self.root / "gen" / self.slug / ".provenance.json"
        if not path.is_file():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def hit_path(self, check):
        key = self.key
        manifest = self.read_manifest()
        m_test = manifest.get("testing_hash")
        testing_md = self.root / "specs" / "components" / self.slug / "testing.md"
        testing_applies = (isinstance(m_test, str) and m_test != _get(key, "testing_hash")) or (
            m_test is None and testing_md.exists()
        )
        m_ind = manifest.get("indirect_code")
        k_ind = dict(_get(key, "indirect_code") or {})
        ind_differs = k_ind != (m_ind or {})

        if testing_applies:
            headers = self.dep("spec-bundle-assembler").criterion_headers(self.cid, self.rr)
            stale = sorted(
                i for i, header in headers.items()
                if _first_line(self.tests_dir / _test_name(i)) != header
            )
            if stale:
                return self.stale_path(stale, manifest)
        if ind_differs:
            return self.indirect_path(manifest, m_ind, k_ind)
        if testing_applies:
            self.refresh(manifest)
            return self.result(
                reverified=True,
                verification=manifest.get("verification_report"),
                license_scan=manifest.get("license_scan"),
                secret_scan=manifest.get("secret_scan"),
                miss_reason="testing hash differs",
            )
        return self.result(
            provenance_hit=True,
            verification=_get(check, "verification_report"),
            license_scan=_get(check, "license_scan"),
            secret_scan=_get(check, "secret_scan"),
        )

    def stale_path(self, stale, manifest):
        ids = ", ".join(stale)
        reason = f"tests stale: {ids}"
        if self.reverify_only:
            return self.result(blocked=True, block_reason="reverify_refused", miss_reason=reason)
        print(
            f"{self.cid}: tests stale ({ids}): testing.md or a file on its Uses: line changed "
            f"since the record; authoring them again",
            file=sys.stderr,
        )
        rep, lic, sec = self.reverify()
        if _passes(rep, lic):
            self.write_from_manifest(manifest, rep, lic, sec)
            return self.result(
                reverified=True,
                verification=rep,
                license_scan=lic,
                secret_scan=sec,
                miss_reason=reason,
            )
        fails = _failing(rep)
        if _env_only(fails):
            return self.result(
                blocked=True,
                block_reason="environment_failed",
                verification=rep,
                license_scan=lic,
                secret_scan=sec,
                miss_reason=f"{reason}: tests fail in this environment ({_env_message(fails)})",
            )
        failed_ids = [_get(c, "id") for c in fails]
        fresh = sorted(i for i in failed_ids if i in stale)
        others = sorted(i for i in failed_ids if i not in stale)
        line = f"{self.cid}: freshly authored tests fail against the committed code: {', '.join(fresh)}"
        if others:
            line += f"; committed tests failing too: {', '.join(others)}"
        line += "; regenerating"
        print(line, file=sys.stderr)
        return self.generate(reason, self.notes + [line], [])

    def indirect_path(self, manifest, m_ind, k_ind):
        dep, cause = _cause(self.root, self.slug, k_ind, m_ind)
        print(f"{self.cid}: {cause}; running its committed tests", file=sys.stderr)
        rep = self.dep("verifier-orchestrator").verify(self.cid, self.rr, mutate=False)
        if _get(rep, "overall") == "pass":
            self.refresh(manifest)
            return self.result(
                reverified=True,
                verification=manifest.get("verification_report"),
                license_scan=manifest.get("license_scan"),
                secret_scan=manifest.get("secret_scan"),
                miss_reason="indirect dependency code differs",
            )
        fails = _failing(rep)
        if _env_only(fails):
            return self.result(
                blocked=True,
                block_reason="environment_failed",
                verification=rep,
                miss_reason=(
                    "indirect dependency code differs: tests fail in this environment "
                    f"({_env_message(fails)})"
                ),
            )
        what = f"{len(fails)} tests fail" if fails else "interface drift found"
        if self.reverify_only:
            return self.result(
                blocked=True,
                block_reason="reverify_refused",
                miss_reason=f"indirect dependency code differs: {what}",
            )
        line = f"{self.cid}: {what} after {_PREDATES if dep is None else dep} changed; regenerating"
        print(line, file=sys.stderr)
        return self.generate("indirect dependency code differs", self.notes + [line], [])

    def reverify(self):
        test_author, judge = self.dep("generation-loop").make_closures(
            self.model, self.seed, self.rr, self.llm_backend
        )
        rep = self.dep("verifier-orchestrator").verify(
            self.cid, self.rr, judge=judge, test_author=test_author
        )
        lic = self.dep("license-scanner").scan(self.cid, self.rr)
        sec = self.dep("secret-scanner").scan(self.rr)
        return rep, lic, sec

    def inputs(self, generation_result, report, lic, sec, attempts, history):
        key = self.key
        return {
            "component_id": self.cid,
            "generation_result": generation_result,
            "verification_report": report,
            "license_scan_result": lic,
            "secret_scan_result": sec,
            "provenance_hit": False,
            "attempts": attempts,
            "attempt_history": history,
            "gate_versions": _get(key, "gate_versions"),
            "spec_bundle_parts": _get(key, "spec_bundle_parts"),
            "indirect_code": _get(key, "indirect_code"),
            "testing_hash": _get(key, "testing_hash"),
        }

    def write_from_manifest(self, manifest, report, lic, sec):
        generation_result = {
            "files": {},
            "spec_bundle_hash": _get(self.key, "spec_bundle_hash"),
            "model": manifest.get("model_pin"),
            "prompt_version": manifest.get("prompt_version"),
            "retry_feedback": manifest.get("retry_feedback"),
        }
        for k, v in (manifest.get("generation") or {}).items():
            if k != "generator_version":
                generation_result[k] = v
        inputs = self.inputs(
            generation_result, report, lic, sec,
            manifest.get("attempts"), manifest.get("attempt_history"),
        )
        self.dep("provenance-writer").write_provenance(self.cid, inputs, self.rr)

    def refresh(self, manifest):
        self.write_from_manifest(
            manifest,
            manifest.get("verification_report"),
            manifest.get("license_scan"),
            manifest.get("secret_scan"),
        )

    def generate(self, miss_reason, notes, contradictions):
        bundle = self.dep("spec-bundle-assembler").assemble(self.cid, repo_root=self.rr, mode="cold")
        spec_bundle_hash = _get(self.key, "spec_bundle_hash")

        def on_attempt(attempt, generation_result, verification_report):
            try:
                self.dep("provenance-tracker").write_attempt_record(
                    self.cid, generation_result, verification_report, spec_bundle_hash, self.rr
                )
            except Exception:
                pass

        loop = self.dep("generation-loop").run_attempts(
            self.cid, bundle, self.rr, self.model,
            mode=self.mode,
            max_attempts=self.max_attempts,
            retry_feedback=self.retry_feedback,
            seed=self.seed,
            llm_backend=self.llm_backend,
            allow_unisolated_exec=self.allow_unisolated_exec,
            on_attempt=on_attempt,
        )
        attempts = _get(loop, "attempts")
        if attempts is None:
            attempts = []
        gr = _get(loop, "generation_result")
        vr = _get(loop, "verification_report")
        sr = _get(loop, "surface_report")
        lic = self.dep("license-scanner").scan(self.cid, self.rr)
        sec = self.dep("secret-scanner").scan(self.rr)
        if _get(gr, "files") and vr is not None:
            self.dep("provenance-writer").write_provenance(
                self.cid, self.inputs(gr, vr, lic, sec, len(attempts), attempts), self.rr
            )
        blocked = not _get(loop, "passed")
        block_reason = _block_reason(attempts, vr) if blocked else None
        return self.result(
            blocked=blocked,
            block_reason=block_reason,
            model_call_error=_get(gr, "model_call_error") if block_reason == "model_call_error" else None,
            surface_report=sr,
            verification=vr,
            attempts=attempts,
            contradictions=contradictions,
            license_scan=lic,
            secret_scan=sec,
            miss_reason=miss_reason,
            notes=notes,
        )


def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None, retry_feedback=None, *,
    max_attempts=3, mode="single", allow_unisolated_exec=False,
    reauthor=None, allow_gaps=False, reverify_only=False,
):
    """Run one component through its gates, giving a ComponentPipelineResult dict."""
    return _Run(
        component_id, repo_root, model, seed, llm_backend, retry_feedback,
        max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps, reverify_only,
    ).run()


# ---------------------------------------------------------------------------
# CLI

_USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--allow-gaps] [--repo-root=<dir>] "
    "[--format=json|text] | hotdocs generate --reverify-only (<component-id>... | --all-stale) "
    "--model=<model-id> [--seed=<n>] [--reauthor=<AC-id>,...] [--allow-gaps] "
    "[--repo-root=<dir>] [--format=json|text]"
)

_VALUE_FLAGS = (
    "--model", "--seed", "--retry-feedback", "--reauthor", "--max-attempts",
    "--mode", "--repo-root", "--format",
)
_BOOL_FLAGS = ("--allow-unisolated-exec", "--allow-gaps", "--reverify-only", "--all-stale")
_GENERATION_FLAGS = ("--retry-feedback", "--max-attempts", "--mode", "--allow-unisolated-exec")


class _Usage(Exception):
    pass


def _all_components(root):
    ids = []
    for path in (root / "specs" / "components").glob("*/component.md"):
        cid = _frontmatter(path).get("id")
        if isinstance(cid, str):
            ids.append(cid)
    return sorted(ids)


def _parse(argv):
    if not argv or argv[0] != "generate":
        raise _Usage("the first word must be generate")
    values, bools, positionals = {}, set(), []
    i = 1
    while i < len(argv):
        tok = argv[i]
        name, eq, val = tok.partition("=")
        if name in _VALUE_FLAGS:
            if not eq:
                if i + 1 >= len(argv):
                    raise _Usage(f"{name} needs a value")
                i += 1
                val = argv[i]
            values[name] = val
        elif tok in _BOOL_FLAGS:
            bools.add(tok)
        elif tok.startswith("-"):
            raise _Usage(f"unknown argument {tok}")
        else:
            positionals.append(tok)
        i += 1

    reverify = "--reverify-only" in bools
    all_stale = "--all-stale" in bools
    if not reverify:
        if all_stale:
            raise _Usage("--all-stale needs --reverify-only")
        if len(positionals) > 1:
            raise _Usage("only one <component-id> is allowed without --reverify-only")
    else:
        if all_stale and positionals:
            raise _Usage("--reverify-only takes <component-id>s or --all-stale, not both")
        for flag in _GENERATION_FLAGS:
            if flag in values or flag in bools:
                raise _Usage(f"{flag} does not apply with --reverify-only")
    if not positionals and not all_stale:
        raise _Usage("missing <component-id>")
    if "--model" not in values:
        raise _Usage("missing --model")
    seed = values.get("--seed", "0")
    if not re.fullmatch(r"-?[0-9]+", seed):
        raise _Usage(f"--seed must be an integer, not {seed}")
    max_flag = values.get("--max-attempts")
    if max_flag is not None and (not re.fullmatch(r"[0-9]+", max_flag) or int(max_flag) < 1):
        raise _Usage(f"--max-attempts must be an integer of at least 1, not {max_flag}")
    mode_flag = values.get("--mode")
    if mode_flag is not None and mode_flag not in ("single", "agentic"):
        raise _Usage(f"--mode must be single or agentic, not {mode_flag}")
    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _Usage(f"--format must be json or text, not {fmt}")
    repo_root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()

    for cid in positionals:
        slug = cid[len("comp-"):]
        if not (cid.startswith("comp-") and (repo_root / "specs" / "components" / slug / "component.md").is_file()):
            raise _Usage(f"unknown component {cid}")
    components = _all_components(repo_root) if all_stale else positionals

    import tomllib

    cfg_path = repo_root / "hotdocs.toml"
    table = {}
    if cfg_path.is_file():
        with open(cfg_path, "rb") as fh:
            table = tomllib.load(fh).get("generate", {})
    if "max_attempts" in table:
        v = table["max_attempts"]
        if type(v) is not int or v < 1:
            raise _Usage(f"{cfg_path}: [generate] max_attempts must be an integer of at least 1")
    if "mode" in table and table["mode"] not in ("single", "agentic"):
        raise _Usage(f"{cfg_path}: [generate] mode must be single or agentic")
    max_attempts = int(max_flag) if max_flag is not None else table.get("max_attempts", 3)
    mode = mode_flag if mode_flag is not None else table.get("mode", "single")

    reauthor = None
    if "--reauthor" in values:
        reauthor = values["--reauthor"].split(",")
        if "" in reauthor:
            raise _Usage("--reauthor needs criterion ids")
        for cid in components:
            slug = cid[len("comp-"):]
            comp_dir = repo_root / "specs" / "components" / slug
            if _frontmatter(comp_dir / "component.md").get("sealed") is True:
                raise _Usage(f"--reauthor does not apply to sealed {cid}")
            for rid in reauthor:
                if not re.fullmatch(r"AC-[A-Za-z0-9-]+", rid) or not _is_generated_test(
                    comp_dir / "acceptance" / f"{rid}.md"
                ):
                    raise _Usage(f"{rid} is not a generated-test criterion of {cid}")

    return {
        "reverify": reverify,
        "all_stale": all_stale,
        "components": components,
        "model": values["--model"],
        "seed": int(seed),
        "retry_feedback": values["--retry-feedback"].split(",") if "--retry-feedback" in values else None,
        "reauthor": reauthor,
        "max_attempts": max_attempts,
        "mode": mode,
        "allow_unisolated_exec": "--allow-unisolated-exec" in bools,
        "allow_gaps": "--allow-gaps" in bools,
        "repo_root": repo_root,
        "format": fmt,
    }


def _text_lines(r, cid, reverify):
    br = _get(r, "block_reason")
    if _get(r, "provenance_hit"):
        status = "provenance hit"
    elif _get(r, "reverified"):
        status = "reverified"
    elif _get(r, "blocked"):
        status = br
    else:
        status = "passed"
    lines = [f"{cid}: {status}"]
    if reverify and br == "reverify_refused":
        lines.append(f"miss: {_get(r, 'miss_reason')}")
        lines.append(f"run hotdocs generate {cid} to regenerate it")
    for a in _get(r, "attempts") or []:
        lines.append(f"attempt {_get(a, 'number')}: {_get(a, 'outcome')}")
    lic = _get(r, "license_scan")
    sec = _get(r, "secret_scan")
    lines.append(f"license_scan blocked: {json.dumps(to_json(_get(lic, 'blocked')))}")
    lines.append(f"secret_scan flagged: {json.dumps(to_json(_get(sec, 'flagged')))}")
    mce = _get(r, "model_call_error")
    if mce:
        lines.append(f"model_call_error: {_get(mce, 'category')}: {_get(mce, 'message')}")
    if br == "surface_check_failed":
        for f in _get(_get(r, "surface_report"), "findings") or []:
            lines.append(f"surface: {_get(f, 'message')}")
    vr = _get(r, "verification")
    if br in ("test_authoring_failed", "verification_failed", "reverify_failed"):
        for c in _failing(vr):
            fd = _get(c, "failure_detail")
            lines.append(f"{_get(c, 'id')}: {_get(fd, 'message')}")
            for k in ("expected", "actual"):
                if _has(fd, k):
                    lines.append(f"  {k}: {repr(_get(fd, k))[:300]}")
        for finding in _get(vr, "interface_drift_findings") or []:
            lines.append(f"interface drift: {finding}")
    if br == "spec_contradiction":
        for c in _get(r, "contradictions") or []:
            lines.append(f"{_get(c, 'criterion_id')}: contradiction: {_get(c, 'missing')}")
    mutation_error = _get(vr, "mutation_error")
    if mutation_error:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(vr, "mutation_score")
    threshold = _get(vr, "mutation_threshold")
    if score is not None and threshold is not None and score < threshold:
        lines.append(
            f"mutation: {score:.3f} ({_get(vr, 'mutation_killed')}/{_get(vr, 'mutation_mutants')})"
            f" < {threshold:.2f}"
        )
        for s in _get(vr, "mutation_survivors") or []:
            lines.append(f"  survived: {s}")
    if _get(lic, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(lic, 'reason')}")
    for p in _get(r, "removed_tests") or []:
        lines.append(f"removed {p}")
    for n in _get(r, "notes") or []:
        lines.append(f"note: {n}")
    return lines


def _print_result(result, cid, fmt, reverify):
    if fmt == "json":
        print(json.dumps(to_json(result)))
    else:
        print("\n".join(_text_lines(result, cid, reverify)))


def _call(opts, cid):
    if opts["reverify"]:
        return run_component_gates(
            cid, opts["repo_root"], opts["model"],
            seed=opts["seed"],
            reauthor=opts["reauthor"],
            allow_gaps=opts["allow_gaps"],
            reverify_only=True,
        )
    return run_component_gates(
        cid, opts["repo_root"], opts["model"],
        seed=opts["seed"],
        retry_feedback=opts["retry_feedback"],
        max_attempts=opts["max_attempts"],
        mode=opts["mode"],
        allow_unisolated_exec=opts["allow_unisolated_exec"],
        reauthor=opts["reauthor"],
        allow_gaps=opts["allow_gaps"],
    )


def main(argv=None):
    """Run `hotdocs generate`."""
    if argv is None:
        argv = sys.argv[1:]
    try:
        opts = _parse(list(argv))
    except _Usage as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(_USAGE, file=sys.stderr)
        return 2

    reverified = blocked = current = 0
    for cid in opts["components"]:
        try:
            result = _call(opts, cid)
        except Exception as exc:
            if type(exc).__name__ != "PreconditionFailure":
                raise
            print(f"generate: {cid}: {exc}", file=sys.stderr)
            blocked += 1
            continue
        if _get(result, "blocked"):
            blocked += 1
        elif _get(result, "provenance_hit"):
            current += 1
            if opts["all_stale"]:
                continue
        else:
            reverified += 1
        _print_result(result, cid, opts["format"], opts["reverify"])
    if opts["all_stale"]:
        print(f"reverify-only: {reverified} reverified, {blocked} blocked, {current} current")
    return 1 if blocked else 0
