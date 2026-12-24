"""B-249 (disclosure half): the CAIE regime must reach the resolve metadata.

Without CAIE, REAL-009 drops from MALICE to SUSPICION. The scorer knew which
regime it ran under, but `_resolve_hypothesis` copied a fixed set of fields and
left that one behind, so nothing downstream could tell the two runs apart.

What a verdict computed without CAIE may *claim* is still an open design
decision (see B-249); these tests cover only that the regime is declared.
"""

import builtins
from pathlib import Path

import sift_orchestrator as so

CASE = Path(__file__).resolve().parent.parent / "data" / "cases" / "VIGIA-REAL-009.json"


def _resolve(monkeypatch) -> dict:
    monkeypatch.delenv("VIGIA_EBS_RESOLVE", raising=False)
    result = so.SIFTOrchestrator(case_id=CASE.stem)._analyze_ebs_json(str(CASE))
    return result["pipeline_meta"]["resolve"]


def test_live_caie_is_declared(monkeypatch):
    assert _resolve(monkeypatch)["caie_fractures_source"] == "live_caie"


def test_missing_caie_is_declared_when_it_changes_the_verdict(monkeypatch):
    live = _resolve(monkeypatch)
    real_import = builtins.__import__

    def without_caie(name, *args, **kwargs):
        if name.startswith("vigia.tools.caie"):
            raise ImportError("simulated CAIE unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_caie)
    fallback = _resolve(monkeypatch)

    assert fallback["motor_verdict"] != live["motor_verdict"]
    assert fallback["caie_fractures_source"] == "json_fallback"


def test_failed_engine_does_not_claim_a_regime(monkeypatch):
    import vigia_scorer

    def crash(_case):
        raise RuntimeError("simulated engine failure")

    monkeypatch.setattr(vigia_scorer, "_vigia_score", crash)
    resolved = _resolve(monkeypatch)
    assert resolved["motor_verdict"] == "ERROR"
    assert resolved["caie_fractures_source"] == "unknown"
