# Sprint 0 evidence packet (shared by all three studies)

Compiled 2026-12-15 by Aphrodite at main b79b1199d. Pointers first; the statements below are the seat's own records and
are to be checked, not trusted.

## Question
Can the system choose what to learn from experience, acquire that component and reuse it without receiving the task
decomposition or a certifier-guided curriculum? (Beta-05. Acquisition, utilization and autonomy are separate
measurements. Improving the learner's future search procedure is a further claim needing its own intervention.)

## Sources (main, under roles/Aphrodite/)
- beta04/SYNTHESIS.md; beta04/PHASE3_WIND_TUNNEL_INTERFACE.md; beta04/windows/W08_CLOSE_REPORT.md; beta04/reviews/
- beta04/tfs1/ (enum.py, library.py, compress.py, mutate.py, e3/, TFS1_DESIGN.md); beta04/foundry/; beta04/atlas/
- ops/campaigns/C-015/ (repository root); beta03/BETA03_48H_CLOSE_SYNTHESIS.md (the saturation finding)
- engine/v2b/ and beta02/R8_REPORT_AND_BETA02_CLOSE.md (memorisation exclusion; next-generation improvement NO)

## Sources (commit 4891c563c169095999a511e6667417c93c57ff56, branch sprint29/abstraction-expansion, NOT on main)
- comp_sprint27_natural/ and comp_sprint28_coupled/: contracts, receipts/, code. Look at conventional curriculum costs
  and the same-library control.

## What Beta-04 records
- Chains qualified / 15 (off/on = OE pruning; extraction frozen / X-ABS), seeds 0,1,2:
  off+frozen 7,9,8; off+X-ABS 9,10,8; on+frozen 12,11,12; on+X-ABS 15,13,13.
- All of these had the decomposition SUPPLIED and used certifier-guided R1 retry.
- Readout fallback off, both repairs on: 9/15. Fallback off in the original E3-KP: 0/15.
- X-ABS is a post-hoc, in-sample, single-motif patch.
- World demand: 5 of 12 worlds pass the strict gate; 15 admitted R3/R4 families; no R5. Two kind pairings only.
- Given correct stones: enumeration 14/15, mutation chain 13/15. No stones: 0/120. Scratch: 0/15.
- 1e6 candidates cover about 7% of the size-8 class.
- Acquisition without a supplied decomposition: NOT TESTED.

## Standing restrictions
Never open or quote: sealed worlds (WORLD_SEALED.json), secret seeds, unused reserves, credentials or private config.
Live-model experiments and Campaign 1 stay frozen. No model in candidate execution, scoring or adjudication.
Local CPU envelope: 16 core-h per item, 48 per rolling 24 h.
