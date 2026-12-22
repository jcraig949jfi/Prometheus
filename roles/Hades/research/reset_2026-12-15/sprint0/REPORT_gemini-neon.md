document:
Independent Engineering Audit: Compact Failure-Boundary Memory and Continual-Learning Liability in Hades / CHIASMA (Sprint 0)
1. Identity Line
Model: Gemini (exact runtime version string unavailable in context; seat designation: Gemini Neon) | Research mode: Independent literature verification, design audit, and mechanistic modeling | Run timestamp: 2026-12-22T20:15:00Z
2. Answer to the Question
Current CHIASMA evidence does not establish that a compact memory of failure boundaries prevents recurring errors under a binding storage budget, and it does not test real environmental concept drift. The dev-6 advantage of O0F over raw storage (SRF) and whole-space random masks (SXF) is confounded by a 128-byte unused implication table that starves SRF to 3–6 global entries, unbilled eviction-queue metadata, and a counterfeit whose weld-blocking probability is 514x to 129,456x lower than an in-support counterfeit. Because PW-D holds every target's ground-truth rule stationary across phases A–F and alters only a single feature correlation, stored negative boundaries never become obsolete—masking the central failure mode of non-stationary environments. Under a shift-and-return workload (strict regime A, permissive regime B, then A again) with a fixed byte budget and fixed eviction policy, persistent failure shadows block valid generalizations in B, induce positive-cell proliferation, and—under CHIASMA's shared global cap—threaten collateral eviction of intact stationary targets without guaranteeing relearning savings on return. Before burning fresh confirmatory seeds on the draft ⁠PREREG_D⁠ protocol, Sprint 1 should audit and repair the byte ruler, run hard-counterfeit and projection-only controls across 20 fresh seeds, and enforce a shift-and-return liability gate.
3. Literature
The Sprint 0 engineering question sits at the intersection of four bodies of work: bounded-memory version spaces, conflict-clause deletion in SAT solvers, concept-drift adaptation with replay buffers, and continual-learning plasticity versus reversible forgetting. The table below distinguishes primary papers whose full text was opened and read from works verified only through indexed abstracts or search excerpts, and explicitly flags unverified leads.
Source & Identifier
Inspection Depth
Key Finding Relevant to CHIASMA
Limitations & Assumption Gaps vs. CHIASMA
Wu (2026), arXiv:2603.21736v3 (1 Nov 2026)
Full text opened & read
Proves a physical storage-read tradeoff for monotone-conjunction version spaces storing N exclusions: compressing boundary storage forces higher read/update work, while 1-read tables require exponential (2^{N-1}) update cost; cites classical exponential boundary blowup (Haussler, 1988) and notes boundary size is not a representation-independent storage lower bound (Hirsh, Mishra, & Pitt, 2004).
Assumes realizable, stationary monotone concepts and formal bit-read models rather than non-stationary drift or Re-Pair grammar overhead, yet directly explains why O0F and SPFF purchase byte savings with 2x–40x compute ops.
Krüger, Lorenz, & Wörz (2022), PLOS ONE, DOI 10.1371/journal.pone.0272967
Full text opened & read
Across >265,000 hard Boolean formulas (Glucose 4.1, MiniSAT, Oh deletion), retaining subsets of valid learned conflict clauses degraded performance in 63% of satisfiable and 27% of unsatisfiable instances, inducing heavy-tailed Weibull runtimes; time-independent conflict counts degraded equally, showing forgetting helps beyond raw lookup speed.
Static SAT formulas where every learned clause remains logically sound forever—making the negative result even sharper for CHIASMA, where retained negative masks can become logically false after drift.
Cai, Zhang, Shi, Tao, & Xu (2026), arXiv:2602.20829v2 (25 Feb 2026), DOI 10.48550/arXiv.2602.20829
Full text PDF opened & read
Replaces LBD with an LBD-free two-stage clause manager (Stage 1: dynamic usage filtering from propagation/conflict analysis; Stage 2: clause-length tie-breaking); cuts kissat PAR-2 by ~40% on arithmetic circuits and 4.7% on SC22, nearly doubling MiniSat solved count (3.88x average speedup on solved instances).
Stationary CNF search; demonstrates that FIFO eviction (used by CHIASMA's SRF and O0F) is a weak baseline compared to usage-decayed eviction for negative constraints.
Audemard & Simon (2009), IJCAI-09, https://ijcai.org/proceedings/2009/0074.pdf, DBLP conf/ijcai/AudemardS09
Full text PDF opened & read
Aggressive deletion of learned clauses scored by Literal Block Distance (LBD) solved 82/200 SAT-Race 2006 instances vs. 70/200 for standard MiniSat activity deletion and sustained high propagation rates; aggressive activity-only deletion dropped essential UNSAT clauses (33 vs. 37 UNSAT solved).
Stationary Boolean formulas; confirms that retaining negative constraints requires separating active structural constraints from transient noise.
Korycki & Krawczyk (2021), CVPRW, arXiv:2104.11861, DOI 10.48550/arXiv.2104.11861
Full text HTML opened & read
Compares FIFO, reservoir/threshold sampling (τ), and centroid-driven buffers under concept drift: FIFO causes catastrophic forgetting, conservative low-τ buffers impede adaptation by retaining obsolete labels, and naive centroid buffers preserve stale subconcepts unless reactive invalidation removes outdated clusters.
Continuous visual classification rather than exact Boolean conjunctions, but the mechanism—stale memory opposing adaptation—transfers directly to CHIASMA's weld test.
Cho, Moon, Chunara, Cho, & Cha (2026), ICLR 2026, arXiv:2502.07274v5 (18 Feb 2026)
Full text PDF opened & read
Under sufficient exemplar memory (20%–80% retention), naive replay matches complex SOTA continual-learning methods at 4–5x lower GPU cost than expansion methods, and the bottleneck shifts from forgetting (stability) to loss of plasticity caused by anchoring to past tasks; ranking-based parameter reset restores plasticity.
Assumes abundant storage and GPU-bound neural training (opposite CHIASMA's 650–700B cap), yet shows that strong retention of past constraints generates plasticity drag when tasks change.
Dohare et al. (2024), Nature 632(8026):768–774, DOI 10.1038/s41586-024-07711-7 (arXiv:2306.13812)
Indexed excerpts & abstract only
Demonstrates monotonic loss of plasticity across 2,000+ sequential tasks in deep continual learning; uses retraining from scratch as the control separating plasticity loss from forgetting, and shows continual re-initialization of low-utility units restores plasticity.
Gradient-based neural networks rather than symbolic rule sets; supplies the essential experimental control (fresh-start/reset reference) needed to measure post-shift relearning cost in CHIASMA.
Ashrafee, Kozal, Wozniak, & Krawczyk (2025/2026), TMLR 2026 / arXiv:2507.02310v2 (12 Feb 2026), DOI 10.48550/arXiv.2507.02310
Indexed excerpts & abstract only (HTML fetch unavailable)
Shows that standard replay buffers induce gradient misalignment between stale buffer samples and newly drifted examples when recurring classes shift; proposes Adaptive Memory Realignment (AMR) to selectively purge outdated entries upon drift detection.
Neural rehearsal rather than Boolean veto masks; directly mirrors how obsolete CHIASMA negative shadows fight incoming positives after concept drift.
Zhou (2026), NeurIPS 2026 TTCL Workshop, arXiv:2610.22381v1 (2 Oct 2026), DOI 10.48550/arXiv.2610.22381
Indexed excerpts & abstract only (HTML fetch unavailable)
Reports binding-specific relearning savings after partial forgetting (~18% fewer optimizer updates in a secondary descriptive conversion) and shows that coarse checkpoint grids miss the true forgetting trough (placing it at k = 250 instead of k ≈ 75–125).
Language-model test-time continual learning; provides a direct instrumentation warning against CHIASMA's coarse 100-observation checkpointing after regime shifts.
Hung et al. (2026), arXiv:2612.18964 (Forgetting in Continual Kernel Ridge Regression with a Fixed Coreset)
Indexed excerpt only (HTML fetch unavailable; co-author list UNVERIFIED)
Proves geometric convergence under cyclic task revisiting with a fixed coreset and notes that approximation errors stay bounded rather than accumulating only because each step partly erases prior steps—highlighting that controlled forgetting can stabilize cyclic learning.
Continuous kernel ridge regression; reinforces that irreversible retention in cyclic environments can accumulate error unless forgetting clears stale constraints.
Gama, Žliobaitė, Bifet, Pechenizkiy, & Bouchachia (2014), ACM Comput. Surv. 46(4):44, DOI 10.1145/2523813
Indexed excerpts & secondary summary only
Formalizes real concept drift (P(y \mid x) change) versus virtual/covariate drift (P(x) change) and blind versus informed forgetting; secondary review notes observe that keeping dormant models for recurring concepts is listed as a design option without an empirical comparison demonstrating gains.
Survey without new benchmarks; immediately clarifies that PW-D implements virtual covariate shift (P(x) changes while P(y \mid x) stays invariant).
Larsson & Moffat (1999/2000), DCC 1999 DOI 10.1109/DCC.1999.755679; Proc. IEEE 88(11):1722–1732, DOI 10.1109/5.892708; arXiv:1704.08558v1; PSC 2020 (psc20repair.pdf)
Indexed excerpts only
Original Re-Pair runs in expected linear time using 5n + 4\sigma^2 + 4\sigma' + \sqrt{n} words of working space for frequency tables and queues; space-efficient variants still require substantial auxiliary indexing and runtime work.
Exposes that CHIASMA's byte ruler bills only serialized grammar output (3 bytes/rule) while ignoring working-space tables and SPFF's 40x CPU overhead.
Raz (2016/2018/2019), FOCS 2016 DOI 10.1109/FOCS.2016.36; J. ACM 66(1):1–18, DOI 10.1145/3186563 (arXiv:1602.05161); NeurIPS 2020 bounded-memory/SQ equivalence
Indexed excerpts & abstract only
Establishes quadratic-memory vs. exponential-sample lower bounds for streaming parity learning, and links bounded-memory learnability to statistical-query (SQ) learnability in a specific parameter regime.
Parity faces a quadratic space barrier absent from CHIASMA's conjunctive rules; CHIASMA's actual constraint is the storage-read/update tradeoff characterized by Wu (2026).
Compton & Jansen (1988/1990); Compton & Kang (2021); arXiv:2402.10224v1 (Ripple-Down Rules)
Indexed excerpts only (1988/1990 DOIs UNVERIFIED)
Incremental exception trees retain "cornerstone cases" to prevent new rule edits from breaking past classifications, and clean-up routines prune non-firing attributes—analogous to CHIASMA's projected negatives, but designed for monotonic expert maintenance.
Relies on human experts and assumes past cornerstone cases stay valid; when domain rules invert, unpruned cornerstone cases block legitimate updates.
Oh (2015), SAT 2015 (Between SAT and UNSAT); Zhu et al. (2025), arXiv:2503.18511; Wozniak et al. (2026), arXiv:2603.14484
Indexed excerpts / DBLP record only (Zhu co-authors & arXiv:2603.14484 UNVERIFIED)
Oh (2015) shows learned-clause retention aids UNSAT refutation far more than SAT search; Zhu et al. (2025) prove continual learning without forgetting is infeasible when sequential tasks lack a common minimizer; Wozniak et al. (2026) examines unlearning-based sliding windows for continual learning under drift.
Reinforces the core asymmetry: negative-boundary retention aids refutation in stationary domains (UNSAT-like), but turns counterproductive when optimal rules shift across regimes without a shared minimizer.

Two cross-cutting lessons follow from this literature. First, even in strictly stationary Boolean domains, keeping valid negative constraints (learned clauses) degrades performance on a majority of satisfiable instances unless paired with aggressive, usage-aware eviction. Second, in continual learning under real concept drift, static memory buffers—whether FIFO or conservative—fail because obsolete exclusions actively oppose adaptation to the new ground truth. CHIASMA's O0F currently pairs stationary-world projection with blind FIFO eviction and tests it only on virtual covariate shift. [1]
4. Strongest Claim, Strongest Rival Explanation, and Falsifying Quantitative Prediction
Strongest Existing Claim (D2)
Under a binding total byte budget (650–700 bytes, where Re-Pair-factored positive memory P consumes ~580 bytes and leaves roughly 70–120 bytes for failure memory N), CHIASMA's projected maximal shadow (O0F) extracts compact, structurally meaningful exclusion boundaries that prevent recurring over-generalization across the phase C–D–E transition. In dev-6 on PW-D (10 development seeds), O0F beat raw negative storage (SRF) on 9/10 seeds at both 650B (median ⁠err_CDE⁠ 6,809 vs. 7,847) and 700B (5,266 vs. 7,560), and beat the bit-count-matched counterfeit (SXF) on 9/10 seeds at 650B (6,809 vs. 8,023) and 8/10 seeds at 700B (5,266 vs. 8,025). Taken at face value, this suggests maximal projected boundaries preserve substantially more actionable exclusion signal per byte than raw failures or meaningless masks of identical bit count.
Strongest Rival Explanation (Byte-Packing + Inert-Counterfeit Artifact Under Stationary Truth)
The dev-6 signal is not evidence that maximal failure boundaries prevent recurring errors under environmental change; rather, it is the compound artifact of three design distortions. First, every non-consolidating arm carries an unused 128-byte implication table that shrinks residual N capacity at 650–700B to ~70–120B across 57 active targets. At ~19 bytes per raw negative, SRF fits only 3–6 negatives globally (~0.06–0.11 per target), guaranteeing near-instant FIFO washout; intersecting negatives with the 6–8 bit positive support cuts entry size to ~7 bytes (~2.7x smaller), fitting 10–17 entries (~0.42–0.71 per ⁠ydep⁠ target). Nothing in dev-6 separates this simple bit-width projection from maximal-antichain structure.
Second, ⁠SXF⁠ is combinatorially degenerate. Because ⁠SXF⁠ samples its ￼ random bits uniformly from all ￼ primitives rather than from the target's positive support ￼, the exact probability ￼ that a candidate weld ￼ of size ￼ is a subset of a random mask falls between ￼ and 4.17 \times 10^{-4}—which is 514x to 129,456x lower than a random mask drawn inside the target's support. As a result, ⁠SXF⁠ almost never refuses a weld and behaves like ⁠S0F⁠ (no failure memory) carrying a byte tax (dev-6 medians at 650B/700B: ⁠SXF⁠ 8,023 / 8,025 vs. ⁠S0F⁠ 8,343 / 8,343).
Third, PW-D keeps every target's ground-truth function ￼ invariant across all 7,500 observations, so stored negatives never become stale, while ⁠err_CDE⁠ appends 192 critical boundary probes (⁠4 x 48⁠ core targets, rising with new targets) on top of 300 random objects per checkpoint. Compounded by eight iterative development rounds on the same 10 seeds (⁠910001–910010⁠)—with O0F vs. SXF at 700B sitting right on the 8/10 boundary—the observed dev-6 margin is plausibly explained without invoking maximal failure-boundary semantics.
Falsifying Quantitative Prediction
Commit to the following falsification test on 20 fresh evaluation seeds in PW-D after removing the unused 128-byte implication table, billing 2 bytes per negative entry for eviction-queue state, and holding free-for-N budgets at 70B and 120B (equivalent to caps ~522B and ~572B):
￼ Prediction under the rival explanation: O0F will fail to beat ⁠PRAW_DEDUP⁠ (support-projected negatives with exact deduplication only, no maximal subsumption) on ≥15/20 seeds (achieving <5% median ⁠err_CDE⁠ reduction), or O0F will fail to beat an in-support counterfeit ⁠SXF_SUP⁠ (matched bit-count masks sampled uniformly from the target's current support ￼) by ≥15% median ⁠err_CDE⁠ in the decoy-heavy ratio ⁠R13⁠ (6:18) where random weld refusals penalize ⁠decoy⁠ generalization.
￼ Quantitative falsification criterion: If O0F achieves strictly lower ⁠err_CDE⁠ than both ⁠PRAW_DEDUP⁠ and ⁠SXF_SUP⁠ on ≥15/20 fresh seeds (one-sided sign-test α = 0.0207) and reduces median ⁠err_CDE⁠ by ≥15% against both baselines at both 70B and 120B free-N budgets across both ⁠R31⁠ (18:6) and ⁠R13⁠ (6:18), then our rival explanation is falsified and maximal failure-boundary structure is empirically confirmed in stationary worlds.
5. Audit of the Design
Leakage, Hidden Costs, and Byte-Ruler Distortions
Three forms of leakage weaken the current Sprint 0 design. First, tuning PW-D's target loads (12:4, 8:8, 4:12), the exact deciding caps (650B and 700B), and the arm roster over eight dev rounds on seeds ⁠910001–910010⁠ introduces severe forking-path bias; notably, O0F's win rate over O0 drops to 5/10 at cap 800B, and O0F vs. SXF drops to 5/10 at cap 600B. Second, O0F leaks positive-memory feature selection into N by intersecting every negative with ￼, collapsing 32 primitives to ~7 relevant bits while ⁠SXF⁠ is forced to sample across all 32 bits. Third, every non-INVALID observation supplies noise-free truth labels for all 57 active targets simultaneously, while probe scoring over-weights the critical exception region (⁠core_j & u & v & ~f_j⁠) by adding 4 targeted probes per core target on top of 300 random objects every 100 steps.
The byte ruler introduces five concrete accounting distortions that bias comparisons in O0F's favor: the unused 128-byte implication table consumes 19.7% of a 650B cap and starves SRF; eviction-order queues, cell birth times, grammar caches, and Re-Pair working tables (classically ￼ words) are unbilled; ⁠bytes_peak⁠ is sampled only at 100-step checkpoints rather than every step, allowing transient cap breaches; ⁠SRF⁠ evicts by observation arrival age whereas ⁠O0F⁠ refreshes a boundary's queue age whenever a newer projection subsumes an older one (an implicit LRU advantage); and compute is unmatched (O0F uses ~2x the ops of SRF, and SPFF ~40x the CPU of O0F—directly reflecting Wu's (2026) storage-read/update tradeoff). The compound figure below visualizes both the byte-capacity squeeze under honest queue billing and the combinatorial collapse of ⁠SXF⁠. [1]
Hard-Coded Structure, Weak Baselines, and Transfer From Sprint 29
Evaluated against Prometheus's central mandate—whether computational mechanisms can be grown rather than hand-designed—CHIASMA currently contains zero grown mechanisms. Re-Pair factoring, support projection, maximal-antichain subsumption, intersection welding, total FP retraction, and global FIFO-then-lowest-support eviction are all hand-written in Python. Inside the learner, inherited knowledge consists strictly of static bitmasks (positive cells P and negative vetoes N). How that inherited knowledge reshapes the next attainable computation is starkly asymmetric: in stationary PW-D, inherited negative vetoes safely carve away invalid generalizations, whereas under real concept drift, those same static vetoes constrain the next attainable computation by locking out valid generalizations until external FIFO traffic happens to evict them.
Baselines are similarly skewed. Claim D1 (⁠O0F⁠ vs. ⁠O0⁠) is nearly arithmetic: flat P (~743B) exceeds the 650–700B caps and forces 3,097–5,945 positive-cell evictions versus 0–1 for O0F, making D1 a lossless-compression sanity check rather than a research result. Global FIFO is also the weakest eviction baseline for raw negative stores.
Treating the Sprint 29 schema-library result (⁠comp_sprint29_abstraction/s29_p6_chronological_utility.py⁠) as a transfer question highlights an important mechanistic boundary. In Sprint 29, use-based eviction policies (frequency, LRU, measured reuse, dependency-aware) matched store-all in the stationary regime (~161,616–161,685 ops at ~35% memory, 5,240–5,403 bytes vs. 14,385 bytes) while paying ~1.8x search cost after previously dormant families surged (329,541–335,120 vs. 186,742 ops); FIFO paid a 30% stationary penalty (210,708 ops) and slightly lower shift penalty (305,906 ops). That result does not transfer symmetrically to CHIASMA's failure memory N. Positive schemas in Sprint 29 are additive accelerators: evicting a dormant schema is free until its regime returns and only incurs extra search ops—it never actively blocks learning a new rule. Negative boundaries in CHIASMA are inhibitory vetoes: evicting a dormant boundary during regime B is free until A returns, whereas retaining an outdated boundary during B actively vetoes valid generalizations, bloats P, and forces collateral ⁠pevict⁠ of unrelated rules. Sprint 29 therefore establishes the cost of forgetting additive dormant knowledge, leaving untested the dual liability of retaining inhibitory knowledge across an ⁠A -> B -> A⁠ shift and return.
Unit of Replication and Exact Attribution (Who Supplies What?)
The true unit of replication is a single world seed, because each seed redraws the hidden cores, ￼ literals, and all targets, whereas all 7,500 observations and 30 checkpoints inside a seed are serially dependent. At N = 10 seeds, the ≥8/10 paired sign test carries a one-sided false-positive rate of α = 0.0547 (above 0.05) and only 67.8% power when the true win probability is p = 0.80.
Actor
Exactly What It Supplies in CHIASMA Sprint 0
What It Does Not Supply
Environment (world_d.py)
32-bit observation stream; seed-drawn 4-literal cores, f_j, pairs (u,v), and 57+6 target rules; phase schedule A–F altering only P(f_j = 1 \mid \text{core}_j); noise-free simultaneous labels for all active targets (except INVALID masking).
Real concept drift (P(y \mid x) change), reversible regime shifts, label noise, sparse/delayed feedback, or phase boundary cues.
Author (Human Engineer)
Conjunctive cell schema; weld-by-intersection and full-retraction-on-FP update rules; Re-Pair grammar compressor (threshold ≥4); support-projection and maximal-antichain operators; global FIFO-N then lowest-support-P eviction rule; byte-ruler tariffs (including the 128B dead table); cap grid (650/700B); critical-probe weighting.
Automated discovery, evolution, or adaptation of any of these computational mechanisms.
Learner (organisms.py, arms.py)
Runtime accumulation of positive cells P and negative masks N from observations; deterministic execution of the author's weld, retract, and evict rules; binary target predictions.
Feature representation invention, eviction-policy adaptation, compression discovery, or drift detection/unlearning.
Search Procedure
Inside the organism: greedy support-ordered scan over a target's cells during welding and greedy most-frequent-bigram selection inside Re-Pair. Outside the organism: manual human iteration across 8 dev rounds on seeds 910001–910010.
Autonomous search over mechanisms, eviction heuristics, or hypothesis-language extensions.
Verifier / Harness (runner.py, verdict_d.py)
Deterministic integer-only execution; fixed probe scoring every 100 steps (err_CDE); invariant checks (I1 uncapped equivalence, I2 checkpoint bytes_peak <= cap); hash-derived seed freezing; deterministic paired sign-test adjudication.
Step-wise peak-memory enforcement, matched-compute budgets, or model-based scoring (which must remain strictly excluded).

6. Experiments
Both experiments below use strictly deterministic, code-verifiable adjudication rules (never model-based scoring) and upgrade sample size from N = 10 to N = 20 fresh seeds (threshold ≥15/20). The power curves below show why N = 20 is the minimum justified sample size: it lowers one-sided α from 0.0547 to 0.0207 while raising power at p = 0.80 from 67.8% to 80.4% (and 93.3% at p = 0.85).
Experiment 1: Deconfounded Stationary Attribution and Honest Byte-Ruler Audit (⁠PW-D-Audit⁠)
This experiment tests whether O0F's dev-6 advantage survives once the byte ruler is repaired, bit-width projection is decoupled from maximal-antichain structure, whole-space ⁠SXF⁠ is replaced by matched in-support counterfeits, and ⁠ydep:decoy⁠ ratio reversal (⁠R31⁠ vs. ⁠R13⁠) is enforced.
Minimal first test. Before generating fresh evaluation seeds, run a 5-seed accounting and invariant gate on dev seeds ⁠910001–910005⁠. Remove the unused 128-byte implication table from all non-consolidating arms; bill 2 bytes per stored negative entry for the eviction-order queue and 2 bytes per positive cell for birth timestamps; instrument step-wise ⁠bytes_peak_step⁠ after every observation rather than every 100 steps; verify ⁠I1⁠ uncapped equivalence (⁠O0F == O0⁠ on 5/5 seeds) and ⁠I2_strict⁠ (⁠bytes_peak_step <= cap⁠ on every step). Calibrate two deciding caps matching dev-6's free-for-N budgets of 70B and 120B (roughly 522B and 572B total without the 128B table), plus a 220B-free diagnostic cap.
Controls. All arms share the identical learner, Re-Pair factored P, and fixed eviction rule (except ⁠SRF_LRU⁠ and ⁠O0⁠), evaluated across both ⁠R31⁠ (18 ⁠ydep⁠ : 6 ⁠decoy⁠) and ⁠R13⁠ (6 ⁠ydep⁠ : 18 ⁠decoy⁠), reporting random-probe error (⁠err_CDE_rand⁠, 500 random objects/checkpoint) separately from critical-probe error (⁠err_CDE_crit⁠), alongside logged compute ops:
Arm
Failure Memory N Mechanism
Confound Isolated
O0F
Projected maximal shadow onto U_t, oldest-first eviction
Candidate mechanism under test
PRAW_DEDUP
Support projection onto U_t with exact-duplicate suppression only (no subset subsumption)
Separates ~2.7x projection byte-packing from maximal-antichain structure
SXF_SUP
Hard counterfeit 1: matched bit-count masks sampled uniformly inside target support U_t
Eliminates the 514x–129,456x whole-space combinatorial degeneracy of SXF
SXF_SWAP
Hard counterfeit 2: another target's real projected maximal boundary remapped onto U_t
Preserves real antichain cardinality/correlation while destroying target-specific meaning
SRF_LRU
Raw 32-bit negatives with recency refresh on duplicate/near-match
Neutralizes O0F's implicit queue-refresh advantage on mask replacement
SRF / S0F
Legacy raw FIFO / no failure memory
Sprint 0 baseline anchors
O0
Flat positive memory P + projected maximal shadow
Reported strictly as an instrument check (D1), never as a scientific claim

Decisive observation, sample size, and compute. O0F passes only if it achieves strictly lower ⁠err_CDE_rand⁠ than ⁠PRAW_DEDUP⁠, ⁠SXF_SUP⁠, ⁠SXF_SWAP⁠, and ⁠SRF_LRU⁠ on ≥15/20 fresh hash-derived seeds at both deciding caps (70B and 120B free) in both ⁠R31⁠ and ⁠R13⁠, with ≥15% median error reduction on ⁠err_CDE_rand⁠ (not merely ⁠err_CDE_crit⁠). Using N = 20 fresh seeds per ratio yields α = 0.0207 and 80.4% power at p = 0.80. Total workload is 7 active arms × 2 deciding caps × 2 ratios × 20 seeds (560 runs) plus 80 diagnostic runs (220B cap) and 40 ⁠O0⁠/uncapped checks = 680 runs. Scaling from the packet's 240 runs ≈ 5 CPU core-hours (~1.25 core-min/run), total compute is ~14–16 CPU core-hours (<1 wall-hour on a 16-core machine).
Failure modes, stop rule, and successor for a null. Three failure modes require monitoring: queue billing shrinking 70B free capacity below ~6 projected masks (caught in the 5-seed first test and buffered by the 120B/220B caps); O0F winning only on ⁠err_CDE_crit⁠ while tying on ⁠err_CDE_rand⁠ (exposed by separated probe scoring); and step-wise ⁠I2_strict⁠ revealing transient mid-window cap spikes. Under a deterministic stop rule, if O0F fails ≥15/20 against either ⁠PRAW_DEDUP⁠ or ⁠SXF_SUP⁠ in either ⁠R31⁠ or ⁠R13⁠ at the deciding caps, halt claims of maximal-boundary superiority and record D2 as unconfirmed. If O0F ties ⁠PRAW_DEDUP⁠ while both beat ⁠SRF_LRU⁠, the gain is pure support-scoped encoding—drop subsumption maintenance (cutting ops roughly in half) and study positive-guided compression. If O0F loses to or ties ⁠SXF_SUP⁠, abandon static veto shadows and pivot directly to Experiment 2 and Section 7's evidence-hysteresis alternative.
Experiment 2: Shift-and-Return Continual Learning and Reversible Forgetting Stress Test (⁠PW-ABA⁠)
This experiment directly tests continual learning, real distribution change (￼ drift), and reversible forgetting using an ⁠A1 -> B -> A2⁠ shift-and-return workload under a fixed byte budget and a fixed eviction policy, engineered so that remembering exceptions helps in regime A (⁠A1⁠, ⁠A2⁠) and actively hurts in regime B.
To verify the underlying mechanics prior to full-scale execution, we simulated CHIASMA's exact weld/retract/projection/FIFO loop on a single target (⁠m = 32⁠, ⁠cap_neg = 24B⁠, 30 seeds) across an ⁠A1_exc -> B_relax -> A2_return⁠ cycle and a separate stationary 2% label-noise stress test:
Mode
A1_exc Mean Err (FN/FP)
B_relax Mean Err (FN/FP)
B_relax Cells / Blocked Welds
A2_return Mean Err (FN/FP)
2% Noise (A_exc, 1000 obs) Mean Err (Cells / Blocked)
S0F (no N)
4.9 (4.9 / 0.0)
1.0 (1.0 / 0.0)
1.0 / 0.0
6.2 (5.2 / 1.0)
45.7 (0.9 / 0.0)
SRF (raw FIFO)
4.9 (4.9 / 0.0)
1.0 (1.0 / 0.0)
1.0 / 0.0
6.2 (5.2 / 1.0)
44.6 (1.0 / 2.1)
PRAW (proj FIFO)
4.9 (4.9 / 0.0)
1.0 (1.0 / 0.0)
1.0 / 0.0
6.2 (5.2 / 1.0)
(not simulated)
O0F (proj max)
4.9 (4.9 / 0.0)
1.3 (1.3 / 0.0)
1.2 / 0.3
7.0 (5.7 / 1.2)
42.2 (1.3 / 8.1)
SXF_32 (whole-space)
5.0 (5.0 / 0.0)
1.0 (1.0 / 0.0)
1.0 / 0.0
6.1 (5.1 / 1.0)
(not simulated)
SXF_SUP (in-support)
5.0 (5.0 / 0.0)
1.2 (1.2 / 0.0)
1.2 / 0.2
6.8 (5.6 / 1.2)
(not simulated)

Even in an isolated single-target model without cross-target memory contention, O0F's retained ⁠A1⁠ exception shadows refuse valid welds in permissive regime ⁠B_relax⁠, raising ⁠B_relax⁠ error by 30% (1.3 vs. 1.0), spawning redundant positive cells (1.2 vs. 1.0), and ending with higher ⁠A2_return⁠ error (7.0 vs. 6.2)—closely tracked by the in-support counterfeit ⁠SXF_SUP⁠. Under 2% stationary label noise without a shared global cap, O0F trimmed single-target errors slightly (42.2 vs. 45.7) only at the cost of 8.1 blocked welds and a 44% expansion in positive cell count (1.3 vs. 0.9); inside CHIASMA's shared 57-target global budget, that positive-cell proliferation directly triggers ⁠pevict⁠ against intact stationary rules. The schematic below traces this multi-target shift-and-return liability cascade.
Workload specification (fixed byte budget, fixed eviction policy). Retain PW-D's 32 primitives, 3 hidden cores, 24 stationary anchor targets (⁠core_j & u & v⁠), 8 stationary unrelated targets, 1 INVALID label, and 24 mutable targets partitioned into 12 drifting targets and 12 non-drifting strict targets (measuring strict-vs.-drifting interference within the same shared memory). Fix the total byte budget at 120B free-for-N (primary) and 220B free-for-N (persistence stress test, using the repaired byte ruler), and hold the eviction policy strictly fixed across all arms (global oldest-first eviction of N, then lowest-support-then-oldest ⁠pevict⁠ of P). Execute three unannounced sequential regimes, plus a 1.5% symmetric label-noise sub-condition (⁠PW-ABA-Noise⁠):
1. Regime A1 (Strict / Exception Regime, 2,500 obs): 1,000 observations with ￼ forced on when ⁠core_j⁠ is whole (false foundation), followed by 1,500 observations with ￼ independent (￼). All 24 mutable targets follow ⁠core_j & f_j & u & v⁠; exceptions (⁠core_j & u & v & ~f_j⁠) are true negatives, so remembering them prevents recurring FP over-generalization.
2. Regime B (Permissive Drift, length L_B ∈ {400, 1500} obs): Real concept drift (￼ change) removes ￼ from the 12 drifting targets (⁠core_j & u & v⁠ is now TRUE regardless of ￼), converting former exceptions into true positives. All 44 remaining targets stay invariant. Sweeping L_B = 400 (sub-flush horizon, where ⁠A1⁠ shadows survive into ⁠A2⁠) and L_B = 1500 (full-flush horizon, where B traffic evicts ⁠A1⁠ shadows) maps the reversible-forgetting boundary.
3. Regime A2 (Return Regime, 1,500 obs): Unannounced reversion—the 12 drifting targets revert to ⁠core_j & f_j & u & v⁠.
Measurements after the shift (B) and after the return (A2). Following Zhou's (2026) finding that coarse checkpoint grids miss fast post-shift forgetting troughs, probe every 25 observations for the first 250 steps after each regime switch and every 100 observations thereafter, using 500 random probes plus separated critical boundary probes. Track three orthogonal metric families: [1]
Measurement Dimension
After Shift (Regime B)
After Return (Regime A2)
Errors
Cumulative random and critical probe errors on the 12 drifting targets (err_B_drift, split FN/FP) and total error across all targets.
Cumulative random and critical probe errors on the 12 drifting targets (err_A2_drift, split FN/FP) and combined lifecycle error (err_B_total + err_A2_total).
Relearning cost & reversible forgetting
Recovery time T_95,B (observations until drifting-target error <5%, benchmarked against O0F-OracleClear adapting Dohare et al.'s reset control); count of blocked valid welds and duplicate positive cells spawned.
Recovery time T_95,A2; relearning savings ratio S_{\text{return}} = 1 - \text{err}_{A_2}(0..500) / \text{err}_{A_1,\text{cold}}(0..500) comparing return reacquisition against a cold-start learner.
Damage to prior successes
Stationary-target error delta (Δerr_stat) on the 44 unchanged targets vs. end-of-A1 baseline; peak collateral forgetting trough during the dense 25-step window; exact collateral pevict count on unchanged targets.
Residual Δerr_stat and cumulative collateral pevict count carried into and incurred during A2.

Decisive observation / Deterministic Liability Gate. A compact failure memory (⁠O0F⁠) is empirically established as a net liability if ANY of the following three conditions holds on ≥15/20 fresh seeds under the fixed byte budget and fixed eviction policy:
1. Lifecycle error regression: ⁠O0F⁠'s combined post-shift error (⁠err_B_total + err_A2_total⁠) strictly exceeds ⁠S0F⁠ (no failure memory) or ⁠SRF⁠ (raw failure memory).
2. Plasticity tax without reversible return savings: In B, ⁠O0F⁠ incurs ≥1.5x slower recovery (⁠T_95,B⁠) or ≥25% higher ⁠err_B_drift⁠ than ⁠S0F⁠, while delivering <10% relearning savings (⁠S_return⁠) over ⁠S0F⁠ in ⁠A2⁠.
3. Collateral destruction of prior successes: ⁠O0F⁠'s blocked welds in B trigger ≥2x more collateral ⁠pevict⁠ evictions of stationary-target cells than ⁠S0F⁠, raising stationary-target error (⁠Δerr_stat⁠) by ≥20%.
Minimal first test, controls, sample size, compute, failure modes, stop rule, and null successor. Start with a 3-seed minimal dev test on ⁠PW-ABA⁠ (⁠L_B ∈ {400, 1500}⁠) logging the exact FIFO residence lifetime of ⁠A1⁠ shadows during B to verify that L_B = 400 preserves >30% of ⁠A1⁠ shadows at the ⁠B -> A2⁠ boundary while L_B = 1500 flushes >90%. Controls are ⁠S0F⁠, ⁠SRF⁠, ⁠PRAW_DEDUP⁠, ⁠SXF_SUP⁠, and ⁠O0F-OracleClear⁠ (diagnostic upper bound that wipes N at transitions, excluded from competitive adjudication), plus ⁠S0F-Gate⁠ from Section 7. Using N = 20 fresh seeds per condition (α = 0.0207, 80.4% power at p = 0.80) across 5 core arms × 2 L_B × 2 caps (400 runs, ~5,500 obs/run ≈ 7–9 core-hours) plus 200 noise runs (~4 core-hours) totals ~11–13 CPU core-hours (~14–16 core-hours including ⁠S0F-Gate⁠). Main failure modes are overly rapid global FIFO flushing from unrelated targets masking both B liability and ⁠A2⁠ savings (checked in the 3-seed test and mitigated by the 220B cap) and noisy ⁠T_95⁠ estimates (mitigated by drifting 12 targets jointly with dense 25-step probing). Under the deterministic stop rule, if ⁠O0F⁠ trips any Liability Gate on ≥15/20 seeds across both L_B = 400 and L_B = 1500 at 120B free, halt development of static monotonic failure shadows for continual-learning workloads. If the result is a null (neither liability nor gain because blind FIFO flushes shadows too fast), the successor is a contradiction-invalidated, usage-decayed shadow combining Cai et al.'s (2026) usage-decay eviction with immediate deletion of any stored negative mask that becomes a superset of a newly observed positive.
7. Unconventional Alternative: Failure-Memory-Free Evidence Hysteresis (⁠S0F-Gate⁠)
Instead of compressing negative exemplars into an explicit veto database N (an architecture inherited from stationary version-space boundary sets), eliminate failure memory entirely (⁠0 bytes⁠ for N) and spend the freed byte allowance on sparse per-literal generalization hysteresis inside P (⁠S0F-Gate⁠). [1]
Rather than attaching dense counters to every stored literal across all 57 targets, maintain a compact sparse drop-attempt table of ⁠(target_id, literal_id, count)⁠ tuples (3 bytes per active entry, capped inside the exact same 70B/120B free budget using identical oldest-first eviction) plus a 4-bit per-target caution threshold ￼ (~29 bytes across 57 targets, initialized at ￼). Converged literals pay zero bytes. When a false negative ￼ proposes welding into cell ￼ by dropping literals ￼, increment the drop-attempt counter for each ￼ and permit the weld only once every ￼ reaches ￼ (clearing its sparse entry upon welding). Whenever a false positive forces retraction of a cell for target ￼, increment ￼, tightening future generalization for that specific target; whenever target ￼ runs a clean window of ￼ observations without false positives, decay ￼ by 1 toward a floor of 1 to restore plasticity.
This design resolves four core CHIASMA bottlenecks simultaneously. In stationary PW-D, a single FP retraction on a ⁠ydep⁠ target raises ￼, blocking premature re-welding on rare exceptions without storing a single negative mask. In ⁠PW-ABA⁠, when regime B genuinely drops ￼, ￼ consecutive true positives without ￼ deterministically open the gate and weld the cell into the compact 6-literal conjunction—producing zero permanent weld blocking, zero duplicate-cell bloat, and zero collateral ⁠pevict⁠ of stationary targets. Under label noise, a single corrupted ⁠y = 0⁠ cannot inject a persistent poisoned veto mask; it shifts a threshold by at most 1 at ￼ lookup cost (eliminating subset scans over N). Finally, relative to Prometheus's core question, ￼ is a minimal learned meta-parameter grown from experience per target that modifies the learner's future inductive step size rather than hoarding static records of past failures. ⁠S0F-Gate⁠ drops directly into Experiments 1 and 2 under the identical repaired byte ruler and fixed eviction policy; if it matches or beats ⁠O0F⁠ in PW-D while strictly beating ⁠O0F⁠ in ⁠PW-ABA⁠ and ⁠PW-ABA-Noise⁠ on ≥15/20 seeds at roughly half the compute ops, it refutes the assumption that explicit failure-boundary storage is the right compact mechanism.
8. Ranked Recommendation
1. Rank 1 — Block ⁠PREREG_D⁠ Freeze and Repair Instrumentation First (Immediate, ~2–4 engineering hours): Do not generate fresh evaluation seeds under the current draft ⁠PREREG_D.md⁠. Remove the unused 128-byte implication table from non-consolidating arms, bill eviction-queue and birth-timestamp metadata consistently, enforce step-wise ⁠bytes_peak_step <= cap⁠, demote D1 (⁠O0F⁠ vs. ⁠O0⁠) to a unit check, and separate random-probe (⁠err_CDE_rand⁠) from critical-probe (⁠err_CDE_crit⁠) scoring.
2. Rank 2 — Execute Experiment 1 (⁠PW-D-Audit⁠) on 20 Fresh Seeds (~15 CPU core-hours): Run ⁠O0F⁠ against ⁠PRAW_DEDUP⁠, ⁠SXF_SUP⁠, ⁠SXF_SWAP⁠, ⁠SRF_LRU⁠, ⁠SRF⁠, and ⁠S0F⁠ across both ⁠R31⁠ and ⁠R13⁠ ratios to determine cleanly whether maximal failure boundaries add real value beyond support-projection byte packing.
3. Rank 3 — Execute Experiment 2 (⁠PW-ABA⁠ Shift-and-Return) Including ⁠S0F-Gate⁠ (~15 CPU core-hours): Run the fixed-budget, fixed-eviction ⁠A1 -> B -> A2⁠ and 1.5% noise stress tests with dense 25-step post-switch probing and the deterministic Liability Gate to resolve whether compact failure shadows are an asset or a liability under real concept drift.
4. Rank 4 — If Static Shadows Fail the Liability Gate, Benchmark Contradiction-Invalidated Usage-Decayed Shadows Against ⁠S0F-Gate⁠: Only if ⁠O0F⁠ trips a Liability Gate in ⁠PW-ABA⁠, add positive-contradiction deletion paired with Cai et al.'s (2026) usage-decay eviction and pit it directly against ⁠S0F-Gate⁠.
5. Rank 5 — Confirm Killing O4 and Defer Cross-Family Prediction Tests: Confirm the author's recommendation to retire O4 provenance-repair as designed (it loses whenever bytes bind). Defer Sprint 1 item 4 (testing whether boundaries predict failures on a new family) until a failure-memory mechanism clears both the hard-counterfeit gate (Experiment 1) and the shift-and-return liability gate (Experiment 2).
9. Most Important Uncertainty, and What Could Not Be Verified
Most Important Uncertainty
The single highest-leverage engineering uncertainty is whether the stability-plasticity inversion under real concept drift and label noise renders explicit negative-boundary storage fundamentally inferior to implicit evidence-hysteresis (⁠S0F-Gate⁠) under binding byte budgets. Even if O0F clears the hard-counterfeit bar in stationary PW-D, negative results from SAT clause retention (Krüger et al., 2022) and concept-drift replay (Korycki & Krawczyk, 2021; Ashrafee et al., 2026) indicate that persistent negative constraints turn actively harmful once target rules shift or labels are noisy. Whether a tight budget (70–220B free) can simultaneously fund drift-safe invalidation and deliver net reversible-forgetting savings remains empirically unknown. [1]
What Could Not Be Verified
Direct repository access was unavailable, so ⁠chiasma/e1b/world_d.py⁠, ⁠chiasma/organisms.py⁠, ⁠chiasma/e1b/arms.py⁠, ⁠chiasma/e1b/factor.py⁠, ⁠chiasma/runner.py⁠, ⁠chiasma/e1b/DEV_NOTES.md⁠, ⁠chiasma/e1b/PREREG_D.md⁠, ⁠chiasma/e1b/verdict_d.py⁠ (commit ⁠63f647aab⁠), and ⁠comp_sprint29_abstraction/s29_p6_chronological_utility.py⁠ (commit ⁠4891c563c⁠) were audited solely from the inline Evidence Packet; exact tie-breaking during O0F subsumption/eviction, exact byte-counting implementation in ⁠factor.py⁠, and per-seed variance in dev-5/dev-6 could not be line-verified. Our mechanistic ⁠PW-ABA⁠ simulation modeled a single target (⁠cap_neg = 24B⁠) rather than all 57 targets sharing one 70–220B global queue, so exact multi-target flush horizons must be calibrated in Experiment 2's 3-seed minimal first test. Finally, direct HTML extraction failed on ⁠arXiv:2612.18964⁠ (Hung et al., 2026; co-author list unverified), ⁠arXiv:2610.22381v1⁠ (Zhou, 2026), and ⁠arXiv:2507.02310v1⁠ (Ashrafee et al., 2025/2026); ⁠arXiv:2603.[span_52](start_span)[span_52](end_span)14484⁠ (Wozniak et al., 2026) and ⁠arXiv:2503.18511⁠ co-authors (Zhu et al., 2025) remain unverified beyond bibliographic/abstract excerpts; and pre-2005 classical originals (Mitchell, 1982; Haussler, 1988; Hirsh et al., 2004; Compton & Jansen, 1988/1990) were verified through secondary citations rather than publisher PDFs. [1]
10. Search Terms, Dates, and Access Gaps
All literature searches, full-text retrievals, and analytical computations were executed on 2026-12-22.
Search terms executed:
1. ⁠"version space" "boundary" exponential memory OR bounded memory Haussler OR Hirsh OR Mitchell⁠
2. ⁠"Haussler" 1988 "Quantifying inductive bias" "Artificial Intelligence" DOI "Hirsh" 2004 "Version spaces"⁠
3. ⁠"Re-Pair" "Larsson" "Moffat" grammar compression overhead OR memory⁠
4. ⁠Larsson Moffat 2000 Off-line dictionary-based compression Proceedings of the IEEE DOI⁠
5. ⁠Audemard Simon 2009 LBD clause database reduction SAT⁠
6. ⁠Chanseok Oh 2015 clause management SAT solver tiered LBD⁠
7. ⁠"2602.20829" "Rethinking Clause Management for CDCL SAT Solvers" authors⁠
8. ⁠concept drift recurring concepts memory forgetting Gama 2014 survey⁠
9. ⁠Gama Zliobaite Bifet Pechenizkiy Bouchachia 2014 ACM Computing Surveys DOI⁠
10. ⁠continual learning reversible forgetting cyclic tasks relearning arXiv 2024 2025 2026⁠
11. ⁠"reversible forgetting" OR "rapid relearning" continual learning cyclic shift arXiv⁠
12. ⁠Dohare Nature 2024 loss of plasticity continual learning DOI⁠
13. ⁠Compton ripple-down rules cornerstone cases exception memory drift⁠
14. ⁠continual learning replay buffer eviction FIFO reservoir negative transfer concept drift⁠
15. ⁠"2104.11861" Korycki Krawczyk DOI "Concept Drift" "Experience Replay"⁠
16. ⁠"2507.02310" "Holistic Continual Learning under Concept Drift" authors⁠
17. ⁠"2610.22381" "Binding-Specific Relearning Savings" authors⁠
18. ⁠"2612.18964" "Forgetting in Continual Kernel Ridge Regression" authors⁠
19. ⁠Raz 2019 Fast Learning Requires Good Memory JACM Garg Raz Tal bounded memory⁠
20. ⁠"Fast Learning Requires Good Memory" "Journal of the ACM" 2018 OR 2019 DOI Raz⁠
Access gaps: No direct Git repository access to commits ⁠63f647aab⁠ or ⁠4891c563c⁠; full-text HTML extraction returned unavailable for ⁠arXiv:2612.18964⁠, ⁠arXiv:2610.22381v1⁠, ⁠arXiv:2507.02310v1⁠, and ⁠arXiv:2602.20829v1⁠ (the PDF of ⁠2602.20829⁠ was retrieved and read in full, while the remaining three rely on verified abstract pages and indexed search excerpts); and paywalled publisher originals (Nature, ACM Computing Surveys, J. ACM, Proc. IEEE, and pre-2005 version-space/RDR papers) were not opened directly, with DOIs and findings verified via open preprints, institutional repositories, and full-text citing works.

1. https://arxiv.org/html/2507.02310v1 (Holistic Continual Learning under Concept Drift with Adaptive ... - arXiv)
2. https://aihaber.org/ai-paper/forgetting-in-continual-kernel-ridge-regression-with-a-fixed-coreset/ (Forgetting in Continual Kernel Ridge Regression with a Fixed Coreset)
3. https://arxiv.org/html/2610.22381v1 (Binding-Specific Relearning Savings for Test-Time Continual Learning)
4. https://dblp.org/pid/37/5714-1 (Michal Wozniak 0001 - dblp)
5. https://arxiv.org/pdf/2503.18511 (arXiv:2503.18511v1 [cs.LG] 24 Mar 2025)
