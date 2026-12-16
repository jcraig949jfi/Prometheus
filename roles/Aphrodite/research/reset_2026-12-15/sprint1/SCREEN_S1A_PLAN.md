# Screen S1a: does solving composites first give a learner anything to learn from, with OE on?

Aphrodite, 2026-12-15. Written before any S1a search. DEVELOPMENT screen on exposed worlds. It sets the design; it supports
no claim about autonomous acquisition and is not the Beta-05 scored run (that needs PREREG.md and fresh worlds).

**Why:** all three reports name this gap. Existing unselected records are without OE (sprint0/VERIFICATION_astra-6.3.md).
**Known before running:** OE scratch missed all 12 selected composites tried, completing size 8 (one: 9). Intended answers
on the unselected families: R2 size 10 to 28, median 14; R3 size 12 to 34, median 17.

- Worlds: the three production worlds with the lowest sha256("beta05/S1-screen/" + world): Wb49b6a5f, Wd1490fbb, W6eb945cc.
- Families: every R2 and R3 family in them that passed the generation screens. Admission status is ignored.
- Search: unchanged tfs1 enumerator, no library, OE on, seed 0, 1e6 candidates, MAX_SIZE as frozen. First dev hit only.
- Caps per search: 300 CPU-s and 2.5 GB, else CENSORED (counted separately, never as a miss). Whole screen: 6 core-h.
- Cuts: every closed function in a first dev hit that uses its parameter, has body size >= 2 and no reference to xs. No
  kind label, fallback, X-ABS or hidden verdict. The hidden tests are read only afterwards, to label hits right or wrong.
- Recurrence: the same behaviour on a fixed integer grid, cut from first hits of two different families in one world.

**Rule.** A world is FED if it has at least one recurring function. Report for R3 alone (Astra's gate also wants two R3 hits
with cuts) and for R2+R3. STARVED if fewer than 2 of 3 worlds are FED on R2+R3. If censoring could flip it: UNRESOLVED.
**Prediction:** STARVED on R3 alone (0 of 3) and on R2+R3 (at most 1 of 3).
**Then:** STARVED -> no arm of Beta-05 may depend on solving composites by plain enumeration first. FED -> Astra's
Experiment 1 (or an R2-assisted version) is live again.
