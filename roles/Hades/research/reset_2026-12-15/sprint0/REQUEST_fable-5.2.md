# Study request: Fable 5.2 (Hades reset Sprint 0, issued 2026-12-21)

You are an independent investigator for Prometheus. Answer the question in
section 1 of EVIDENCE_PACKET.md (appended below). Read the evidence, check the
ACTUAL IMPLEMENTATION and seek disconfirming evidence. Ask how inherited
knowledge changes the next attainable computation. Identify exactly what the
learner, the search procedure, the environment, the author and the verifier
each supply. This is an internal engineering decision: do not frame anything as
a paper or for publication.

## Access and limits

- Repository worktree (read only for you): the path given in the dispatch
  message. Read chiasma/REPORT_E1.md, chiasma/e1b/DEV_NOTES.md s11-s16,
  chiasma/e1b/PREREG_D.md, chiasma/e1b/verdict_d.py, chiasma/organisms.py,
  chiasma/e1b/arms.py, factor.py, world_d.py, run.py, sweep.py,
  chiasma/runner.py, chiasma/runs/e1b-dev-5..8/, chiasma/tests/test_e1b.py,
  roles/Hestia/reviews/2026-10-10_HADES_G3_CHIASMA_E1.md and
  roles/Hestia/reviews/g3_counter_world/. For the transfer question:
  `git show 4891c563c:comp_sprint29_abstraction/s29_p6_chronological_utility.py`
  and its receipt under comp_sprint29_abstraction/receipts/ at that commit.
- Do NOT edit, create or delete any file in the repository. Do NOT run any git
  command that writes (no checkout, stash, commit, add, reset, pull). Do not
  open any path whose name contains "holdout", "sealed" or "reserve".
- You may run the existing code to check a claim, ONLY with development seeds
  910001-910010, with `python -B`, writing output only to the scratch
  directory given in the dispatch message. Never generate, derive or use any
  other seed. Never write a FREEZE_D.json. Keep total compute under 1 CPU
  core-hour.
- Use web search for the literature. Say what you opened and read versus what
  you saw only in a snippet.

## Common brief

1. Search the current literature through today (2026-12-21), including recent
   primary papers, code, replications and negative results. Trace central
   claims to a DOI, arXiv identifier, stable URL or repository path and line.
   Explain the relevant result, its limitations and how its assumptions differ
   from ours. Report search terms, dates and access gaps. Flag unverified
   leads.
2. Reconstruct the strongest existing claim and the strongest competing
   explanation. Identify leakage, hard-coded structure, weak baselines, hidden
   costs and the true unit of replication. Give one quantitative prediction
   that could prove your preferred explanation wrong.
3. Propose at least two materially different experiments. For each: a minimal
   first test, controls, the decisive observation, sample-size rationale,
   compute estimate, failure modes, stop rule and the successor for a null.
   Identify one unconventional but testable alternative. End with a ranked
   recommendation and your most important uncertainty.
4. Work independently. Two other models answer the same question separately;
   you will not see their work. Keep model reasoning outside candidate
   execution, scoring and scientific adjudication.

## Your emphasis

Negative knowledge, exception sets, minimum description length and calibrated
abstention. Find an encoding that looks impressive only because it hides
costs. Apply that test to this system first: list every byte and every unit of
compute that the projected shadow, the raw store, the counterfeit and the
factored variants use and are or are not charged for, from the code.

## Report format (markdown, in this order)

1. Identity line: exact model id, research mode, UTC start and end time.
2. Answer to the question in five sentences or fewer.
3. Literature, with identifiers; opened-and-read versus snippet-only.
4. Strongest claim, strongest rival explanation, falsifying prediction.
5. Audit from the code: leakage, hard-coded structure, weak baselines, hidden
   costs, unit of replication, who supplies what. Cite file and line.
6. Experiments (at least two, materially different), with the items in brief
   point 3.
7. One unconventional alternative.
8. Ranked recommendation.
9. Most important uncertainty, and what you could not verify.
10. Search terms, dates, access gaps, commands run with their output.

Write the complete report to the report path given in the dispatch message,
then reply with that path, the UTC end time and a five-line summary.

---

EVIDENCE PACKET -- Hades / CHIASMA, reset Sprint 0 (issued 2026-12-21)

Same packet for all three researchers. Pure ASCII. Everything a reader without
repository access needs is inline. Repository paths are given for a reader who
has access; all are on the main branch at commit 63f647aab unless a commit is
named. This is an internal engineering decision: please do not frame anything
as a paper or for publication.

==============================================================================
1. THE QUESTION
==============================================================================

Can a compact memory of failure boundaries prevent recurring errors under a
binding storage budget, including when the environment changes?

"Failure boundary" here means a stored summary of things that were observed NOT
to hold (negative examples of a rule), kept so that the learner does not make
the same over-generalisation twice. "Compact" means it must beat storing the
raw failures at equal bytes, and beat a same-size memory with meaningless
content.

==============================================================================
2. THE SYSTEM (CHIASMA; code in chiasma/ and chiasma/e1b/)
==============================================================================

Pure Python standard library, deterministic, integer-only receipts.

2.1 World "PW-D" (chiasma/e1b/world_d.py)
- Objects are 32-bit masks over m = 32 binary primitives.
- Each target (a label) is a conjunction of primitives, or an OR of two.
- Three hidden "cores", each 4 primitives, each with one extra literal f_j.
  For core j: "ydep" targets = core_j & f_j & u & v; "decoy" targets =
  core_j & u & v (u, v a distinct primitive pair per target). Loads
  (ydep:decoy) are 12:4, 8:8 and 4:12, so 24 ydep and 24 decoy targets.
- 8 unrelated targets over the other 17 primitives (3 of them disjunctive, 2-3
  literals per term), plus one INVALID label (OR of two 5-literal laws).
- 6 "new" targets (core_j & f_j & u & v) switch on only in the last phase.
- Sampler: each core appears whole with probability 1/3; otherwise each of its
  literals appears independently with probability 1/4. All other primitives are
  fair coins. f_j is a fair coin, EXCEPT in phases A-C it is forced on whenever
  core_j is whole (the "false foundation": in A-B data, f_j looks redundant).
- Phases and lengths: A 1500, B 1500, C 1000, D 500, E 1500, F 1500
  observations. In C, 2% of objects are exceptions (a whole core with f_j
  absent). In D-F, f_j is independent. The learner is never told the phase.
- Every observation gives the true label of every active target (noise-free).
  If the object is INVALID, only that label is given.
- Cores, literals and targets are re-drawn from the seed, so a new seed is a
  new world.

2.2 Learner (chiasma/organisms.py, chiasma/e1b/arms.py)
- Positive memory P: per target, a list of cells. A cell is a set of
  primitives (a conjunction). The target is predicted true if any cell's set
  is contained in the object.
- On a false negative: try to WELD the new positive into an existing cell by
  replacing the cell with the intersection of the two sets. Cells are tried in
  order of support. If no weld is allowed, the object becomes a new cell.
- The WELD TEST is the only place failure memory is used: the intersection is
  refused if it is a subset of any stored negative for that target (that
  negative proves the generalisation is false).
- On a false positive: every cell that fired is deleted (retracted).
- The arms in this packet never "consolidate" (no pruning of implied
  literals). They all share the same learner; only memory storage differs.

2.3 Failure memory N, one variable across arms
  S0F   none. Every weld is allowed.
  SRF   raw: each negative stored whole as (target, object), FIFO eviction.
  O0F   "projected maximal shadow": each negative is intersected with the
        union of that target's current cell sets (its "support"); the result
        is stored only if it is not a subset of an already stored one, and it
        replaces stored ones that are subsets of it. Empty projections are
        dropped. Eviction is oldest first.
  SXF   counterfeit: the same procedure and the same number of bits per
        stored mask, but the bits are drawn uniformly at random from all 32
        primitives (not from the target's support).
  SPFF  as O0F, with the stored negatives also grammar-compressed (lossless).
  O0    as O0F, but positive memory is stored flat (not grammar-compressed).
All "F" arms store P with lossless Re-Pair grammar compression
(chiasma/e1b/factor.py): predictions and welds use the flat sets; only the
byte count changes.

2.4 Byte ruler (who is charged what)
- 1 byte per primitive id, 1 length byte per stored set, 2 bytes per support
  counter, 1 byte per target id.
- P also carries a 32 x 4 = 128-byte implication table in every arm (used
  only by consolidating arms, which are not in this comparison).
- A raw negative costs 2 + (number of primitives present in the object),
  about 18-20 bytes. A projected negative costs 2 + (bits in the projection).
- A grammar rule costs 3 bytes; a rule is created only if used >= 4 times.
- NOT charged: the eviction-order list for negatives, cell birth times, the
  grammar cache, Python object overhead. Compute is counted in "ops" but is
  NOT matched across arms (shadow arms use about 2x the ops of raw; SPFF about
  40x the CPU of O0F).

2.5 Budget ("cap") and eviction, identical rule for every arm
After every observation: while total bytes > cap, evict negatives (oldest
first); when none are left, evict whole cells, lowest support first, then
oldest ("pevict"). Uncapped sizes on one dev seed: flat P 743 bytes, factored
P 579-581 bytes, natural N about 17,000 bytes. So at caps 650-700 the factored
P leaves roughly 70-120 bytes for N; the flat P does not fit at all.

2.6 Scoring (chiasma/runner.py)
Every 100 observations a fixed probe set is scored against the truth: 300
random objects (all active targets) plus 4 "critical" objects per
ydep/decoy/new target (its core and pair present, f_j absent). The endpoint is
err_CDE: probe errors summed over the 30 checkpoints of phases C, D and E, for
groups ydep, decoy, unrelated and invalid. Lower is better. "A beats B" in a
cell = A's err_CDE strictly lower on at least 8 of 10 paired seeds.
bytes_peak is the maximum of the byte total AT CHECKPOINTS (every 100
observations), not at every step.

==============================================================================
3. HISTORY: WHAT FAILED, WHAT IS ONLY A DEVELOPMENT RESULT
==============================================================================

3.1 E1 (preregistered, frozen, evaluation seeds; chiasma/REPORT_E1.md)
Four hand-built organisms on a simpler world (PW-H: m = 16, one redundant
literal). O1 positive only; O2 + raw failures; O3 + projected shadow;
O4 + provenance and "revision seams". PRIMARY OUTCOME: FAIL. O4 beat both O1
and O2 in 3 of 9 cells. The compressed shadow did not help: O3 beat O2 on
err_CDE on at most 2 of 10 seeds in any cell. In E1 the byte cap never forced
eviction of P, and N rarely bound. The best organism was O0, which never
consolidates. A later addendum found that "consolidation" made P larger, not
smaller. E1's FAIL stands and must stay visible.

3.2 E1b development series (dev seeds 910001-910010 only; NOT results;
chiasma/e1b/DEV_NOTES.md s11-s16). Eight dev rounds on the same 10 seeds; arms,
worlds and caps were chosen after seeing them (forking paths).

dev-5, factored vs flat positive memory on PW-D (wins out of 10):
  cap   O0F>O0   median err_CDE O0 / O0F    cells evicted O0 / O0F
  550   10       16310 / 8038               10636 / 3897
  600   10       13107 / 7079                8233 /  515
  650   10       10609 / 6809                5945 /    1
  700   10        7696 / 5266                3097 /    0
  800    5        3338 / 3735                  28 /    0
  Uncapped (one seed): O0 = O0F = 1977 err_CDE.

dev-6, failure memory variants, factored P fixed (wins out of 10):
  cap   O0F>SRF  O0F>SXF  O0F>S0F  SRF>S0F  SPFF>O0F     median err_CDE
                                                         S0F/SRF/O0F/SPFF/SXF
  600    6        5        6        0       2 (6 ties)  8343/8343/7079/7122/8040
  650    9        9        9        2       6 (2 ties)  8343/7847/6809/5071/8023
  700    9        8        9        4       6 (2 ties)  8343/7560/5266/3763/8025
  800    9        8        9        6       7 (2 ties)  8343/7079/3735/2513/7424
  1200  10       10       10       10       1 (9 ties)  8343/5486/1747/1747/5343
  Uncapped (one seed): SPFF halves N (16989 -> 8845 bytes), identical errors.

dev-7 (a variant world where a lossy pruning is cheap and false): provenance
repair is real and beats its counterfeit, but only repairs damage that
lossless factoring avoids; it loses whenever bytes bind. No O4-family arm met
the charter's bar anywhere. The author recommended killing O4 as designed.

3.3 Draft confirmatory test (chiasma/e1b/PREREG_D.md, verdict_d.py; DRAFT,
never frozen, no evaluation seeds generated yet)
- PW-D defaults, caps 650 and 700 deciding, 800 reported, 10^6 uncapped.
- I1: uncapped, O0F's err_CDE equals O0's on 10/10 seeds. I2: every capped row
  has bytes_peak <= cap.
- D1: O0F beats O0 at caps 650 and 700.
- D2: O0F beats SRF AND O0F beats SXF at caps 650 and 700.
- 10 fresh seeds derived from the file's own hash at freeze. 240 runs, about
  5 CPU core-hours.

==============================================================================
4. THE OUTSIDE REVIEW (roles/Hestia/reviews/2026-10-10_HADES_G3_CHIASMA_E1.md)
==============================================================================

A same-model-family reviewer recomputed E1 exactly and then attacked it:
- RATIO COUNTEREXAMPLE. In E1 no organism can learn from A/B data whether f is
  needed, so every arm bets. The reviewer ran the FROZEN E1 code at two new
  ydep:decoy ratios (cap 1000, the 10 frozen seeds, 100 runs):
    R31 (18:6): O4>O1 10/10, O4>O2 10/10, O4>O4R 9/10   -> a PASS cell
    R13 (6:18): O4>O1  2/10, O4>O2  0/10, O4>O4R 0/10   -> a FAIL cell
  So E1's primary verdict was a function of a world parameter the experimenter
  chose. Across arms, the pre-shock bet ranks arms the same way err_CDE does in
  1,896 of 2,174 pairwise comparisons (0.872).
- D1 IS CLOSE TO ARITHMETIC: a strictly smaller lossless encoding evicts fewer
  cells under the same cap. Keep it as an instrument check, not a claim.
- D2 IS THE REAL CLAIM, "the first positive signal for the O3 idea anywhere".
  Risk: cap 700 vs SXF sits exactly on the 8/10 bar.
- The winning mechanisms (Re-Pair factoring, the eviction rule, the projection
  rule) are designed by the author and applied by the harness. Nothing is
  evolved or discovered by the learner.
- Suggestions: build a hedging organism; condition the endpoint on the bet;
  make revision cost something (label noise); require any future win at a
  ratio where the bet is right AND one where it is wrong.

==============================================================================
5. A RELATED RESULT FROM ANOTHER LINE (treat as a transfer question)
==============================================================================

comp_sprint29_abstraction/s29_p6_chronological_utility.py at commit 4891c563c.
A different system (a library of learned Boolean constraint schemas). 16
lineages. Acquire 12 schema families, observe 32 tasks of regime A, then keep
only 6 schemas chosen from PAST use, then evaluate on 48 future regime-A tasks
and 48 regime-B tasks in which previously dormant families surge. Mean search
cost (ops; lower is better) and memory:

  policy              stationary   shifted    bytes   exact (stat/shift)
  store all             161,627    186,742   14,385   0.9915 / 0.9897
  FIFO                  210,708    305,906    5,152   0.9915 / 0.9853
  frequency             161,616    329,541    5,403   0.9915 / 0.9823
  recency (LRU)         161,616    329,541    5,403   0.9915 / 0.9823
  measured reuse        161,649    335,120    5,240   0.9915 / 0.9823
  dependency-aware      161,685    332,423    5,292   0.9915 / 0.9823
  "richness" prior      218,998    289,765    5,713   0.9915 / 0.9823

Every use-based policy matches store-all in the stationary regime at about 35%
of the memory, and pays about 1.8x the search cost after the shift. Evicting
dormant knowledge is free until the regime changes. There is no return phase
(A -> B -> A) in that experiment, and no failure memory.

==============================================================================
6. THE STARTING PROPOSAL FOR SPRINT 1 (you are asked to improve or replace it)
==============================================================================

1. Reconstruct the D2 development result without confirmatory seeds; check
   every byte of index, boundary, metadata and eviction state is charged
   consistently; check uncapped equivalence and capped peak-memory invariants.
2. Compare O0F with SRF and SXF at 650 and 700 bytes, paired err_CDE, strict
   wins on at least 8 of 10 seeds for each comparison. O0 and S0F as controls.
   D1 reported separately as an instrument check.
3. Fresh evaluation seeds only after the gates. A separately versioned stress
   test with the ratio reversal (R31 vs R13). Hold budget and eviction policy
   constant. Measure errors, relearning cost and damage to prior successes
   after a shift and return.
4. If the gain disappears against a matched counterfeit, investigate the
   encoding advantage. If it survives, test whether the boundary predicts
   failures on a new family before exposing it to a learner.

==============================================================================
7. THINGS THE SEAT ALREADY SUSPECTS (check them; do not take them as settled)
==============================================================================

a. The counterfeit SXF may be too weak. Its masks are drawn from all 32
   primitives while real projections lie inside the target's support (about
   6-8 primitives). A random mask almost never contains a candidate weld, so
   SXF may be "no failure memory with a byte tax" (dev medians: SXF 8023-8040
   vs S0F 8343). A harder counterfeit keeps the masks inside the support, or
   gives each target another target's true boundary.
b. Projection may win only because a projected negative is about 3x smaller
   than a raw one (space saving), not because maximal sets carry structure.
   A raw store that keeps only the projected bits but skips the maximality
   filter, or a recency / hit-count eviction rule on raw negatives, would
   separate the two.
c. FIFO eviction is the weakest policy for raw negatives.
d. The raw arm and the projected arm use different eviction order semantics
   (object age vs mask age), and compute is not matched.
e. In PW-D nothing changes for the unrelated and decoy targets across phases,
   so "when the environment changes" is only weakly tested: the shift is one
   literal per core becoming necessary.
f. err_CDE is a sum over a fixed probe set that over-weights the critical
   region (4 critical probes per target on top of 300 random ones).
