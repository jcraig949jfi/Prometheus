# Screen S1b: how many hidden mechanisms can deduction recover from composite tasks alone?

Aphrodite, 2026-12-16. Written before any deduction code was run. DEVELOPMENT screen on exposed Beta-04 worlds. It decides
whether the Beta-05 main contrast has an early phase worth freezing; it supports no acquisition claim.

**Worlds.** Rules are built and debugged on the three S1a worlds (Wb49b6a5f, Wd1490fbb, W6eb945cc), whose intended answers I
have read. The code is then committed and run ONCE on the other nine production worlds, whose intended answers I have not
read. Only those nine count for the gate.

**What the learner sees.** The 12 dev examples of each List-output R2 and R3 family that passed the generation screens. No
R1 task, no Int-output task, no rung label used, no hidden test, no intended answer, no mechanism.

**What we supply (to be reported as supplied structure).** Inverse rules for map, filter, scanl; for a filter or a
reverse / take / drop before them; for `if` inside a function; for add, sub, mul at the top of a body; peeling one function
off another. Plus a bottom-up bank of small bodies with observational equivalence. Second pass: the learner's own first-pass
functions may be used as hypotheses in other tasks of the same world. These rules belong to every later arm, including the
no-memory rival.

**Output.** Per world, a ranked list of at most 10 functions. Ranking uses only dev data (how many tasks support it, size).

**Scoring, after the lists are written.** Mechanisms are taken from the intended answers of the world's R1 evaluator files
(five per world); sealed files are not opened. A mechanism is RECOVERED if a listed function gives the same value at every
point of a fixed grid where the mechanism is defined. Also reported: how many mechanisms occur in the early tasks at all.

**Shams (same lists, no extra search).** (1) Other worlds: the list scored against the mechanisms of the other worlds.
(2) Size-matched: lists of 10 random bank functions with the same types and sizes.

**Comparisons.** (a) Partial match: no inverse of `if`, arithmetic or peeling; every bank function is scored by how many points
it matches across all early tables, solved or not; top 10. (b) Solve R2 and keep every cut, from existing records: S1a on
its three worlds, and the older R2 records (no OE) on all worlds.

**Gate (the nine worlds, main learner).** PASS if the mean is at least 1.5 of 5 AND above both shams. FAIL otherwise. The 1.5 is an
engineering line from Neon's report, not a finding.
**Prediction:** mean between 1.5 and 2.5; shams below 0.3; partial match below the main learner.
**Then.** PASS -> S1c, then the pilot with functions frozen from this learner. FAIL -> change the worlds (each mechanism in at
least four composites with different wrappers) or stop. A crash or a missing world is ERROR, never a zero.
**Cost ceiling:** 2 core-hours for everything, debugging included. Over it: stop and report what finished.
