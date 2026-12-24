"""
tests/test_audit_gates.py
=========================
Red-team audit — decision gates.

H-04  Causal Closure Score: with no information, it must not enable MALICE_HIGH.
H-05  Corroboration gate counts quantity/label, not independent sources.
H-10  Artifacts silently discarded must appear in the verdict.
"""
from __future__ import annotations

from fractions import Fraction

import pytest


# ===========================================================================
# H-04 — Causal Closure Score: without information, MALICE_HIGH must not be enabled
# ===========================================================================

ccs_mod = pytest.importorskip(
    "vigia.core.causal_closure",
    reason="vigia.core.causal_closure not importable (run with PYTHONPATH=$(pwd))",
)
compute_causal_closure = ccs_mod.compute_causal_closure
GATE_THRESHOLD = ccs_mod.GATE_THRESHOLD


def test_ccs_all_none_sits_exactly_on_threshold():
    """
    Documents current behavior: with all 4 dimensions at None, each is
    substituted by 1/2 and the weights sum to 1, so CCS == 1/2 == threshold.
    This test is NOT xfail: it pins the boundary so the fix is visible.
    """
    result = compute_causal_closure()
    assert result.causal_closure_score == Fraction(1, 2), (
        f"CCS with all None should be exactly 1/2, got "
        f"{result.causal_closure_score}."
    )
    assert GATE_THRESHOLD == Fraction(1, 2), (
        f"This test assumes GATE_THRESHOLD == 1/2; adjust if it changed "
        f"(current: {GATE_THRESHOLD})."
    )


def test_ccs_no_information_forces_abstain():
    """
    H-04 FIXED (2026-07-23): formerly xfail. With zero information the gate
    must not enable MALICE_HIGH — insufficient_coverage forces ABSTAIN
    before the threshold is evaluated. Now a permanent regression guard.
    """
    result = compute_causal_closure()
    assert result.verdict_cap == "ABSTAIN", (
        "With zero causal coherence information, the maximum verdict should be "
        f"ABSTAIN. Got verdict_cap={result.verdict_cap!r}, "
        f"gate_passed={result.gate_passed}."
    )
    assert result.gate_passed is False
    assert result.insufficient_coverage is True
    assert result.dimensions_provided == 0
    assert "INSUFFICIENT COVERAGE" in result.explanation


def test_ccs_insufficient_coverage_abstains():
    """
    H-04 FIXED (2026-07-23): formerly xfail. 2+ dimensions None (here 3)
    is insufficient coverage — ABSTAIN before gate evaluation.
    """
    result = compute_causal_closure(temporal_coherence=Fraction(9, 10))
    assert result.verdict_cap == "ABSTAIN", (
        "With 3 of 4 dimensions unknown there is insufficient causal closure; "
        f"should ABSTAIN. Got: {result.verdict_cap!r}."
    )
    assert result.dimensions_provided == 1
    assert result.insufficient_coverage is True


def test_ccs_two_provided_still_insufficient():
    """Boundary: exactly 2 None (2 provided) is still insufficient (H-04)."""
    result = compute_causal_closure(
        temporal_coherence=Fraction(9, 10),
        semantic_resonance=Fraction(9, 10),
    )
    assert result.verdict_cap == "ABSTAIN"
    assert result.insufficient_coverage is True
    assert result.dimensions_provided == 2


def test_ccs_three_provided_evaluates_gate_normally():
    """Boundary: 3 of 4 provided → coverage sufficient, threshold applies."""
    high = compute_causal_closure(
        temporal_coherence=Fraction(9, 10),
        abductive_parsimony=Fraction(9, 10),
        adversarial_silence=Fraction(9, 10),
    )
    assert high.insufficient_coverage is False
    assert high.dimensions_provided == 3
    assert high.gate_passed is True
    assert high.verdict_cap == "MALICE_HIGH"

    low = compute_causal_closure(
        temporal_coherence=Fraction(1, 10),
        abductive_parsimony=Fraction(1, 10),
        adversarial_silence=Fraction(1, 10),
    )
    assert low.insufficient_coverage is False
    assert low.gate_passed is False
    assert low.verdict_cap == "ABSTAIN"


# ===========================================================================
# H-05 — Corroboration: MALICE requires INDEPENDENT sources, not quantity
# ===========================================================================

_scorer = pytest.importorskip(
    "vigia_scorer",
    reason="vigia_scorer not importable (run with PYTHONPATH=$(pwd))",
)
_vigia_score = _scorer._vigia_score


def _single_source_clones() -> dict:
    """
    Four artifacts from the SAME tool and the SAME evidence_type.
    There is no real heterogeneous corroboration: it is a single source repeated.
    """
    arts = [
        {
            "artifact_id": f"log_{i}",
            "evidence_type": "log_entry",
            "source_tool": "read_evidence",
            "timestamp": f"2026-04-10T10:0{i}:00Z",
            "raw_score": 0.9,
            "prior_trust": 0.9,
            "provenance_chain": [f"sha256:c{i}"],
            "description": "Same tool, same type — replicated entry.",
            "metadata": {"idx": i},
        }
        for i in range(4)
    ]
    return {
        "case_id": "FP-CORROBORATION-CLONES",
        "artifacts": arts,
        "temporal_violations": [],
        "caie_fractures": [],
        "expected_verdict": "SUSPICION",
        "peirce_chain": {},
    }


def test_malice_requires_independent_sources(monkeypatch):
    """H-05 — RESOLVED (B-068 gate, R4-3 v2): this test now guards the gate.

    History: the original version was xfail(strict=False) and only asserted
    when the verdict was already MALICE, so it sat permanently in XPASS
    without exercising anything. Verified 2026-07-17: the clone case scores
    0.4638 — ABOVE the 0.33 MALICE threshold — and it is the R4-3 v2
    corroboration gate (single soft collection domain, same tool/type) that
    caps the verdict at SUSPICION. That is exactly the property H-05
    demanded, so the test is rewritten as a direct, always-armed guard:

    The fixture receives a live-CAIE-shaped fracture through a narrow test
    double. It used to use a JSON-only `STATISTICAL_UNIFORMITY` declaration for
    that score mass; L-064 correctly removed its authority, so retaining it
    would make this a test of the wrong gate.

    1. The score must stay above the MALICE threshold — otherwise the gate
       is not the deciding factor and the guard silently stops testing it
       (the trap the old NOTE warned about). If a recalibration drops the
       clone score below 0.33, raise the fixture's raw_scores.
    2. Four same-tool same-type artifacts must NOT reach MALICE, and the
       reason must attribute the cap to the corroboration gate.
    """
    from types import SimpleNamespace
    from vigia.tools.caie import CrossArtifactIncongruenceEngine

    monkeypatch.setattr(
        CrossArtifactIncongruenceEngine,
        "detect_fractures",
        lambda _self: [SimpleNamespace(
            fracture_type="DOCUMENT_FORGERY",
            severity=0.9,
            artifact_a="log_0",
            artifact_b="log_1",
            interpretation="test-only live CAIE fracture",
            ttp_id=None,
        )],
    )
    result = _vigia_score(_single_source_clones())
    assert result.get("caie_fractures_source") == "live_caie"
    score = float(result.get("score", 0))
    assert score > 0.33, (
        "The clone fixture no longer crosses the MALICE threshold "
        f"(score={score}); the corroboration gate is not being exercised. "
        "Raise the fixture's raw_scores so this guard keeps testing the gate."
    )
    assert result.get("verdict") != "MALICE", (
        "MALICE was reached with a single source repeated 4 times. "
        "Corroboration must count independent sources, not artifact quantity "
        f"or labels. reason={result.get('reason')!r}."
    )
    assert "corroborat" in str(result.get("reason", "")).lower(), (
        "The verdict was capped below MALICE but not by the corroboration "
        "gate — the H-05 property is not what is being tested. "
        f"reason={result.get('reason')!r}."
    )


# ===========================================================================
# H-10 — A silently discarded artifact must be reported in the verdict
# ===========================================================================

# The silent drop (`except Exception: continue`) only occurs in the live CAIE
# branch. If CAIE is not available, _vigia_score uses fallback and does not go
# through that path, so the test requires CAIE importable.
pytest.importorskip(
    "vigia.tools.caie",
    reason="vigia.tools.caie not importable; the silent drop only occurs with live CAIE",
)


def _case_with_one_malformed_artifact() -> dict:
    return {
        "case_id": "AUDIT-REJECTION-VISIBLE",
        "artifacts": [
            {
                "artifact_id": "good_001",
                "evidence_type": "memory_process",
                "source_tool": "list_processes",
                "timestamp": "2026-04-10T10:00:00Z",
                "raw_score": 0.7,
                "prior_trust": 0.9,
                "provenance_chain": ["sha256:g1"],
                "description": "valid artifact",
                "metadata": {},
            },
            {
                # S-2 (2026-07-18): the original vector was raw_score
                # "not_a_number", but CAIE's Artifact accepts that today (the
                # Finite Math Shield clamps it downstream) — it is no longer
                # rejected, so it stopped exercising H-10. An evidence_type
                # outside the whitelist is the durable rejection: add_artifact()
                # returns False (B-067) and the scorer wiring used to ignore that
                # return, dropping the artifact with no trace.
                "artifact_id": "broken_001",
                "evidence_type": "totally_unknown_evidence_type",
                "source_tool": "list_processes",
                "timestamp": "2026-04-10T10:00:01Z",
                "raw_score": 0.6,
                "prior_trust": 0.9,
                "provenance_chain": ["sha256:b1"],
                "description": "artifact of an unknown type that CAIE rejects",
                "metadata": {},
            },
        ],
        "temporal_violations": [],
        "caie_fractures": [],
        "expected_verdict": "UNKNOWN",
        "peirce_chain": {},
    }


def test_rejected_artifact_is_surfaced_in_verdict():
    """H-10 — RESOLVED (S-2, docs/vigia-before/docs/PATTERN_HUNT_20260718.md, 2026-07-18).

    Was xfail: a malformed artifact was dropped in the scorer's CAIE wiring
    with `except Exception: log + continue`, no counter in the result, and
    caie_fractures_source stayed "live_caie" — the verdict read as fully
    analyzed while an artifact was silently omitted. The public caie.evaluate()
    path already surfaced artifacts_rejected; the wiring now mirrors it, plus
    the evidence-integrity ABSTAIN-on-NOISE gate (same doctrine as the P1
    temporal/normalization gates). Now a real guard."""
    result = _vigia_score(_case_with_one_malformed_artifact())
    rejected = (
        result.get("artifacts_rejected")
        or result.get("rejected_count")
        or result.get("rejected_artifacts")
    )
    assert rejected, (
        "A rejected artifact was discarded without reporting it in the output. "
        "A silent discard changes the verdict in an un-auditable way. "
        f"Result keys: {sorted(result.keys())}."
    )
    # The disclosure records WHICH artifact was dropped and why (reproducibility).
    details = result.get("rejected_details") or []
    assert any(d.get("artifact_id") == "broken_001" for d in details), (
        f"rejected_details did not identify the dropped artifact: {details}"
    )
    # Disclosure only — the verdict is NOT forced to ABSTAIN by a rejection: a
    # whitelist rejection of an unknown evidence_type is by-design (B-067) and a
    # legitimate NOISE. Forcing ABSTAIN here would contradict L-018 / the
    # FN-regression doctrine. (See vigia_scorer S-2 comment.)
