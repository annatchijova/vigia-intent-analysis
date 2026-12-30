AMICUS CURIAE — HACK-BA-2026-001
=================================
Refutation Gate Log — Mandatory Refutation Protocol (Eco's Razor / Daubert)

Case ID      : HACK-BA-2026-001
Prepared by  : VIGIA Autonomous Agent (Claude Code / Anthropic, Mode 2)
Companion to : HACK-BA-2026-001_mode2_report_EN.md (full findings F-001/F-002/F-003)
Sealed core  : HACK-BA-2026-001_bundle.json, sha256
               84020183a707132afdcce6212458a038f7caec957b41f30cd66de67696a762a2
               (agent_verdict SUSPICION, motor_confidence 0.58, posterior 29/50)
Cronos trace : 06710c29-63f1-4bad-831d-c1769bd9dd30 (chain_ok=true, 60 entries),
               full transcript at ~/Desktop/cronos_audit_hackathon-BA_2026-08-09.md

PURPOSE OF THIS DOCUMENT
--------------------------
Per the "Refutation Protocol Documentation Requirement" (VIGIA CLAUDE.md), every
candidate finding that could have escalated past SUSPICION into INTENT or
MALICE must have its refutation gate documented explicitly, separately from
the finding itself, so a reviewer can audit the downgrade decision without
re-deriving it. This document is that record for HACK-BA-2026-001. It does
not introduce new evidence; it documents how existing evidence (case.json,
MANIFEST.md, rules.txt, and this session's independent re-verification) was
tested against each candidate escalation and why each was rejected pre-
emission.

REFUTATION GATE LOG — F-001 (selective enforcement of L78)
-------------------------------------------------------------
Candidate verdict : MALICE
                     (Mode-1's naive/label-blind pre-gate score was 0.85,
                     recorded in the sealed bundle as `naive_score`, pointing
                     toward the MALICE band before Daubert gating was applied)

Gate applied      : Mandatory Refutation Protocol (Eco's Razor)
                     + Daubert Concealment Gate

Gate rule         : Per the VIGIA verdict scale, MALICE requires ACTIVE
                     CONCEALMENT of intent — the attacker/actor hiding that
                     they are hiding. Evidence must show anti-forensics (log
                     deletion, timestamp manipulation, masquerading,
                     false-flag staging), not merely an inconsistency between
                     two applications of a rule.

Step 1 — Benign hypothesis: The Sponsor holds documented sole discretion over
Beginner/Open reclassification and is explicitly "not obliged to verify any
attestation" (rules.txt, L108-109). Under this hypothesis, non-enforcement of
L78 on witness-fitness and m402 reflects reliance on unverified self-
attestation at submission time — an operational choice permitted by the
rules — not deliberate selectivity against specific teams.

Step 2 — Test against full evidence:
  - Does the benign hypothesis explain the SIBLING criterion being verified
    (A7, compile gate) while the license criterion was not? Partially: L146
    describes the compile gate as producing "automatic disqualification,"
    consistent with an automated CI-style check, whereas no automated
    license-detection mechanism at non-root paths is evidenced. A tooling
    asymmetry is a plausible partial explanation.
  - Does it explain why A6 shows the organizers COULD and DID enforce
    eligibility manually, on a different criterion (Beginner/Open category),
    on the reporting team? Less cleanly — enforcement capability was
    demonstrated on one criterion and one team, which cuts against "the
    organizers lacked the apparatus to check eligibility at all." It does
    not, however, establish that the SAME apparatus was deliberately
    withheld specifically from the license criterion for specific winners.
  - Is any public fact concealed? No. A1, A2, A3 are all PUBLIC GitHub
    state, independently re-hashed bit-for-bit in this session:
    witness-fitness.bundle=1036f6cf..., m402.bundle=20f173ed...,
    adepe.bundle=92d59af3.... Nothing was hidden by any actor at any point.
  - Does `detect_eco_overinterpretation` find a staged/fabricated evidence
    pattern (which would itself be a MALICE-consistent signal — "too clean"
    evidence)? No: verdict NORMAL_DISTRIBUTION, obvious_ratio 0.0.
  - Does a compliant control exist, refuting "the rule was never checked for
    anyone"? Yes: adepe (A3) substantively complies (Apache-2.0 present at
    contract/LICENSE), showing the eligible pool was judged on merit for at
    least one winner.

Step 3 — devil_advocate field: Populated and verified (case.json,
pre-existing; re-tested here). It survives the test above only partially —
it does not fully explain the A6/A7 asymmetry away — but it is strong enough
that concealment cannot be established. The benign explanation is not proven,
but it is not refuted either; under the Daubert Concealment Gate, ties go to
the LOWER verdict.

Gate result       : Candidate REJECTED pre-emission.
                     - All facts hashed and public; nothing hidden.
                     - No fabrication/staging pattern detected.
                     - A rules-permitted low-verification posture (Sponsor
                       discretion, no attestation-verification obligation)
                       remains a live, unexcluded explanation for at least
                       part of the asymmetry.
                     - A compliant control (adepe) shows merit-based judging
                       occurred for eligible entries.
                     Emitted as SUSPICION, not MALICE.

Forensic note     : Architectural self-correction, run via
                     `validate_and_correct_analysis` before this gate log was
                     finalized: `correction_applied=false` — the SUSPICION-
                     level analysis was already sound and required no
                     revision by the self-correction pass. No incorrect
                     verdict was ever sealed; this is the gate intercepting a
                     candidate BEFORE emission, exactly as the Mode-1
                     deterministic motor is designed to do (it independently
                     produced the same SUSPICION verdict from
                     `naive_score=0.85` via its own gating), and as
                     independently reproduced here in Mode 2 by an LLM-
                     assisted, tool-driven investigation.

REFUTATION GATE LOG — Kappa (team Jaimeros, L153 candidate violation)
-------------------------------------------------------------------------
Candidate finding : A third eligibility violation — L153 (mandatory
                     midnightntwrk GitHub topic) — based on Kappa's current
                     (2026-08-09) absence from the set of repos carrying that
                     topic.

Gate applied      : Temporal-Verifiability Gate (a case-specific application
                     of the Mandatory Refutation Protocol to time-sensitive
                     public-state evidence: a snapshot taken AFTER the event
                     cannot, by itself, characterize state DURING the event).

Gate rule         : A CURRENT observation establishes a PAST (during-event)
                     state only if alternative explanations for change
                     between the two points in time are excluded.

Step 1 — Benign hypotheses (three, not mutually exclusive):
  (a) The midnightntwrk topic was present during the contest period
      (Aug 7-8) and was REMOVED afterwards.
  (b) The repository was PUBLIC during Aug 7-8, as required, and was set
      PRIVATE afterwards (consistent with the repo currently appearing
      unlocatable).
  (c) The repository was RENAMED after the event, so the original repo
      identity is not findable under the expected name.

Step 2 — Test against evidence: The only observed fact is Kappa's CURRENT
absence from the tagged, publicly-locatable set (established via the
reporter's own screen-recording of the full tagged set plus an independent
topic search, per CASE-ARTIFACTS.md A5). No independent archival snapshot
of Kappa's repository state during Aug 7-8 exists in this evidence set. None
of (a), (b), or (c) can be excluded with the evidence on hand; each would
produce the identical current observation.

Gate result       : Candidate REJECTED pre-emission — not because it is
                     false, but because it is UNVERIFIABLE with available
                     evidence. Disposition: ABSTAIN. Kappa is excluded
                     entirely from the SUSPICION evidentiary base: not
                     counted as a confirmed violation, not counted as
                     compliant. Its un-findability is recorded only as an
                     unresolved transparency observation.

Forensic note     : The reporter's own case file (CASE-ARTIFACTS.md, section
                     "A5 — mandatory refutation and disposition") had already
                     reached this exact disposition before this Mode-2
                     session began. This investigation independently
                     re-derived the identical ABSTAIN through the same
                     reasoning chain — itself a form of methodological
                     corroboration: two independent applications of the
                     Refutation Protocol (the reporter's own, and VIGIA's)
                     converge on the same conservative disposition.

SUMMARY TABLE
---------------
| Candidate escalation | Gate | Result | Final disposition |
|---|---|---|---|
| SUSPICION -> MALICE (F-001, A1/A2 license gap) | Daubert Concealment Gate | REJECTED — no concealment established | SUSPICION |
| NOISE/no-violation (L153, Kappa) | Temporal-Verifiability Gate | REJECTED — cannot confirm during-event state | ABSTAIN |

CLOSING NOTE
--------------
Downgrading a candidate MALICE finding to SUSPICION, and downgrading a
candidate confirmed-violation finding to ABSTAIN, are both the Refutation
Protocol working correctly (VIGIA CLAUDE.md, Mandatory Refutation Protocol,
Step 4: "Downgrade is not failure"). Neither downgrade weakens the core,
independently corroborated finding that a mandatory, known, trivially
checkable eligibility criterion (L78) was applied to at least two winners
inconsistently with how the organizers demonstrably applied its sibling
criterion (L146-147, via A7) and a different eligibility criterion entirely
(Beginner/Open category, via A6). That finding stands at SUSPICION, matching
the sealed Mode-1 verdict exactly.
