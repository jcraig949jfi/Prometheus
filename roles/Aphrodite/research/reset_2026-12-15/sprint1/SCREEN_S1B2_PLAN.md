# Screen S1b2: is there anything left for memory to do?

Aphrodite, 2026-12-16. Written before the solver existed. DEVELOPMENT screen on exposed Beta-04 worlds.

**Why.** S1b's value bank covers every small body in about a second. If a solver with NO memory can already solve the later
(Int-output) tasks with it, stored functions cannot help, and the Beta-05 main contrast cannot be won in these worlds.

**Tasks.** Every Int-output R2 and R3 family that passed the generation screens, all twelve worlds. The solver is debugged on
the three S1a worlds, committed, then run once on the other nine. The nine are the gate.

**Arms, one solver, same search order and the same CPU cap of 40 CPU-s per task:**
- None: no memory. The rival.
- Author: plus the world's true mechanisms (from the R1 answers). Shows what perfect memory could add.
- Own: plus the top 10 from S1b's lists, learned only from that world's List tasks. Preview of the main contrast.
- Sham: plus the top 10 that S1b learned in another world (the next gate or development world by name).
None runs on every task. The three memory arms run only where None found no program, so they cannot show harm from a library.
That limit is accepted here and must be lifted in the scored run.

**Solver (supplied structure, no rung, test, witness or mechanism read).** Outer forms: head / last / sum / max / min of a map;
len / sum of a filter; foldl; a small function applied to any of them. One stage before: map, filter, scanl, rev / take / drop.
Inner bodies come from the S1b bank (size 8 for one input, 7 for two). Within a phase the smallest program wins.

**Measures.** Right = correct on the hidden test and tribunal. HEADROOM = tasks where None found nothing and Author is right.
**Rule (nine worlds).** ROOM if mean headroom is at least 2 tasks per world and present in at least 7 of 9 worlds. Otherwise
NO ROOM: these worlds cannot carry the main contrast, and the world design changes before anything else.
Own against Sham on the same tasks is reported, not gated.
**Prediction.** None is right on most R2 and about half of R3; leftovers are mainly a fold step over a mapped input, where two
mid-sized functions must be found together. Headroom 2 to 3 per world, so a narrow ROOM.
**Ceiling:** 2 core-h for the gate and development runs together, plus debugging inside the sprint's 16 core-h item limit.
Over the ceiling: stop and report what finished.

**Amendment, 2026-12-16, after the three development worlds and before any gate world.** Development cost 0.65 core-h and
gave headroom 4.0 per world, Own 3.33, Sham 0. All four arms on the gate would pass the 2 core-h ceiling. So the gate runs
None and Author first: they alone decide the rule. Own and Sham on the gate, and None with a much larger cap (is the headroom only a
matter of patience?), are run only if a larger ceiling is agreed. Solver, caps, rule and tasks are unchanged.
