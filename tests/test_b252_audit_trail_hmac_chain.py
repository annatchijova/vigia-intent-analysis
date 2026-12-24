"""B-252: Mode 1's main audit_trail must be chained and, with a key
configured, HMAC-keyed — not a bare per-entry SHA-256 with no prev_hash.

Firstness (observed): `AgentAuditTrail.log()` computed
`entry_sha256 = sha256(entry)` with no `prev_hash` and no HMAC. Anyone with
local write access could edit, delete, or reorder entries and recompute the
(unkeyed) `entry_sha256` for the edited entries, undetected.

Secondness: Mode 1's outer `bundle_digest` hashes the whole bundle dict, so
a naive edit that leaves `bundle_digest`/the `.sha256` sidecar stale would
be caught — but both are unkeyed SHA-256, so an attacker can simply
recompute them after editing. Only a value requiring VIGIA_HMAC_KEY
survives that recomputation. This is the same failure class as B-251's
sidecar (unkeyed) and the same reasoning CLAUDE.md's chain v2 schema and
R3-5 tail anchor apply to the EBS v1 tool_execution_log.

Thirdness (fix, minimal-hardening option — see BUGS_PENDIENTES.md for the
deferred full ToolExecutionLogChain migration, not done here because it
would drop fields vigia_command_center.py / vigia/ui/normalizer.py read):
each entry now carries `prev_hash` + `entry_hash` (compute_entry_hash, same
primitive the v2 chain uses) and, when VIGIA_HMAC_KEY is set, `entry_hmac`.
The bundle also seals `audit_trail_tip_sha256`/`audit_trail_tip_hmac` as
siblings of `audit_trail`, anchoring the tail per R3-5.
"""
import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vigia.core.hash_chain import GENESIS_HASH, compute_entry_hash, compute_entry_hmac

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_HMAC_KEY_HEX = "11" * 32  # 32 bytes, valid per resolve_hmac_key()


def _find_case():
    candidates = [
        os.path.join(REPO_ROOT, "cases", "corpus", "VIGIA-BREAK-016.json"),
        os.path.join(REPO_ROOT, "cases", "input", "VIGIA-BREAK-016.json"),
    ]
    return next((c for c in candidates if os.path.isfile(c)), None)


def _run_agent(output_name, env):
    """`env` is the complete subprocess environment, not an increment —
    callers must build it explicitly (including whether VIGIA_HMAC_KEY is
    present or absent), since dict.update() cannot be used to remove a key
    the ambient test environment happens to have set."""
    case = _find_case()
    if case is None:
        pytest.skip("corpus case not present")
    out = os.path.join(REPO_ROOT, output_name)
    try:
        proc = subprocess.run(
            [sys.executable, os.path.join(REPO_ROOT, "vigia_agent.py"),
             "--evidence", case, "--case-id", "VIGIA-BREAK-016",
             "--output", out],
            capture_output=True, text=True, cwd=REPO_ROOT, timeout=120, env=env,
        )
        assert os.path.isfile(out), f"agent produced no bundle: {proc.stderr[-500:]}"
        with open(out, "r", encoding="utf-8") as f:
            return json.load(f)
    finally:
        for leftover in (out, out + ".sha256", out[:-5] + "_reasoning_trace.json"):
            if os.path.exists(leftover):
                os.unlink(leftover)


class TestB252AuditTrailChained:
    def test_entries_are_chained_and_hmac_keyed_when_key_present(self):
        bundle = _run_agent("b252_regression_tmp_keyed.json",
                             {**os.environ, "VIGIA_HMAC_KEY": TEST_HMAC_KEY_HEX})
        entries = bundle["audit_trail"]["entries"]
        assert len(entries) >= 1

        key = bytes.fromhex(TEST_HMAC_KEY_HEX)
        prev = GENESIS_HASH
        for entry in entries:
            assert entry["prev_hash"] == prev
            payload = {k: v for k, v in entry.items()
                       if k not in ("seq", "prev_hash", "entry_hash", "entry_hmac")}
            expected_hash = compute_entry_hash(entry["seq"], prev, payload)
            assert entry["entry_hash"] == expected_hash, (
                "entry_hash does not match recomputation from the entry's "
                "own content via the shared primitive — chain is not "
                "reproducible"
            )
            expected_hmac = compute_entry_hmac(key, entry["entry_hash"])
            assert entry["entry_hmac"] == expected_hmac
            prev = entry["entry_hash"]

        # Tail anchor: sealed as a sibling of audit_trail, matches the
        # last entry's own chain values.
        assert bundle["audit_trail_tip_sha256"] == entries[-1]["entry_hash"]
        assert bundle["audit_trail_tip_hmac"] == entries[-1]["entry_hmac"]

    def test_tampering_an_entry_is_detectable_without_the_key(self):
        bundle = _run_agent("b252_regression_tmp_tamper.json",
                             {**os.environ, "VIGIA_HMAC_KEY": TEST_HMAC_KEY_HEX})
        entries = bundle["audit_trail"]["entries"]
        assert len(entries) >= 1

        tampered = dict(entries[0])
        tampered["note"] = "edited by an attacker without the key"
        # An attacker without VIGIA_HMAC_KEY can still recompute the bare
        # entry_hash (it is unkeyed) ...
        payload = {k: v for k, v in tampered.items()
                   if k not in ("seq", "prev_hash", "entry_hash", "entry_hmac")}
        forged_hash = compute_entry_hash(tampered["seq"], tampered["prev_hash"], payload)
        assert forged_hash != entries[0]["entry_hash"]  # content really changed

        # ... but cannot produce a matching entry_hmac without the key: a
        # wrong/guessed key must not validate.
        wrong_key = bytes.fromhex("22" * 32)
        forged_hmac = compute_entry_hmac(wrong_key, forged_hash)
        real_key = bytes.fromhex(TEST_HMAC_KEY_HEX)
        valid_hmac_for_forged = compute_entry_hmac(real_key, forged_hash)
        assert forged_hmac != valid_hmac_for_forged

    def test_hash_only_mode_without_key_is_not_an_error(self):
        env = {k: v for k, v in os.environ.items()
               if k not in ("VIGIA_HMAC_KEY", "VIGIA_HMAC_KEY_FILE")}
        bundle = _run_agent("b252_regression_tmp_nokey.json", env)
        entries = bundle["audit_trail"]["entries"]
        assert len(entries) >= 1
        assert all("entry_hash" in e for e in entries)
        assert all("entry_hmac" not in e for e in entries)
        assert bundle["audit_trail_tip_sha256"] == entries[-1]["entry_hash"]
        assert bundle["audit_trail_tip_hmac"] is None
