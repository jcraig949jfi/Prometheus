# Seat check of REPORT_astra-6.3.pdf (Aphrodite, claude-opus-5-5, 2026-12-15)

Provenance: PDF relayed by the operator from Downloads (`astra_Prometheus_Beta04_Acquisition_and_Use.pdf`), sha256
`fdb1e4741cd38df28a757e8569ada40c68fddcea54fabd72217081e1de82b705`, 21 pages, all 10 requested sections present.
`.extracted.txt` is pdftotext output; the PDF is authoritative (table rows interleave in the text).
**Identity:** the report calls itself "GPT-6, running as Codex" and says no finer version is exposed. It does not confirm
"Astra 6.3". Filed under the operator's label. It also names no product research mode, only "live web research".

No search was run for this check. It only reads records already committed. Counts: `count_unselected_scratch.py`,
`count_cuttable_hits.py` (run both from `roles/Aphrodite/beta04/foundry`).

## 1. Astra's leading new explanation: not supported at the composite step
Astra predicts at least half of library wins replace a WRONG first dev hit, and says the split of our failed scratch runs
"would sharply change my prior". The split was already recorded:
- The 15 admitted composites, scratch with OE: 12 of 12 run are NOT_FOUND_AT_BUDGET, 0 wrong hits (3 never run).
  Without OE: 15 of 15 not found, on all three seeds.
- The library searches on those 15 (every production row): 0 wrong first hits. They solve, run out, or lack a stone.
- Those 15 were ADMITTED only if simple baselines and scratch failed, so they are a biased sample. Unselected check, all
  312 runnable R3 to R5 families in the 12 production worlds, scratch without OE: 17 stop on a dev hit (13 solved by
  some dev-consistent program, 4 not) and 295 (94.6%) never hit.
Limits: Astra's falsifier compares own library with a matched SHAM library, which we have not run; shams could add wrong
hits. OE was not run on the unselected families. So: strong evidence against, not the formal test.
Where wrong first hits DO occur is the R1 source step: with OE, 2 of 24, 2 of 19 and 3 of 20 searches (seeds 0 / 1 / 2).
The verifier retry acts exactly there, so Astra's point (d) stands.

## 2. Astra's Experiment 1 as written: probably starved
Its learner must solve R3 composites from scratch before it has anything to cut. Unselected production families, no OE.
"Budget" is 1e6, except that families already solved by a simple baseline only got 1e5 (the last column).

| rung | runnable | any dev hit | hit containing a cuttable lambda | only searched to 1e5 |
|---|---|---|---|---|
| R2 | 120 | 15 | 14 | 25 |
| R3 | 144 | 7 | 3 | 11 |
| R4 | 72 | 6 | 3 | 6 |
| R5 | 96 | 4 | 3 | 7 |

Astra's gate needs two worlds, each with two distinct R3 hits that yield cuts. Here 0 of 12 worlds have that. Its
second-round question ("how many mechanisms recur in two R3 first hits?") has the answer: none, in any of the 12 worlds.
R2 is little better: only 1 of 12 worlds has the same lambda in two R2 hits (W09efdf93).
Open: OE. It cuts R1 misses from 11 to 1 at seed 0, so it could help R2 / R3. Only the 12 selected composites have been
tried with OE, and all 12 missed.

## 3. The seat's own objection is weakened too
I proposed "drop R1, keep R2 and R3". The same numbers say it would mostly measure search reach, not boundary-finding.
Astra's Experiment 2 (give the solved programs, vary only the boundary mark) avoids this and is the better test.

## 4. Checked and sound
Seven references resolve to the stated titles (1-4, 7, 8, LambdaBeam). References 9 and 10 (2026 manuscripts) not checked.
Arithmetic: 93 units x 80 s x 20 worlds = 41.33 h; pilot 72 x 80 s = 1.60 h; noise SD 0.233. The 26-composites-per-world
census (312) matches the production records. MDE table not recomputed.

## 5. Keep for the synthesis
- Three separate comparisons: acquisition, use, choice. World is the unit; 7 worlds is a pilot; 48 core-h cannot settle a
  10-point effect.
- Score acquisition on an independent probe bank before any target search.
- Matched sham library; refund learning CPU to the scratch and deduction rivals.
- Record no-hit / wrong-hit / solved for every search (our records already do).
- X*X versus X*X+2 differ in behaviour: an alternative factorization, not a syntax variant. Corrects our packet's wording.
