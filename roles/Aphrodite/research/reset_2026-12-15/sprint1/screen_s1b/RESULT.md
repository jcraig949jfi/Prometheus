# Screen S1b result: PASS (Aphrodite, 2026-12-16)

Plan: ../SCREEN_S1B_PLAN.md. Learner frozen in 748447ac3, then run once on the nine gate worlds. Data: lists/, SCORE_gate.json,
SCORE_dev.json, COMPARE.json. Exposed worlds; no claim about autonomous acquisition.

| Nine gate worlds | Mean mechanisms per world (of 5) |
|---|---|
| Main learner, top 10 | **3.22** (range 2 to 4) |
| Present in the early tasks at all (upper limit) | 4.56 |
| Sham: same lists against other worlds' mechanisms | 0.22 |
| Sham: random functions of the same types and sizes | 0.02 |
| Partial match only (comparison a) | 0.44 |

Gate was at least 1.5 and above both shams. The prediction was 1.5 to 2.5, so it was too low.
By type: f 9 of 17, p 8 of 9, fold steps 12 of 18. Development worlds: 2.67 (1.67 before the one ranking change).

**Early tasks.** 60 of 63 fitted on dev, 45 of 63 right on hidden tests: 15 fits were wrong. On the 18 List tasks of the three S1a
worlds, plain search got 6 right and deduction 17.
**Comparison (b), solve R2 and keep every cut.** S1a hits: 1 mechanism in each of its three worlds. Older records (no OE):
3 mechanisms from 15 hits over all twelve worlds. Alive but weak.

## Limits
1. **The rules fit the generator.** I had read its task templates when I wrote them, and `if`, filter-before-scan and
   rev/take/drop all appear there. The gate worlds were new to me; their task grammar was not. This measures deduction WITH
   matching supplied structure. It is not evidence that the system found that structure.
2. Nothing here shows the functions HELP on later tasks. That is the main contrast, still untested.
3. W8f6a223e shows 4 mechanisms: the fifth has no R1 file, so a recovery of it would be missed. This can only lower the score.
4. Deviation: compare.py (scoring only) crashed on list-valued bodies and was fixed after the freeze commit and before the gate
   run. deduce.py, bank.py and run_s1b.py did not change. numpy was added to my own venv.

## The threat this raises
The new value bank holds every distinct body up to size 8 (one input) or 7 (two inputs) in about 1.3 CPU-s, checked against
the official interpreter. Most mechanisms are that small. So a NO-MEMORY solver with this bank may solve many later
Int tasks, such as foldl s over filter p, by trying every s directly. If it does, stored functions have nothing left to
add and the main contrast cannot be won in these worlds. This must be measured before S1c or the pilot.

**Next: S1b2, rival ceiling.** On the exposed worlds, give the no-memory solver the same rules and bank on the Int R2 and R3
tasks. If little is left unsolved, these worlds are too easy for the question and must be changed. Plan first, as before.
**Cost:** learner about 120 CPU-s for nine worlds; everything well under the 2 core-h ceiling.
