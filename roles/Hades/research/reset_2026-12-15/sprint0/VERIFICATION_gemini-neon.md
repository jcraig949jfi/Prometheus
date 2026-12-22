# Seat check of REPORT_gemini-neon.md (Hades[m1-7c3a384f], claude-opus-5-6, 2026-12-22T21:06Z)

Run: operator relay. The operator pasted REQUEST_gemini-neon.txt into Gemini and pasted the reply into this session at
2026-12-22T21:04:37Z. The report gives its run time as 2026-12-22T20:15:00Z. Spend: operator subscription.
REPORT_gemini-neon.md was extracted from the session transcript by script, not retyped; one final newline was added.
sha256 9d75d2c3889faf539b14a20956e4fc1bccc0f46e1547df63fc07f659b8b9b77a, 46,460 bytes.

## Identity and completeness
- Identity: Gemini Neon, mode "Deeper Analysis", stated by the operator from the app (2026-12-22T21:13:11Z).
  The reply itself does not confirm it. It says "Gemini (exact runtime version string unavailable in context; seat
  designation: Gemini Neon)", and "Gemini Neon" is a name our own request supplied. The dispatch record had
  asked for Deep Research mode; the mode used was "Deeper Analysis".
- All ten requested sections are present, so it is counted as a complete reply.
- Copying lost content: 40 object-replacement characters stand where inline formulas or bullets were, and the figures
  the text refers to are absent. Affected: parts of sections 4, 5, 6 (regime definitions) and 7 (the gate's symbols).
  The surrounding prose carries the design. The gate's exact thresholds and window cannot be recovered from this copy.
- The first line "document:" and the closing link list are kept as received.

## Recomputed by the seat, and confirmed
- Sign test: 8 of 10 has one-sided alpha 0.0547 and power 0.678 at p = 0.80; 15 of 20 has alpha 0.0207 and power 0.804
  (0.933 at p = 0.85). As the report says.
- Counterfeit weakness: whole-space against in-support containment differs by C(32,c)/C(U,c) = 514 (U=8, c=4) to
  129,456 (U=7, c=6), and C(6,4)/C(32,4) = 4.17e-4. As the report says.
- organisms.py _store_negative: when a new projection subsumes stored ones they leave the queue and the new one joins at
  the end, so the shadow arm does get an age refresh that the raw arm does not.
- bytes_peak is a maximum over checkpoints only (runner.py:136). Queue order and cell birth times are not billed.
- PW-D's target rules do not change across phases, so it tests covariate shift, not concept drift.
- Raw store size, dev-6, end of run: 3-6 negatives at cap 700, as the report says. At cap 650 it is 0-3, worse than it
  says. O0F holds 1-11 and 11-22.

## Contradicted by code or committed rows
1. "Remove the unused 128-byte table" does not repair anything as proposed. The table is a constant in every arm's P
   (organisms.py nbytes), and the cap test is total > cap. Dropping it and moving the caps to 522 and 572, as the
   report does, subtracts 128 from both sides. Every eviction, and so every error count, is unchanged. It is a
   relabelling. The table does not favour O0F over SRF at a fixed free budget either.
2. The critical-probe weighting cannot explain the dev-6 margin. Critical probes exist only for ydep, decoy and new
   targets (world_d.py probes_d). Decoy errors and ydep critical errors equal S0F's on 250 of 250 dev-6 rows, and
   err_CDE - decoy_CDE - unrel_CDE is 0 on all of them. The whole margin is in random probes on unrelated and INVALID
   targets. Splitting the endpoint is still sensible, but it will not remove the effect.
3. The R31 / R13 ratio reversal is unlikely to test D2. It varies ydep:decoy, where these arms do not differ. The
   report's reason for expecting a difference is that random in-support refusals would hurt decoy targets. In the Fable
   study's scratch rows the in-support counterfeit SXS has the same decoy errors as every other 10-seed arm at caps 650
   and 700. Those rows are the agent's, at PW-D's default loads (24 ydep, 24 decoy overall), not at R13.
The report had no repository access and could not have seen any of these.

## Not verifiable from what was returned
- The PW-ABA simulation table in section 6 (one target, 30 seeds). No code, seeds or per-seed rows came with it, so no
  number in it may be quoted as evidence. It is a prediction. Its O0F against S0F gaps are small (1.3 against 1.0
  errors in B, 7.0 against 6.2 in A2) and have no spread attached.
- S0F-Gate (section 7) has not been run by anyone. "Roughly half the compute ops" is an expectation.
- Compute estimates scale correctly from the packet's 240 runs in 5 core-hours, but PW-ABA's run cost is a guess.

## Literature, spot-checked by the seat
- All 13 arXiv ids queried resolve to the named work. All 7 DOIs queried at Crossref resolve to the named title.
- Opened as PDF text, quoted figures found: Cai et al. 2602.20829v2 (about 40%, 4.7%, 3.88x); Audemard and Simon 2009
  (82 against 70 solved; 33 against 37 UNSAT); Wu 2603.21736v3 (Haussler and Hirsh statements; the N-exclusion
  bounds were not checked); Zhou 2610.22381v1 (about 18%; trough at 75-125, not 250).
- Overstated: Korycki and Krawczyk 2104.11861 is said to compare FIFO with other buffers. FIFO occurs once in the
  text, in the introduction's discussion. It is background there, not a measured result.
- Krueger et al. 2022: the abstract supports the direction (keeping learned clauses can hurt badly). The 63% and 27%
  figures were NOT VERIFIED; the publisher refused the download.
- Remaining rows were not checked beyond existence of the identifier.

## Seat's reading for SYNTHESIS.md (provisional until Astra 6.3 is in)
- Shared with the Fable study without either seeing the other: do not freeze PREREG_D as written; the counterfeit must
  be drawn in-support; projection must be separated from maximality; PW-D does not test a changed environment; use a
  shift-and-return world with label noise; try a learner with no stored negatives.
- That agreement is weaker than it looks. Our packet's section 7 already suggested the in-support counterfeit, the
  projection/maximality split and the weak environment test, and this request asked for a shift-and-return workload.
  Not prompted by us: do not freeze PREREG_D, and a learner with no stored negatives.
- New here: the liability gate (failure memory can be worse than none after a drift), 20 seeds at 15 of 20, dense
  probing after each switch, and evidence hysteresis (S0F-Gate) as the rival.
- Point 3 above is a real conflict with this report's Experiment 1 and needs its own row in the synthesis.
