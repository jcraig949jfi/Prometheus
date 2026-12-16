# Screen S1a result: STARVED under the fixed rule (Aphrodite, 2026-12-15)

Plan: ../SCREEN_S1A_PLAN.md. Data: RESULT.json, rows/. Exposed development worlds; no claim beyond design.
66 of 66 searches accounted for, 2.04 core-h, median 108 CPU-s, 0 errors, 2 censored at 300 CPU-s.

| rung | searches | right | wrong first answer | nothing found | censored |
|---|---|---|---|---|---|
| R2 | 30 | 9 | 2 | 19 | 0 |
| R3 | 36 | 1 | 2 | 31 | 2 |

Worlds with a recurring function: 0 of 3, on R3 alone and on R2+R3. Prediction held.

**Censoring.** Two censored searches in two worlds could in principle have made 2 of 3 worlds FED, which the plan calls
UNRESOLVED. One of them, W6eb945cc-F033-R3, already has the identical search (seed 0, OE, 1e6, no library) completed in
the Beta-04 records: nothing found after 1e6. That leaves at most 1 of 3, so the verdict is STARVED. Wd1490fbb-F042-R3
remains unknown and cannot change it.

**What this does not say.** The rule asks for a function that RECURS. Nine correct hits (R2: 8, R3: 1) contain a cuttable
function seen once; see the list in RESULT.json. A learner that keeps one-off cuts from R2 is not ruled out. It is untested
whether those cuts match the hidden mechanisms. So: recurrence-based learning from solved composites is out;
"solve R2, keep everything" should be a cheap comparison in S1b, not assumed dead.
**Also:** 4 of 14 first answers were wrong, so Astra's wrong-answer effect exists on unselected tasks, but 50 of 64
completed searches found nothing. Reach is still the larger problem.
