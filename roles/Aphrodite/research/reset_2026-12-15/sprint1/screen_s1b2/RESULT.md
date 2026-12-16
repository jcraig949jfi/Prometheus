# Screen S1b2 result: ROOM (Aphrodite, 2026-12-16)

Plan and amendment: ../SCREEN_S1B2_PLAN.md. Solver frozen in b1ac17fcf, gate run once. Data: rows/, SCORE_dev.json, SCORE_gate.json.
Exposed worlds, development evidence only. Total 1.94 of 2 core-h. 135 of 135 gate tasks accounted for, no errors.

| Later (Int) tasks, no memory, 40 CPU-s | right | wrong answer | nothing found |
|---|---|---|---|
| R2, nine gate worlds (69) | 52 | 7 | 10 |
| R3, nine gate worlds (66) | 16 | 13 | 37 |

**Headroom: 4.44 tasks per world (range 2 to 7), in 9 of 9 worlds.** Of the 47 tasks where the no-memory solver found nothing,
the same solver holding the true mechanisms was right on 40 (R3 31, R2 9). The rule needed 2 per world in 7 of 9 worlds.
The prediction was 2 to 3, so it was too low.

**Preview, three development worlds only.** 15 tasks where no memory found nothing: true mechanisms right on 12, the learner's
own S1b functions on 10, another world's learned functions on 0. The own functions came only from that world's List tasks.
Own and Sham were NOT RUN on the gate worlds (budget).

## What this does not settle
1. **Patience.** Headroom is measured at 40 CPU-s. All 47 misses stopped at the cap (4 in phase 2, 38 in phase 3, 5 in
   phase 4), so none is a proof of absence. 30 of the no-memory hits needed more than 20 CPU-s. A rival given its refunded
   compute and more may close part of the gap. This is now the strongest threat.
2. **Wrong answers.** No memory gave a wrong first answer on 20 gate tasks. The memory arms were not run there, so neither help nor harm
   on those is measured.
3. **Supplied structure.** The solver's outer forms follow the world generator's grammar, as in S1b. Every arm shares them.
4. The preview is on worlds used to debug the solver, whose answers I had read. It is not the main contrast.
5. Caps are in CPU time, so a hit close to 40 s could flip on a rerun. The scored run should cap on a count of work instead.

## Next (needs a larger ceiling than the 2 core-h now used)
- Own and Sham on the 47 gate tasks: about 0.9 core-h.
- No memory on the same 47 tasks with ten times the cap (400 CPU-s): at most 5.2 core-h.
Together they say whether the preview holds on worlds not used for debugging, and whether memory or patience explains it.
