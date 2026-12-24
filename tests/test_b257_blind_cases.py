"""B-257: blind cases must not carry the answer, and neither must their folder."""

import json
from pathlib import Path

import pytest

import make_blind_cases as mbc
from vigia.ui.evidence_paths import EVIDENCE_ROOT_PARTS

REPO = Path(__file__).resolve().parents[1]
ALLOWED = set(json.loads((REPO / "blind_case_fields.json").read_text(encoding="utf-8")))


@pytest.fixture(autouse=True)
def _in_repo(monkeypatch):
    monkeypatch.chdir(REPO)


def _case(**artifact):
    return {
        "case_id": "FP-DEMO-1",
        "expected_verdict": "NOISE",
        "artifacts": [{"artifact_id": "clean_001", "description": "sshd log", **artifact}],
    }


def _blind(case):
    return mbc.blind_case(case, "FP-DEMO-1", "case-x", ALLOWED)


def test_unknown_fields_are_dropped_by_default():
    case = _case(metadata={"port": 22, "a_future_answer_field": "it is fine"})
    case["another_future_answer"] = "NOISE"
    blind, left_out = _blind(case)
    assert set(blind) == {"case_id", "schema_version", "artifacts"}
    assert blind["artifacts"][0]["metadata"] == {"port": 22}
    assert "a_future_answer_field" in left_out["artifact_fields"]
    assert "another_future_answer" in left_out["case_fields"]


def test_only_the_sentence_stating_a_verdict_is_withheld():
    blind, left_out = _blind(
        _case(description="Port 22 open. This supports the SUSPICION verdict. Two logins.")
    )
    text = blind["artifacts"][0]["description"]
    assert text == f"Port 22 open. {mbc.WITHHELD} Two logins."
    assert left_out["withheld_sentences"] == ["This supports the SUSPICION verdict."]


def test_evidence_that_merely_mentions_benign_is_kept():
    note = "incident already confirmed benign by team"
    blind, _ = _blind(_case(description=note))
    assert blind["artifacts"][0]["description"] == note


def test_case_and_artifact_ids_are_replaced_everywhere():
    blind, _ = _blind(_case(description="clean_001 belongs to FP-DEMO-1"))
    assert "clean_001" not in json.dumps(blind)
    assert "FP-DEMO-1" not in json.dumps(blind)
    assert blind["artifacts"][0]["description"] == "artifact-01 belongs to case-x"


def test_final_check_rejects_a_leak_the_copy_missed():
    leaked = {
        "case_id": "case-x", "schema_version": "ebs_v1",
        "artifacts": [{"artifact_id": "artifact-01", "description": "ABSTAIN"}],
    }
    with pytest.raises(mbc.BlindingError):
        mbc.check_blind(leaked, "FP-DEMO-1", ALLOWED)


def test_key_inside_the_blind_folder_is_refused(tmp_path):
    with pytest.raises(mbc.BlindingError):
        mbc.build(tmp_path / "blind", tmp_path / "blind" / "key.json")
    assert not (tmp_path / "blind").exists()


def test_committed_key_is_outside_every_evidence_root():
    key = mbc.KEY_PATH.parts
    for root in EVIDENCE_ROOT_PARTS:
        assert key[:len(root)] != tuple(root)
    assert mbc.OUT_DIR not in mbc.KEY_PATH.parents


def test_committed_files_match_the_generator(tmp_path):
    """Also catches files left behind by an older generator."""
    key_copy = tmp_path / "key" / "manifest.json"
    key_copy.parent.mkdir()
    key_copy.write_bytes(mbc.KEY_PATH.read_bytes())
    mbc.build(tmp_path / "blind", key_copy)
    fresh = {p.name: p.read_bytes() for p in (tmp_path / "blind").iterdir()}
    # security_audit.log is a git-ignored runtime log the scorer may leave here.
    committed = {
        p.name: p.read_bytes()
        for p in mbc.OUT_DIR.iterdir()
        if p.name != "security_audit.log"
    }
    assert committed == fresh
    assert key_copy.read_bytes() == mbc.KEY_PATH.read_bytes()
