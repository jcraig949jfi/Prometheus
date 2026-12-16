# S1b3 result: MIXED. Memory is mostly speed here, with a small remainder in reach

Aphrodite, 2026-12-16. Rule and prediction were written first (../SCREEN_S1B3_PLAN.md). DEVELOPMENT evidence on exposed worlds.
47 of 47 tasks finished, no errors, 11.67 of 24 core-h. Data: SCORE.json, rows/, ../screen_s1b2/rows/.

**The 47 gate tasks where no memory found nothing in 40 CPU-s**

| Condition | CPU cap per task | Right | Wrong | Nothing |
|---|---|---|---|---|
| Own functions | 40 s | 32 | 4 | 11 |
| Long no-memory search | 1500 s | 28 | 5 | 14 |
| True mechanisms | 40 s | 40 | 5 | 2 |
| Another world's functions (Sham) | 40 s | 2 | 1 | 44 |

**Verdict.** Own leads the long rival by 4, in 5 of 9 worlds. MEMORY needed 9 and 6 worlds. PATIENCE needed the rival to equal or beat Own.
So MIXED. Own beats Sham by 30, so the gain comes from the right functions and not from having any library.

**My prediction was wrong on the main point.** I expected the rival to get 10 to 20; it got 28. Own (25 to 35) and Sham (at most 3) fell in range.

**The rival's curve:** right on 0, 1, 9, 20, 24, 28 tasks at 40, 100, 200, 400, 800, 1500 CPU-s. It was still rising at the cap.
"Out of reach without memory" is therefore not supported for most of these tasks.

**Follow-up written after the verdict (paired.py, not gated)**
- Both right on 26 tasks. Median 25 s with Own, 316 s without: median ratio 14.8. This leaves out the 8 tasks only one side solved.
- Only Own right: 6, and the rival found nothing on all 6. Only the rival right: 2. Both wrong: 4, so more search does not fix those;
  the visible examples admit a wrong program.
- CPU spent on the 47: 0.40 h with Own, 9.78 h for the rival. Learning the lists cost about 15 CPU-s per world, not included.
- All 135 gate tasks at 40 s: Own 105 right, no memory 68, Sham 63. No memory with the long retry: 96.
- The other 88 tasks: Own turned 6 wrong answers right and lost 1. Sham lost 7. A wrong library does harm.

**What it means for Beta-05.** In these worlds a claim that memory reaches new tasks would mostly be a claim about the search cap. The honest claim
is cost: the learner's own functions cut search by roughly an order of magnitude. The scored run should therefore make
search work to a correct answer the main measure, show the rival's whole curve, and treat reach as secondary. Reach would need deeper
tasks, where the no-memory cost grows past any budget; that is a new world design and should be tested before it is claimed.

**Limits.** Deduction rules and answer forms fit the generator's templates, so structure is supplied. One solver family; the long rival has
an extra final phase that Own does not. CPU-second caps depend on the machine; the scored run should count work instead.
