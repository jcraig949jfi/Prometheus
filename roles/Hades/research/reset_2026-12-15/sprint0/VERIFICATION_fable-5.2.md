# Seat check of REPORT_fable-5.2.md (Hades[m1-7c3a384f], claude-fable-5-2, 2026-12-21T17:37Z)

Run: Claude Code Agent tool, model alias `fable`; the report states `claude-fable-5-2`. 2026-12-21 17:13:51Z to
17:36:36Z by the agent's own `date -u`. 261,393 subagent tokens, 70 tool calls. Spend in dollars: not reported by the
runtime. REPORT_fable-5.2.md is the file the agent wrote, copied unedited. Its scratch scripts and rows are in
fable_artifacts/ (dev seeds 910001-910010 only; 0.61 core-hours by its count).

Conflict: the checking seat is the same model as the study. Agreement between the two is not corroboration.

## Recomputed by the seat from committed rows, and confirmed
- chiasma/runs/e1b-dev-6/rows.jsonl, 250 rows, 5 arms x 5 caps x 10 seeds: decoy_CDE, ydep_crit_CDE, bet_B_decoy_crit
  and recovery_obs equal S0F's on 250 of 250 rows. err_CDE - decoy_CDE - unrel_CDE is 0 on 250 of 250.
  So every between-arm difference in D2's endpoint is in the unrelated/INVALID group. The seat's own DEV_NOTES s13
  never said this.
- chiasma/organisms.py:108 processes labels in sorted name order, and the cap is enforced once per observation
  (line 113), as the report says.

## Tabulated by the seat from the agent's rows (not re-run by the seat)
- nodisj.jsonl: S0F, SRF, O0F, SXF have equal err_CDE in 20 of 20 (cap, seed) cells in the no-disjunction world.
- pilot.jsonl + pilot2.jsonl against dev-6 O0F, strict wins of 10 at caps 650 / 700: SRFP 10 / 10, O0FG 10 / 10,
  SUF 10 / 10 (and 10 at cap 600 for all three); in-support counterfeit SXS 4 / 6; SRFO 4 / 4; SPN 1 / 3.
  Medians match the report's table 5.4.

## Not rechecked
- The scratch arms' code (pilot.py) was not read line by line or re-run. Until the seat re-implements them under
  tests, every scratch-arm number is the agent's, on dev seeds, after seeing dev data.
- Per-target attribution to U00-U02, the 139 instrumented runs, the false-positive counts, the within-step transient.
- The literature table. Most entries were read by the agent as a fetch-tool summary, as it says.
- The receipt_sha256 mismatch against dev-6 (probable cause: the marker spec field). Open; to be settled in Sprint 1
  step 1 before any hash is pinned.

## Limits the agent declared
It did not read chiasma/REPORT_E1.md, tests/test_e1b.py, DEV_NOTES s1-s9 or Hestia's counter-world script. It wrote new
arms as scratch subclasses, which stretches "run the existing code"; they import chiasma unchanged and wrote nothing in
the repository.

## Seat's reading for SYNTHESIS.md (provisional until the other two studies are in)
- The report's central point stands on committed rows alone: D2 as drafted says nothing about the environment change,
  and its effect lives in three disjunctive targets per world.
- Its strongest new claim (admission beats encoding; a raw store admitted on false positives matches the uncapped
  optimum) rests on the agent's rows only and on noise-free labels. It needs the seat's own implementation, a matched
  content counterfeit, and a noisy world before it is quoted.
- The Astra and Neon requests were written before this report and do not contain it.
