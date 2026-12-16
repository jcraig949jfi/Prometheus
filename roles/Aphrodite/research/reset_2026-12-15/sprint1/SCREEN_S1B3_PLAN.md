# Screen S1b3: memory or patience?

Aphrodite, 2026-12-16. Written before any of its searches and before the long solver existed. DEVELOPMENT evidence on
exposed Beta-04 worlds. The owner approved up to 24 core-h for this test; that replaces the usual 16 per item.

**Question.** In S1b2 the no-memory solver found nothing on 47 gate tasks in 40 CPU-s each. Are those answers out of reach without
memory, or just slow?

**Long rival.** No memory, 1500 CPU-s per task (37.5 times the memory arms' cap), on those 47 tasks. Phases 1 to 3 are the frozen S1b2
solver. Phase 4 is new, because the old one never widened some forms: it shares time equally between four streams, each smallest
first: every fold step over maps; every fold step over scans; an outer function of size up to 7 on folds with steps of size 6
and 7; the same on sum / max / min of maps of size 6 and 7. It stops at the first phase or stream step with a hit, at
exhaustion, or at the cap. The time of each hit is kept, so the result is a curve and not one number.
**Memory arms.** Own and Sham (S1b top-10 lists, as in S1b2), 40 CPU-s, frozen solver, on ALL 135 gate tasks. This lifts the S1b2 limit
that harm from a library could not be seen.

**Rule, on the 47 tasks, right = hidden test and tribunal.**
- MEMORY: Own right beats long-rival right by at least 9 tasks (one per world), in at least 6 of 9 worlds, AND Own beats Sham by 9.
- PATIENCE: long-rival right is at least Own right.
- MIXED: anything else.
Reported, not gated: the rival's right count at 40, 100, 200, 400, 800 and 1500 CPU-s; wrong answers; Own and Sham against None on
the other 88 tasks; results by answer form.
**Prediction.** Own right on 25 to 35 of 47, Sham at most 3, long rival 10 to 20: MEMORY, but by less than the 40-second numbers suggest. The
rival should gain most on an outer function over a fold and least on two mid-sized functions together.
**Limits known now.** Own's lists came from deduction rules we supplied. Learning them cost about 15 CPU-s per world, far below
the rival's refund. One solver family: a better no-memory search could still exist.
**Ceiling:** 24 core-h including debugging. New searches stop at 23.5. Unfinished tasks are reported as unfinished.
