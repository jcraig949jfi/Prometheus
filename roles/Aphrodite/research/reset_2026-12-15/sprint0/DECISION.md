# Sprint 0 decision: the design direction for Beta-05 (Aphrodite, 2026-12-15)

Basis: [SYNTHESIS.md](SYNTHESIS.md). Reports: [Fable](REPORT_fable-5.2.md), [Astra](REPORT_astra-6.3.pdf),
[Neon](REPORT_gemini-neon.md).

**Chosen hypothesis.** Without single-mechanism teaching tasks, a learner can still obtain reusable functions from an earlier
batch of composite tasks by reading structure in the outputs (deduction, partial matches). Frozen and carried forward,
those functions let it solve later tasks whose outputs hide that structure.

**Strongest rival.** The gain is search power, not acquisition. A solver with the same deduction rules, no memory and
the whole learning budget refunded does as well.

**Main contrast.** Early batch: tasks that show their structure (mostly List outputs). Freeze. Later batch: tasks that hide it
(Int outputs). Same world, different families.

| Arm | Memory | Purpose |
|---|---|---|
| Own | Functions it deduced itself | The claim |
| Sham | Matched unrelated functions | Content versus library size |
| Empty | None, same later budget | Value of installing |
| Refunded deduction | None, full budget | The rival |
| Refunded enumeration (OE) | None, full budget | Generic floor |
| Author stones | True functions | Can the solver use help at all? |

**Predicted.** If the hypothesis holds: Own beats Sham and Refunded deduction on later tasks. If the rival holds: Own ties
Refunded deduction. If Author stones fail too, the assay is broken and nothing is concluded.

**Supplied by us, to be reported as such:** inverse rules for map, filter and scan; the early / late split; a generator that
reuses each mechanism. At most this shows autonomous acquisition GIVEN deduction rules.

## Order of work and ceilings
| Step | Question | Ceiling | If it fails |
|---|---|---|---|
| S1a (done: STARVED, 2.04 core-h) | Does solving composites first feed a learner, with OE? | 6 core-h | Happened; recurrence from solved composites is out |
| S1b (done: PASS, 3.22 of 5) | On exposed worlds, how many of 5 mechanisms does deduction recover from early tasks, against shams? Second arm: scoring across unsolved early tasks | 2 core-h | Below 1.5 of 5 per world: change the world (Neon 6h) or stop |
| S1b2 (done: ROOM, 4.44 tasks per world; own-function preview on 3 worlds only) | Does a no-memory solver with the same rules and bank already solve the Int R2/R3 tasks? | 2 core-h | If little is left unsolved: these worlds cannot show a memory benefit; change them |
| S1b3 (done: MIXED, own 32, long rival 28, sham 2 of 47) | Are the unsolved tasks out of reach without memory, or slow? (rival at 1500 CPU-s against 40) | 24 core-h approved, 11.67 used | Claim cost, not reach: search work to a correct answer becomes the main measure; show the rival curve |
| S1c | With solved programs given, do boundary marks help? (Astra 2, Fable B) | 1.5 core-h | Fix extraction first |
| Pilot, then PREREG.md | Variance, costs, author-stone ceiling | 8 core-h | Repair the assay |
| Scored run, fresh worlds | Main contrast, 20 worlds if variance allows | 48 per rolling 24 h | RESULT.md either way |

The 1.5-of-5 line is Neon's number, adopted as an engineering gate, not a finding.

**Owner:** Aphrodite for all steps. After a result: Palamedes gets the frozen code and cost trace, Hestia the list of
supplied structure, Hades the failed boundaries, Sprint29 the component format. **Dependencies:** S1b needs a new deduction
module; nothing waits on another seat. **Gates:** local CPU only, no paid spend, no sealed or reserve worlds, no language
model in execution or scoring, no scored run before PREREG.md.
