"""B-253: the sealed `evidence_path` field must be relative to
VIGIA_EVIDENCE_DIR, never the resolved absolute path.

Firstness (observed): the same evidence, run from a different directory,
produced a different sealed `evidence_path` (and therefore a different
bundle) even after excluding timestamp fields, because `evidence_path` was
sealed as `str(self.evidence_path)` — whatever absolute form the CLI
invocation happened to pass.

Secondness: this is a different defect from B-166's `runtime_fingerprint`,
which deliberately includes `VIGIA_*` context so a batch does not reuse a
bundle when evidence or runtime changes (see BUGS_HISTORICO.md, B-166 and
the EF-8 refutation note) — that design is correct and untouched here.
`evidence_path` is a plain content field, not an identity/cache key; baking
an absolute path into it only leaks the producing machine's filesystem
layout, same failure class as B-251's sidecar path.

Thirdness (fix): `vigia_agent.py::_seal_evidence_path()` now seals the path
relative to `VIGIA_EVIDENCE_DIR` (falling back to the bare filename if the
evidence somehow falls outside it), instead of the raw CLI-supplied path.
"""
import json
import os
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _find_case():
    candidates = [
        os.path.join(REPO_ROOT, "cases", "corpus", "VIGIA-BREAK-016.json"),
        os.path.join(REPO_ROOT, "cases", "input", "VIGIA-BREAK-016.json"),
    ]
    return next((c for c in candidates if os.path.isfile(c)), None)


class TestB253EvidencePathRelative:
    def test_sealed_evidence_path_is_relative_and_location_independent(self):
        case = _find_case()
        if case is None:
            pytest.skip("corpus case not present")
        # PathGuard rejects --output paths that escape the agent's working
        # directory, so both runs share cwd=REPO_ROOT; what varies is how
        # --evidence itself is spelled (relative vs. resolved absolute) —
        # exactly the variation that leaked into the sealed field before
        # the fix.
        case_relative = os.path.relpath(case, REPO_ROOT)

        def run(output_name, evidence_arg):
            out = os.path.join(REPO_ROOT, output_name)
            try:
                proc = subprocess.run(
                    [sys.executable, os.path.join(REPO_ROOT, "vigia_agent.py"),
                     "--evidence", evidence_arg, "--case-id", "VIGIA-BREAK-016",
                     "--output", out],
                    capture_output=True, text=True, cwd=REPO_ROOT, timeout=120,
                )
                assert os.path.isfile(out), (
                    f"agent produced no bundle: {proc.stderr[-500:]}"
                )
                with open(out, "r", encoding="utf-8") as f:
                    return json.load(f)
            finally:
                for leftover in (out, out + ".sha256",
                                  out[:-5] + "_reasoning_trace.json"):
                    if os.path.exists(leftover):
                        os.unlink(leftover)

        bundle_a = run("b253_regression_tmp_a.json", case_relative)
        bundle_b = run("b253_regression_tmp_b.json", os.path.abspath(case))

        for bundle in (bundle_a, bundle_b):
            evidence_path = bundle["evidence_path"]
            assert not os.path.isabs(evidence_path), (
                f"evidence_path is still absolute: {evidence_path!r}"
            )
            assert os.path.expanduser("~") not in evidence_path

        # Same evidence, run from two different working directories: the
        # sealed evidence_path must be identical (location-independent),
        # even though runtime_fingerprint is allowed to differ (B-166).
        assert bundle_a["evidence_path"] == bundle_b["evidence_path"]
        assert bundle_a["evidence_path"] == os.path.basename(case)
