"""B-249 (disclosure half): the CAIE regime must reach the resolve metadata.

Without CAIE, REAL-009, KIWI-004 and KIWI-005 drop from MALICE to SUSPICION. The scorer knew which
regime it ran under, but `_resolve_hypothesis` copied a fixed set of fields and
left that one behind, so nothing downstream could tell the two runs apart.

What a verdict computed without CAIE may *claim* is still an open design
decision (see B-249); these tests cover only that the regime is declared.
"""

import builtins
from pathlib import Path

import pytest

import sift_orchestrator as so

CASES = Path(__file__).resolve().parent.parent / "cases" / "corpus"
CASE = CASES / "VIGIA-REAL-009.json"
AFFECTED = ["VIGIA-REAL-009", "VIGIA_KIWI_004_ADV_CULPABILIDAD", "VIGIA_KIWI_005_ADV_INOCENCIA"]


def _resolve(monkeypatch, case: Path = CASE) -> dict:
    monkeypatch.delenv("VIGIA_EBS_RESOLVE", raising=False)
    result = so.SIFTOrchestrator(case_id=case.stem)._analyze_ebs_json(str(case))
    return result["pipeline_meta"]["resolve"]


def test_live_caie_is_declared(monkeypatch):
    assert _resolve(monkeypatch)["caie_fractures_source"] == "live_caie"


@pytest.mark.parametrize("name", AFFECTED)
def test_missing_caie_is_declared_when_it_changes_the_verdict(monkeypatch, name):
    case = CASES / f"{name}.json"
    live = _resolve(monkeypatch, case)
    real_import = builtins.__import__

    def without_caie(module, *args, **kwargs):
        if module.startswith("vigia.tools.caie"):
            raise ImportError("simulated CAIE unavailable")
        return real_import(module, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_caie)
    fallback = _resolve(monkeypatch, case)

    assert (live["motor_verdict"], fallback["motor_verdict"]) == ("MALICE", "SUSPICION")
    assert fallback["caie_fractures_source"] == "json_fallback"


def test_failed_engine_does_not_claim_a_regime(monkeypatch):
    import vigia_scorer

    def crash(_case):
        raise RuntimeError("simulated engine failure")

    monkeypatch.setattr(vigia_scorer, "_vigia_score", crash)
    resolved = _resolve(monkeypatch)
    assert resolved["motor_verdict"] == "ERROR"
    assert resolved["caie_fractures_source"] == "unknown"
