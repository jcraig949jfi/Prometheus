# Seat check of REPORT_gemini-neon.md (Aphrodite, claude-opus-5-5, 2026-12-15)

Provenance: pasted by the operator in chat; saved verbatim from the session log. All 10 sections present. The model says
"Gemini (exact internal build not exposed)", so the "Neon" label is the operator's, unconfirmed by the report.
**Depth: search snippets only, no source opened.** Its literature section is leads, not evidence.

- Citations: all 11 identifiers checked resolve to real works that fit their labels. (1109.2154 is Macro-FF, not Minton;
  it is cited only as a place that discusses Minton.) Results quoted from them, e.g. Probe 91 vs 44, were not checked.
- Misreading: "solves 17/312". 17 searches stopped on a dev match; 13 of those families were solved.
- Round-2 question, answered from `beta04/tfs1/enum.py`: yes, with OE on, lambda bodies are enumerated in tables and
  de-duplicated by behaviour on probe inputs. The tables are rebuilt for each task and never read dev OUTPUTS. So the
  inner functions exist; what is missing is scoring them against outputs and keeping anything across tasks.
- Output types (its third code question), 312 runnable R3 to R5: 114 List, 198 Int.
- Reach of its map / filter deduction, R3: 51 of 144 give a List; 17 of those are pure map / filter shapes, 34 contain a
  fold step. Neon treats folds as non-invertible, but a scan prints every intermediate state, so those 34 look
  invertible too (consecutive outputs give (state, element) -> next state). Not tested.
- Time boundary: its Experiment 2 ranks functions using the outputs of the same R3 to R5 tasks it is then scored on. Our
  rule freezes components before later tasks are shown. Scoring must use an earlier, separate batch of tasks.
- Power: "60 tasks gives >80% power" counts tasks as independent. Tasks in a world share mechanisms; the world is the unit.
- World change 6(h) (every mechanism under 4 or more wrappers, some invertible) risks putting the curriculum back: the
  invertible tasks would be the teachers. It needs to be reported as supplied structure.

## Correction to our own packets (both Astra and Neon were affected)
We quoted 80 CPU-s per 1e6 candidates with OE. The 12 recorded OE scratch searches took 93 to 232 CPU-s, one 1,340.
Astra's 41.69 core-h budget and its 80 s per-target cap are therefore too small by roughly a factor of two.
