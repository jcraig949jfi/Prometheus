# Sprint 0 study report: Fable 5.2 investigator

| Field | Value |
|---|---|
| Model ID | `claude-fable-5-2` (as stated in my system prompt) |
| UTC start | 2026-12-15T21:27:45Z |
| UTC end | 2026-12-15T21:39:05Z |
| Research mode | Single investigator, no delegation. Repository code and committed result files read directly; short read-only analysis scripts on committed results; web search plus direct fetch of primary sources |
| Tools used | Read, Bash (cat / grep / python on committed files, `git log` read only), WebSearch, WebFetch |
| Repository state | main at b79b1199d (`C:\prometheus-worktrees\aphrodite-beta05`); Sprint 27/28 evidence at 4891c563 (`C:\prometheus-worktrees\evidence-4891c563`) |
| Scratch files | `C:\Users\jcraig949\AppData\Local\Temp\claude\s\367604316736\scratchpad\a1.py`, `a2.py`, `a3.py` (analysis only; nothing written to the repository except this file) |
| Not opened | WORLD_SEALED.json, secret seeds, unused reserves, evidence_wiki/config.json, credentials. I imported `tfs1` code modules for analysis; no call that reads a sealed file was made |

**Search terms (all generic, 2026-12-15):**
- library learning program synthesis negative result abstractions not reused 2025 2026
- "library learning" equality saturation anti-unification refactoring abstractions modulo equivalence
- unsupervised skill segmentation options compression minimum description length degenerate solutions identifiability
- bottom-up enumerative synthesis learn from partial solutions just-in-time guidance library of subprograms without curriculum
- "Library Learning Doesn't" single-use library reuse ablation
- hindsight relabeling program synthesis self-generated tasks
- execution decomposition compositional generalization neural program synthesis subgoals
- online library learning curriculum order sensitivity task ordering ablation
- component-based synthesis fragments mined from partially successful programs
- "Bootstrap learning via modular concept discovery"
- library learning inductive program synthesis matched search budget enumeration baseline 2025 2026
- agent skill library reuse evaluation 2025 learned skills rarely reused

**Access gaps:**
- The DreamCoder PDF came back as binary; I read the ar5iv HTML instead. Its ablation numbers are in figures I could not see.
- Dechter et al. 2013 (core.ac.uk) returned HTTP 403; seen only as a search snippet.
- Three long pages (Probe, the oriented-metrics paper, the prospective-compression paper) were read only up to the first 100,000 characters.
- No numpy in the local Python, so I could not import `tfs1/e3/organism.py`; I re-implemented its 15-line candidate rule inline for one analysis.
- I ran no searches on worlds. Every number of mine below is a count over committed files or a static size-class count.

Marking used below: **[V]** verified by me in code, a committed result file or the primary source; **[I]** my inference; **[U]** not verified (snippet or memory only).

---

## 1. Short answer

The question is whether the system can choose what to learn, acquire it and reuse it without a supplied decomposition or a certifier-guided curriculum. Beta-04 has not tested this, and what it did test says less about it than the synthesis suggests, in both directions.

1. **The extraction labels carry almost nothing; the task set carries the decomposition.** In all 49 distinct (world, mechanism, R1 program, stone) cases in the E3-R caches, the found R1 program contains exactly one extractable function. A rule that ignores the sealed `kind` label picks the same stone in 44 of 49; the other 5 are X-ABS re-cuts. [V, my analysis, section 3.2]
2. **What is actually supplied is the environment.** Every world ships two dedicated single-mechanism teaching tasks per mechanism, and blind size-ordered search returns their smallest solution, which is the mechanism in a one-node wrapper. Segmentation is trivial there by construction. It has never been exercised where it is hard. [V for the construction, I for the reading]
3. **"Given stones, composition works" is mostly size arithmetic.** For 8 of the 15 admitted families the stone-form witness sits in a size class of at most about 125,000 candidates, which a 1e6 budget exhausts whatever the library contains (up to 16 entries in my static count). [V, section 3.3]
4. **The project's own later evidence already shows the general pattern.** In Sprint 27/28 the same-library blind-enumeration control equals the learner to within 0.002% (delta 0.0 in Sprint 27, 51 operations in 2.6 million in Sprint 28), a simple complexity sort beats both learned curricula, and final held-out capability is the same under every curriculum order. Possession of the library does the work; no learned choice has yet beaten a trivial rule. [V, section 3.5]

My recommendation is a teacher-ablation experiment with a label-free arm and a cost-matched generic-enumeration arm, with the world as the unit of replication (section 6).

---

## 2. Who supplies what in Beta-04 (checked against code)

| Supplied thing | Who supplies it | Where | Status |
|---|---|---|---|
| Which tasks teach which mechanism (the R1 index) | Author, through the sealed world | `beta04/tfs1/e3/e3_known_positive.py:461-464` (`r1_families` filters sealed families on `rung == "R1"` and `mechanisms_used == [m]`) | [V] disclosed |
| Which stones go into the library for each composite | Author, through the sealed world | `e3_known_positive.py:466-467`, `614-618` (constituents-only library) | [V] disclosed as "oracle decomposition", but routing is a separate supply from task choice |
| The type of function to cut out (`kind` f / p / s) | Author, through the sealed world | `e3_known_positive.py:517`, used at `233-251` | [V]; worth about zero bits on R1 programs (section 3.2) |
| A rule that inverts one R1 template | Author | readout fallback `e3_known_positive.py:204-230` undoes the `post(red)` template at `beta04/foundry/generator.py:463-465` | [V]; 9 of 27 stone slots in the primary row use it |
| A rule that matches the ruler's cut | Author, after seeing failures | X-ABS `e3_known_positive.py:333-369`; the docstring says maximal absorption is right because "the foundry's R1 templates never place a context above the reducer ... ruler design knowledge" (`:345-347`) | [V] disclosed as post hoc |
| Retry after a test or tribunal rejection | Verifier | `e3_known_positive.py:529-532` plus the loop at `520-560` | [V]; 2 retries per cell in E3-R (`runs/e3r_production/E3R_RESULT.json`, `certifier_assisted_retries`) |
| Presentation order of the lifetime organism | Author, through the sealed rung | `beta04/foundry/qualify2.py:755` (`CURRICULUM` = sort by rung, then index); consumed at `tfs1/e3/organism.py:404-409` | [V]; the lifetime screen never ran |
| Dedicated teaching tasks: two single-mechanism families per mechanism | Environment | `foundry/generator.py:56` (`R1_per_mech: 2`), `:10`, `:13`, `:456-474` | [V]; this is the decomposition, delivered as data |
| Which composites are scored | Environment, by selection | Admitted set = families where the foundry's own chain worked and nulls failed; 15 R3/R4 over 7 of 12 worlds | [V] disclosed (review v1 F5) |
| Candidates | Learner | Size-ordered exhaustive enumeration with a hash order inside a size class, `tfs1/enum.py:80-82`, `:473-525` | [V] |
| Stopping rule | Learner | First dev-consistent program | [V] |

The learner proper contributes a fixed, non-adaptive enumeration and a first-hit stopping rule. Nothing in the pipeline adapts to experience except the contents of the library.

---

## 3. Findings from the implementation and the committed results

### 3.1 The headline counts reproduce
From `beta04/runs/kp_production/KPA1_POOLED_*.json` and `beta04/runs/e3r_production/E3R_RESULT.json`: [V]

| Row | Chains qualified / 15 |
|---|---|
| OE off, frozen extraction, seeds 0 / 1 / 2 | 7 / 9 / 8 |
| OE off, X-ABS | 9 / 10 / 8 |
| OE on, frozen | 12 / 11 / 12 |
| OE on, X-ABS | 15 / 13 / 13 |
| Fallback off, primary | 0 |
| Fallback off, OE on, X-ABS | 9 |
| Foundry stones given | 14 |
| All acquired stones of the world in the library (seed 0) | 7, same as constituents-only |

Two details the packet does not state:
- The scratch control in the OE cells is incomplete: 12 FAILED and 3 NOT_RUN at seed 0, so those cells count only at the lower bound. [V]
- The all-acquired row adds only one to three extra stones per world, so it does not test a large library. [V]

### 3.2 The `kind` label is not what makes extraction work
I took every acquired unit in the seven `runs/e3r_production/KPA1_W*.json` caches (all TFS-1 rows, all seeds, both OE settings) and applied a label-free rule to the found R1 program: every closed lambda of any of the three admissible types (the organism's rule, `organism.py:149-167`) plus the readout abstraction tried for both f and p. [V]

| Quantity | Count |
|---|---|
| Distinct (world, mechanism, program, stone) cases | 49 |
| Cases with exactly one label-free candidate | 49 |
| Label-chosen stone equals the label-free candidate | 44 (35 closed lambda, 9 readout fallback) |
| Label-chosen stone differs | 5, all X-ABS |

The five X-ABS cases are the instructive ones. Example from `KPA1_W483b8c31.json`: the search finds `(add 2 (min (map (lam x (mul x x)) xs)))`. The frozen rule cuts `(lam x (mul x x))`; X-ABS cuts `(lam x (add 2 (mul x x)))`, which matches the sealed mechanism. Both are correct factorizations of the same function.

**Reading [I]:** the "extraction non-invariance defect" is partly a ruler artefact.
- A stone counts as UNDERDETERMINED when it disagrees with the sealed mechanism on probes (`e3_known_positive.py:489-501`, rule 3 at `:730-731`), which penalizes a valid alternative cut.
- The synthesis itself records that two seed-0 rescues "still carry the mis-cut stones; the chain absorbed the missing part late in budget" (`beta04/SYNTHESIS.md`, section 3 item 2). So the alternative cut is usable; it just costs more search.
- A generalized X-ABS would be fitted to this ruler. The honest criterion for a stone is downstream utility, not agreement with the sealed term.

**Limit of this analysis:** it covers only R1 programs of mechanisms that composites needed, found by size-ordered search, which returns minimal programs. It says nothing about R0, R2 or mutation-found programs.

### 3.3 Composition given stones is close to exhaustive enumeration
For the 15 admitted families I read the stone-form witness size and class bracket from the given-foundry-stones row and counted size classes statically for synthetic libraries of 2 to 16 entries (scratchpad `a3.py`; uniform order inside a class; no OE). The figure is the chance that 1e6 charges reach the witness. [V for the counts, I for the model]

| Family group | n | Bracket with 2 stones | P(reach), 2 stones | P(reach), 12 stones | P(reach), 16 stones |
|---|---|---|---|---|---|
| List output, witness size 7 | 8 | 11,835 to 124,978 | 1.00 | 1.00 | 0.99 |
| List output, size 8 | 3 | 124,979 to 1,365,260 | 0.61 to 0.71 | 0.04 | 0.00 |
| Int output, size 7 | 2 | 131,402 to 1,427,485 | 0.67 to 0.94 | 0.00 | 0.00 |
| List output, size 9 | 2 | 1,560,745 to 18,359,485 | 0.00 | 0.00 | 0.00 |
| Expected total / 15 | | | 11.2 to 12.0 | 8.1 | 7.9 |

- The model under-predicts: both size-9 families were in fact solved at about 1e5 charges, so shorter dev-consistent programs than the witness exist. [V]
- Eight of fifteen positives need no selectivity in the library at all. For those, "the stones open the desert" means "a two-node name for a five-node subterm moves the answer into a class the budget exhausts".
- Library selection matters for about five families. A library of 12 unselected entries is predicted to cost about 4 of 15.
- The base rate behind "1e6 covers about 7% of the size-8 class" checks out: the Int size-8 class has 5.38 million members and 1e6 minus the 627,412 smaller programs leaves 6.9%. [V]

### 3.4 Unit of replication
- Seeds re-key the order inside a size class (`tfs1/enum.py:80-82`). The same 15 families, R1 tasks and dev sets are reused, so seeds 0 / 1 / 2 measure order luck, not generality. [V]
- The 15 families come from 7 worlds, 2 kind pairings (fp 11, fs 4 by skeleton count), 13 with List output and 2 with Int output. [V]
- The true units are the world (7, or 12 if non-qualifying worlds are counted as failures) and the mechanism (17 units). A 15 versus 13 difference is one or two families.

### 3.5 Sprint 27/28 (commit 4891c563): conventional curriculum costs and the same-library control
Different substrate (schemas over raw CNF), same question.

| Observation | Source | Status |
|---|---|---|
| Learner E versus blind enumeration over the same library G: mean 374,779.75 versus 374,779.75, delta 0.0, sd 0.0 | `comp_sprint27_natural/receipts/S27_P2_NATURAL_ACCUMULATION_RECEIPT.json:202-209` | [V] |
| Same contrast over 256 tasks: delta 51 operations in 2,595,721 | `comp_sprint28_coupled/receipts/S28_P2_SUSTAINED_LEARNING_RECEIPT.json:553-557` | [V] |
| The two arms differ only in the sort key of candidate pairs; G also registers every discovery | `comp_sprint27_natural/s27_engine.py:1208-1211`; `s27_p2_natural_accumulation.py:139` | [V] |
| Curriculum selection cost per 16-task pool: complexity sort 352 operations, uncertainty frontier 10,806, learned 16,607. Learned is 22% worse than the complexity sort (Holm p 0.0088) | `receipts/S27_P3_AUTONOMOUS_CURRICULUM_RECEIPT.json`, `policy_summary` and `paired_contrasts_K16_holm` | [V] |
| Oracle order beats random by 23% on pool cost | same file | [V] |
| Held-out cost is the same under all six orders (20,260 to 20,694; discovery 1.0 everywhere) | same file, lines 23, 37, 51, 65, 79, 93 | [V] |
| The oracle order is a hand-written depth table over 16 named families | `comp_sprint27_natural/s27_p3_autonomous_curriculum.py:43-61` | [V] |
| The primitive candidate generator is hand-built around 2- to 4-variable blocks | `s27_engine.py:815-860` | [V] |
| The Sprint 27 "metacognitive acceleration" verdict was re-attributed in Sprint 28: a simple feature rule (78,395) and a frozen pretrained policy (82,831) beat the online learner (149,245) | `comp_sprint28_coupled/receipts/SPRINT28_RESULTS_AND_EXTERNAL_REVIEW_PACKET.md`, scorecard row P1 and table 3.1 | [V] |

**Reading [I]:**
- Order changes the cost of getting there, not where the learner ends up, when the pool is finite and every task is eventually seen. A curriculum result therefore has to be judged on a budget-limited or open-ended stream; otherwise it is a cost result only.
- The same-library control is the right idea, but as built it tests one sort key. It cannot separate "the learner chose well what to store" from "anything that stores everything does as well", because G stores the same things.
- Three independent attempts at a learned choice (curriculum, meta-policy, composition order) each lost to or tied with a trivial rule. That is the prior I would bring to Beta-05.

### 3.6 The only autonomous-lifetime code has never produced evidence
- `tfs1/e3/organism.py` implements a label-free loop: mutation search, extraction of every closed lambda, an anti-unification compressor (`tfs1/compress.py`), and random-library, shuffled-history and random-archive controls. [V]
- It ran only as a smoke on exposed pilot worlds at 20,000 charges per family. In all 14 smoke runs the final library is empty and no family uses a library entry (`tfs1/e3/runs/SMOKE_SUMMARY.json`). R1 solved fraction 0.062, R2 and R3 0.0. [V]
- One unfinished 200,000-charge probe (`tfs1/e3/runs/PROBE_W1d5301d0_P1A1_s0_B200000.json`): 9 of 42 families solved, 1 uses a library entry. The solved programs are bloated by neutral drift, for example `(sum (rev (take (len xs) (zipw (lam a (lam b (pow 1 (add a (mul 1 (neg 3)))))) xs xs))))`. [V]
- **Reading [I]:** cutting closed lambdas out of drifted programs yields junk such as `(lam a (lam b (pow 1 ...)))`. The compressor has known-answer tests only (`tfs1/tests/run_tests.py:528-564`). Its behaviour on realistic corpora is unknown.

### 3.7 Smaller items
- `OE_EXTRA = (-3, -1, 0, 1, 2, 3, 5, 9)` (`tfs1/enum.py:65`) was committed at 2026-10-10 17:23Z (`8d0383ca0`), about two hours after the pilot ledger recorded a threshold stone that was under-determined between `x > 3` and `x > 4` (cited in `beta04/reviews/INDEPENDENT_REVIEW_RESULTS_v1.md:266`). The values affect only which pruned representative survives, and never read outputs. I could not establish whether the pilot informed the choice. Low severity, flagged. [I]
- Stones are judged on the same test and tribunal that admitted the families (already a standing limit in `e3r.py:85-88`). [V]

---

## 4. Literature (searched 2026-12-15)

| Source | Key result | Limits | How its assumptions differ from ours | Status |
|---|---|---|---|---|
| Ellis et al., DreamCoder, arXiv:2006.08381 | Wake-sleep library learning. Tasks are sampled from random minibatches with no teacher-ordered curriculum. Abstraction sleep refactors programs (about 10^14 refactorings of one example in a version space of about 10^6 nodes) to "expose reused semantic patterns" before compressing | 20 to 100 CPUs for about a day per domain; ablation numbers are in figures I could not read | Its autonomy comes from many tasks per concept and from refactoring before cutting. We cut the program as found, from one task | [V] ar5iv text |
| Cao et al., babble, arXiv:2212.04596 (POPL 2023) | Library learning modulo an equational theory, with e-graphs and anti-unification, because syntactic library learning "is not robust to syntactic variation" | The equational theory is an input | This is the principled form of X-ABS: the rewrite set is author-supplied but mechanism-blind | [V] abstract |
| Bowers et al., Stitch, arXiv:2211.16605 (POPL 2023) | Top-down corpus-guided abstraction search; 3 to 4 orders of magnitude faster than DreamCoder's compressor at comparable compression | Needs a corpus of programs; purely syntactic | A drop-in for `compress.py`; does not solve the cut-ambiguity problem | [V] abstract |
| Zenkner et al., AbstractBeam, arXiv:2405.17514 | Stitch inside bottom-up search: 50.2% to 53.6% and 36.0% to 39.6% on hand-written tasks; no gain, and slower, on a shifted synthetic set. "Unused abstractions can bloat the DSL" | One domain, small gains | Closest published analogue of our composition step; shows the benefit is distribution-bound | [V] |
| Berlot-Attwell et al., arXiv:2410.20274 | In two published library learners, learned functions are almost never reused: one verbatim reuse among about 20,000 lemmas; 3 reuses over 3,201 questions. Removing cross-task sharing costs one problem | Small ablations, two systems | Language-model learners, not enumeration. The lesson transfers: a gain attributed to a library must be shown to depend on reuse | [V] |
| Berlot-Attwell et al., arXiv:2504.03048 | Follow-up: zero verbatim reuse; at matched cost the non-library baseline is equal or better (35.9% versus 17.5% with one model) | Subsets for larger models; cost is a proxy | Same lesson: match total compute | [V] |
| Hernandez Cano et al., arXiv:2605.09985 (May 2026) | People choose helpers that anticipate future tasks ("prospective compression"); retrospective compression explains a sequential curriculum but not a grouped latent one | 26 and 25 participants analysed; no algorithm implements the prospective operator | Names our open problem exactly: what to store when future demand is unknown. Offers no method | [V] first 100k characters |
| Barke et al., Probe, arXiv:2010.08663 (OOPSLA 2020) | Guidance learned during the search from partial solutions (programs that satisfy a subset of examples); 91 of 140 solved against 44 unguided. Rewarding all partial solutions is consistently worse than a selective scheme | Needs several examples per task; restarts are costly | Self-chosen stepping stones inside one task, no curriculum. Selection of what to reward is the crux there too | [V] first 100k characters |
| Shi et al., FrAngel, arXiv:1811.05175 (POPL 2019) | Mines fragments from programs that pass some examples and reuses them | Java components; abstract only | Same idea as above with fragment reuse | [V] abstract only |
| Meyer and Tepe, arXiv:2511.02491 (Nov 2025) | Promotes subprograms of spurious candidates by giving them size 1, inside observational-equivalence enumeration; reports more than an order of magnitude over prior solvers | Strings and bit-vectors; experiments section not read | A current, label-free, single-task alternative to a learned library, built on the same pruning we call OE | [V] method; numbers from abstract and intro only |
| Shi et al., ExeDec, arXiv:2307.13883 | Predicting execution subgoals helps compositional generalization | Needs ground-truth decompositions for training | Subgoal discovery there is supervised, which is the thing we must not do | [U] search summary |
| Zenkner et al., arXiv:2503.08738 | Removing the subgoal model and just repeating execution-guided synthesis performs close to ExeDec except on length generalization | One domain; no per-category numbers in the text I saw | A published case where the "decomposition" component was mostly not the cause | [V] |
| Jiang et al., LOVE, arXiv:2212.04590 | Likelihood-based skill segmentation is underspecified, "including degenerate solutions"; a description-length penalty selects shared structure | Offline trajectories | States the identifiability problem behind our cut ambiguity | [V] abstract |
| Nachum et al., arXiv:1909.10618 | "Most of the observed benefits of hierarchy can be attributed to improved exploration" | Continuous control | The same rival explanation as ours: the gain is a search effect, not an abstraction effect | [V] abstract |
| SkillEvolBench, arXiv:2605.24117 (May 2026) | With the library frozen before deployment, raw-trajectory reuse is the strongest baseline; induced skills mostly do not beat it and often lower held-out success | Single runs, no intervals | A clean acquisition-then-frozen-use design with a no-abstraction control, worth copying | [V] |
| Dechter et al., IJCAI 2013 | Iterated enumerate-then-compress over a task set bootstraps from almost nothing | Not read | The original unordered-task-set version of our loop | [U] snippet |
| Feser et al., lambda-squared, PLDI 2015 | Deduction through higher-order combinators turns list examples into examples for the inner function | From memory | Basis of the unconventional alternative in section 6.3 | [U] memory |

**What the literature says for our design:**
- Every enumeration-based system that segments without labels relies on one of three things: many tasks per concept, refactoring modulo equivalence before cutting, or within-task partial solutions. We have two tasks per concept, no refactoring, and no partial-solution signal.
- The recurring negative result is that a library's measured gain disappears under a reuse audit or a matched-compute baseline. I found no 2025 or 2026 paper showing autonomous segmentation beating matched generic enumeration at equal total compute in a typed enumeration setting. That absence is weak evidence; my search was short.

---

## 5. Strongest claim, strongest rival, and a falsifying prediction

**Strongest existing claim (reconstructed).** On foundry-selected composites that blind search cannot reach, a library of two acquired functions makes the composite reachable (14 of 15 with foundry stones; 13 to 15 with repaired acquisition), and acquisition is repairable by better search coverage plus a refactoring-invariant cut. So the remaining gap to autonomy is choosing what to learn.

**My preferred explanation (teacher-carried decomposition).** The decomposition is delivered by the task set. Dedicated single-mechanism tasks plus minimal-program search make the cut trivial, and for most composites any short name for the right subterm suffices. On this benchmark, removing every label will cost little, and removing the teaching tasks will cost nearly everything, because the search cannot solve the tasks from which a cut would be hard.

**Strongest rival (search-only).** There is no acquisition phenomenon. A stone is a description-length discount, and the same reach is available to generic enumeration with better pruning, deduction, or more budget at equal total compute. Supporting facts: OE alone moves 7 to 12; the Sprint 27/28 same-library control ties the learner; 8 of 15 composites are in an exhaustible class. Under this rival, a cost-matched generic arm ties the label-free learner, and "what to learn" is not a meaningful question on these worlds.

A second rival, the project's own: segmentation is the bottleneck (extraction non-invariance). Section 3.2 argues against it for R1 programs, but it may well hold for R2 or drifted programs.

**Falsifying prediction for my explanation.** Run the label-free lifetime of section 6.1 on the seven qualifying worlds, OE on, 1e6 per search, scoring the same 15 composites:
- Delta_labels = (labelled pipeline, OE on with behavioural extraction) minus (label-free, own-world teachers). I predict **at most 5 of 15**, with at least 7 of the 8 List size-7 composites retained.
- Delta_teachers = (label-free, own-world teachers) minus (label-free, yoked teachers from a sibling world). I predict **at least 8 of 15**, and the yoked arm at **2 of 15 or fewer**.
- My explanation is wrong if Delta_labels exceeds Delta_teachers, or if the yoked arm reaches 6 of 15 or more.
- The search-only rival is supported instead if a generic arm given the label-free arm's total charges on each composite qualifies within 2 of it.

---

## 6. Proposed experiments

### 6.1 Experiment A: teacher ablation with a label-free learner (recommended first)

**Question.** How much of the Beta-04 result is carried by labels, by teaching tasks, by routing, and by having any library at all?

**Arms** (one lifetime per world; the learner sees opaque ids and dev examples only, in a seeded shuffled order):

| Arm | Stones come from | Library used for each task | Purpose |
|---|---|---|---|
| A0 | Labelled pipeline as in E3-R | Constituents only | Reference |
| A1 | Every task the learner solves from scratch; every closed lambda and every cross-program anti-unifier with at least 2 uses; no kind, no rung, no readout fallback, no certifier | Whole library | Label-free acquisition |
| A2 | As A1, on the yoked world (R0 to R2 from a sibling; `generator.py:928-933`) | Whole library | Teachers removed, exposure matched |
| A3 | As A1, each entry replaced by a size- and type-matched random function (`organism.py:233-252`) | Whole library | Any-library control |
| A4 | None | None; the composite gets A1's total charges (its own search plus an equal share of A1's acquisition charges), OE on | Cost-matched generic enumeration |
| A5 | A1's stones | Oracle routing | Value of routing |

**Minimal first test.** Seven exposed production worlds, arms A0, A1, A2, A4, one seed, OE on. This is a development pilot on exposed data and licenses no claim.

**Controls and rules fixed in advance.**
- Extraction in A1 to A3 never reads anything from the evaluator side. Enforce with `worlds.AccessLog` (`tfs1/e3/worlds.py:43-77`).
- Score every R3 and R4 family of each world on test plus tribunal, not only the admitted 15, so the outcome is not conditioned on the foundry's own chain succeeding.
- Stone quality is measured by downstream use, with agreement to the sealed mechanism reported as a descriptive column only.
- Report the audit of reuse: for each qualified composite, whether the found program calls a library entry and which task that entry came from.

**Decisive observations.** Delta_labels and Delta_teachers as in section 5; A1 against A4 at matched charges; A1 against A3.

**Sample size.**
- Pilot: 15 paired families. An exact paired test needs at least 6 discordant pairs all in one direction for p below 0.05, so the pilot detects only effects of about 6 of 15 or more. That is the size I predict for Delta_teachers and not for Delta_labels.
- Confirmation: the world is the unit. With 12 fresh worlds and the per-world count of qualified R3/R4 families (18 per world) as the outcome, a signed-rank test reaches p below 0.05 when about 10 of 12 worlds move the same way. Twelve worlds is the minimum I would accept; 20 if generation cost allows.

**Compute.** Measured cost is 36 CPU-seconds per 1e6 search without OE and 80 with OE (means over 233 and 127 cached searches in `runs/e3r_production`). A world has 52 families, so one lifetime is about 0.5 to 1.2 core-hours. Pilot: 7 worlds times 4 arms, about 15 to 30 core-hours, which needs two days under the 48 core-hour rolling limit, or one day with R0 to R2 budgets cut to 3e5. Confirmation with 12 worlds and 6 arms: about 40 to 85 core-hours.

**Failure modes.**
- A1's library fills with junk from R0 tasks and from dev-consistent but wrong programs, and composites overfit the 12 dev examples. Record library size and the rate of dev-consistent programs that fail test.
- Yoked stones help by accident because sibling mechanisms come from the same grammar. That would itself be informative: it means generic short functions, not the right ones, carry the effect.
- A4's matched budget is still far below the scratch witness class, making A4 a strawman. Add the deduction baseline of section 6.3 as a second generic arm.

**Stop rule.** Stop the pilot after the four arms on seven worlds. Do not add seeds; add worlds.

**Successor for a null.**
- If A1 is at 2 of 15 or fewer with teachers present, autonomy fails before the interesting part. Diagnose by library size and junk rate, then run Experiment B before anything else.
- If A1 is close to A2, the teachers are not what matters, my explanation is wrong, and the next step is to find what the yoked library supplies.

### 6.2 Experiment B: segmentation identifiability bench (no worlds, no search)

**Question.** Given programs that contain a shared function in disguised form, which cutting rule recovers a usable stone, and how often does each rule invent one that is not there?

**Design.**
- Draw 200 mechanisms from the foundry grammar with fresh public seeds. For each, build k programs (k = 1, 2, 3, 4) that use it in different pipeline positions.
- Disguise each program with a fixed list of meaning-preserving rewrites at rate r: hoisting a monotone context across a reducer, commuting arguments, constant folding and unfolding, inlining into a readout, and neutral junk of the kind seen in the 200,000-charge probe.
- Rules compared: first closed lambda (frozen rule); all closed lambdas; syntactic anti-unification (`compress.propose`); anti-unification after normalizing with a small mechanism-blind rewrite set (the babble idea); behavioural clustering, which groups candidate functions by their value signature on a fixed probe set and promotes a cluster seen in at least 2 programs.
- Score: a stone is usable if substituting it shortens a held-out program that uses the mechanism. Agreement with the planted term is reported but is not the criterion.

**Controls.** A shuffled corpus in which no two programs share a mechanism gives the false-discovery rate. A size-matched random function gives the usability floor.

**Decisive observation.** Recall of a usable stone at a false-discovery rate of 10% or less, at k = 2 (our worlds have two teaching tasks per mechanism) and at realistic disguise rates. If no rule exceeds 50% recall at k = 2, label-free segmentation needs more tasks per concept than the worlds provide, and the world generator, not the learner, is the thing to change.

**Sample size.** 200 mechanisms per cell gives a 95% interval of about plus or minus 7 points on a recall near 50%.

**Compute.** Under 1 core-hour. No world is touched.

**Failure modes.** The rewrite list is author-chosen, so a rule can be tuned to it. Freeze the rules before generating the corpus and hold out two rewrite types that no rule was designed around.

**Stop rule.** One pass. **Successor for a null:** if every rule fails at k = 2 but passes at k = 4, rerun Experiment A on worlds generated with four teaching tasks per mechanism and treat tasks-per-concept as the main independent variable.

### 6.3 Unconventional alternative: decompose by deduction, not by experience

**Idea.** The learner poses its own teaching tasks from a hard task. For a list task whose outputs are elementwise images of the inputs, the pairs (input element, output element) are a complete example set for an unknown scalar function; a filter-shaped task gives membership examples for an unknown predicate; a fold gives accumulator traces. Each derived scalar task is searched in the much smaller space of scalar functions. Solutions are stored as stones. No teaching task, no curriculum, and no label is involved.

**Why it is testable here.** Ten of the 15 admitted composites have `map_of_filter`, `filter_of_map` or `scan_of_map` skeletons. [V from skeleton counts]

**Test.** Run on the R3 and R4 families of the yoked worlds, where experience-based acquisition is predicted to fail, against arm A4 at equal total charges. Decisive observation: qualified composites on yoked worlds at 6 of 15 or more.

**What it would mean.** If it works, most of what Beta-04 called acquisition is available without any developmental history on this world class, and a developmental claim needs worlds where deduction through the combinators does not expose the parts. If it fails, the composites are not shallowly decomposable and the case for learned stones is stronger.

**Honest limit.** The inverse semantics of the combinators is author-supplied structure. It is mechanism-blind, like OE pruning, but it should be listed as supplied.

### 6.4 Ranked recommendation
1. **Experiment A pilot**, preceded by Experiment B as a one-hour gate that chooses the cutting rule for arm A1. It is the cheapest test that separates labels, teachers, routing and library possession, and it uses the yoked worlds that already exist but were never run.
2. **Deduction baseline (6.3)** as a required comparator in A, so that "matched generic enumeration" is not a strawman.
3. **Experiment A confirmation on fresh worlds**, with the world as the unit, only if the pilot shows A1 above A2 and above A4.
4. **Do not generalize X-ABS.** Replace agreement with the sealed mechanism by downstream utility as the stone criterion, and use rewrite-normalized or behavioural cutting if Experiment B supports it.

### 6.5 Most important uncertainty
Whether a label-free lifetime over a whole world yields a small, clean library. My 49-of-49 count is on minimal R1 programs of needed mechanisms. I have no data on what R0 and R2 solutions, or dev-consistent but wrong programs, add to the library, nor on how many spurious composites a 12-entry library produces on 12 dev examples. If the junk rate is high, Delta_labels will be larger than I predict and the routing supply (arm A5) becomes the main story.

---

## 7. For Astra 6.3 and Gemini Neon

### 7.1 Sharpest open questions for a causal acquisition-versus-use design (Astra)
1. **What is the intervention on acquisition?** In Beta-04 "acquired" and "given" stones differ in source and in form at once. A clean design holds the stone's behaviour fixed and varies only its provenance (own experience, sibling world, deduction, author), then holds provenance fixed and varies form (the ruler's cut against an equivalent alternative cut such as `(lam x (mul x x))` plus an outer `add 2`).
2. **Is use sensitive to the cut or only to having a short name?** Section 3.3 predicts 8 of 15 composites are insensitive to anything but size. Design the use measurement on the 5 to 7 composites where selection can matter, or on new worlds with larger witness classes.
3. **What is the right counterfactual for "acquired"?** Candidates: random function of matched size and type, sibling-world stone, behaviourally equivalent re-spelling, and no stone at matched total charges. Each answers a different question; all four are cheap.
4. **Can acquisition be scored without the sealed mechanism?** Agreement with the sealed term penalizes valid alternative cuts. A utility score (reach on held-out composites per unit search) avoids that but couples acquisition to use. Is there a score that is neither?
5. **Where does the verifier enter the causal path?** Retry after a test rejection is selection on the outcome. Two units per cell used it. A design should include a no-verifier-in-the-loop arm and report how many stones are dev-consistent but wrong.
6. **Is the unit the family, the mechanism or the world?** Families in a world share stones, so their outcomes are dependent. I recommend the world.

### 7.2 Sharpest open questions for alternative developmental mechanisms against matched generic enumeration (Neon)
1. **What is "matched"?** Equal per-task charges favours the library arm, which also spent charges acquiring. Equal total charges per composite, including a share of acquisition, is the fair match. Pruning table construction is on a separate ledger (`enum.py:49-53`) and must be counted.
2. **Which generic baselines are strong enough?** At minimum: OE enumeration at matched total charges; within-task partial-solution guidance (Probe style); promotion of subprograms of near misses (oriented-metrics style); deduction through combinators (section 6.3). If any of these ties a developmental mechanism, the developmental claim is not supported on this world class.
3. **Does any mechanism change the search procedure rather than the vocabulary?** A library changes what is short. Nothing in Beta-04 or Sprint 27/28 changes how the learner searches as a result of experience, and the three learned-choice attempts in Sprint 27/28 lost to trivial rules.
4. **Prospective against retrospective storage.** The 2026 human study says people store what they expect to need. Is there any signal available to a learner on these worlds, before the composite is seen, that predicts which stone will be needed? If not, "choosing what to learn" reduces to storing everything and paying the bloat cost, which section 3.3 prices at about 4 of 15 for 12 entries.
5. **Does the prior Beta-03 saturation finding recur?** Inherited competence consumed the next generation's opportunities there (`beta03/BETA03_48H_CLOSE_SYNTHESIS.md:23,34,117`; `beta02/R8_REPORT_AND_BETA02_CLOSE.md:40,72-76`). Any developmental mechanism should be tested for substitution against enablement.

### 7.3 What I could not verify
- The contents of the sealed worlds, by rule. All statements about mechanisms come from generator code and from fields already copied into result files.
- Whether the yoked arm-view files are intact and usable; I saw only the manifest keys `arm_world_yoked`, `yoked_counts`, `yoked_sha256`.
- DreamCoder's ablation magnitudes, Dechter 2013, ExeDec's own numbers, and the lambda-squared method (snippet or memory).
- The experimental sections of the oriented-metrics paper and the tail of the Probe and prospective-compression pages.
- Whether OE_EXTRA was chosen with the pilot's threshold ambiguity in view.
- Any behaviour of the organism beyond one smoke and one unfinished probe.
- I did not read `beta04/atlas/`, `ops/campaigns/C-015/`, `engine/v2b/`, the PHASE3 interface or the W08 close report beyond grep hits, nor the Sprint 28 code. My Sprint 28 statements rest on its receipts and packet.

### 7.4 Where I most expect to be wrong
- **Delta_labels.** A whole-world label-free library may be much dirtier than the R1 sample suggests (section 6.5).
- **The size-class model.** It ignores OE, assumes uniform order, and already missed two solved size-9 families. Its direction is probably right; its numbers are rough.
- **The yoked prediction.** Sibling mechanisms come from the same small grammar (bodies of size 4 to 7 over nine operators), so a sibling stone may be a near-miss that helps. I predict 2 of 15 or fewer; 4 would not surprise me.
- **Sprint 27/28 transfer.** That substrate has five base schemas and a hand-built candidate generator. Its "possession, not choice" pattern may be a small-library effect that does not carry over.

### 7.5 Repository facts a browser-only model must be given inline
1. **The pipeline per composite family F:** read F's constituent mechanisms from the sealed world; for each, enumerate programs by size (hash order within a size) on that mechanism's first R1 task until the first program matching all 12 dev examples; judge it on test and tribunal and move to the next R1 task if rejected; cut out the first closed lambda of the sealed kind, else abstract a readout `(op xs)`; build a library of exactly F's stones; enumerate on F with that library; judge the first dev-consistent program. Budget 1e6 candidates per search, maximum size 12.
2. **World composition:** 5 mechanisms per world (2 f: Int to Int, 1 p: Int to Bool, 2 s: fold step), bodies of size 4 to 7 from a small arithmetic grammar; 52 families: 6 R0 (no mechanism), 10 R1 (two per mechanism, one mechanism in one slot), 10 R2, 12 R3 (two mechanisms), 6 R4 (unseen pair, shifted test inputs), 8 R5. 12 dev and 40 test examples, plus a tribunal set (8 random examples in the generator config; I did not check for additions).
3. **R1 templates:** `map f xs`, `reduce(map f xs)`, `f(reduce xs)`, `filter p xs`, `reduce(filter p xs)`, `foldl s c xs`, `scanl s c xs`. The readout fallback inverts the third.
4. **The table in section 3.1**, including fallback-off rows and the fact that the OE scratch control has 3 of 15 not run.
5. **Section 3.2's count** (49 of 49 single-candidate; 44 of 49 label-free equal) and the worked X-ABS example.
6. **Section 3.3's table** of witness sizes, brackets and reach probabilities, plus the size-class totals: Int cumulative through size 7 is 627,412 with no library and 6,007,202 through size 8.
7. **Selection facts:** 15 admitted R3/R4 families from 7 of 12 worlds; kind pairings fp and fs only (11 and 4); 13 of 15 List output; seeds only re-key order.
8. **The yoked world definition** (R0 to R2 from a sibling world with independently drawn mechanisms, R3 to R5 from the target) and that it was generated but never run.
9. **The organism's state:** label-free loop exists with random-library, shuffled-history and random-archive controls; evidence is one smoke with empty libraries and one unfinished probe.
10. **Sprint 27/28 facts in section 3.5**, especially the same-library control tie, the selection costs (352 / 10,806 / 16,607 operations), identical held-out cost across orders, and the Sprint 28 re-attribution of the Sprint 27 meta-policy result to a simple rule.
11. **Costs:** 36 CPU-seconds per 1e6 search without OE, 80 with; envelope 16 core-hours per item and 48 per rolling 24 hours.

---

UTC end: 2026-12-15T21:39:05Z
