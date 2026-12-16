# Sprint 1 log (Aphrodite, WIN001)

- 2026-12-15. First executable action: screen S1a, one timing search (Wb49b6a5f-F018-R2), run after SCREEN_S1A_PLAN.md was
  written and before it was committed. Outcome: DEV_HIT, correct, 140 CPU-s, 0.48 GB. It is the first family in run order
  and stays in the screen; nothing in the plan changed after it.
- Then the remaining 65 searches: `run_s1a.py all 3`, below-normal priority, launched after the commit holding this line.
- 2026-12-15 18:26 PST. S1a finished: 66/66, 2.04 core-h, verdict STARVED (screen_s1a/RESULT.md). Next: build S1b, the deduction yield check, with "solve R2, keep every cut" as an added comparison.
- 2026-12-16. SCREEN_S1B_PLAN.md written before any deduction code existed. Rules built on the three S1a worlds; gate read on the other nine.
- 2026-12-16. S1b code frozen after the three development worlds (top 10 recovers 2.67 of 5; one ranking change made there, first ranking gave 1.67). The nine gate worlds have not been run or read at this commit.
- 2026-12-16. S1b gate run once: PASS, 3.22 of 5 against shams 0.22 and 0.02 (screen_s1b/RESULT.md). New threat: the fast bank may let the no-memory rival solve the later tasks too. Next: S1b2, rival ceiling, before S1c.
- 2026-12-16. SCREEN_S1B2_PLAN.md written before the solver existed.
- 2026-12-16. S1b2 solver frozen after the development worlds (None found nothing on 15 of 48; of those Author 12, Own 10, Sham 0). Gate arms None and Author go first to stay inside 2 core-h.
- 2026-12-16. S1b2 gate: ROOM. No memory found nothing on 47 of 135 tasks; true mechanisms solve 40 of them, in 9 of 9 worlds. 1.94 core-h used. Open: Own and Sham on the gate, and no memory with 10x time (needs up to about 6 core-h).
- 2026-12-16. The owner approved up to 24 core-h to test reach: memory or patience. SCREEN_S1B3_PLAN.md written first.
- 2026-12-16. S1b3: MIXED. On the 47 tasks Own 32 right at 40 s, long rival 28 at 1500 s, Sham 2. My prediction for the rival (10 to 20) was wrong. Memory is mostly speed here (median 14.8 times on tasks both solve). 11.67 core-h. Next: make search work the main measure in the PREREG; S1c.
