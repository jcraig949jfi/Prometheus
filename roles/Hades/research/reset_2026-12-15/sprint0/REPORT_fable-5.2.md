# Hades reset Sprint 0 study: compact failure-boundary memory under a binding byte budget

## 1. Identity

Model id: `claude-fable-5-2` (Claude Fable 5.2). Research mode: single independent agent; read-only code audit of the worktree at commit 63f647aab, scratch-side diagnostic runs on development seeds 910001-910010 only, and web search with page fetches. UTC start: Mon Dec 21 17:13:51 UTC 2026. UTC end: Mon Dec 21 17:36:36 UTC 2026. Compute used: 2,195 CPU-seconds (0.61 core-hours) of CHIASMA runs, all output under the scratch directory. No file in the worktree was created, edited or deleted by me. No path containing "holdout", "sealed" or "reserve" was opened. `roles/Aphrodite/research/` was not read.

Status of every number below that I produced: development seeds, exploratory, chosen after seeing dev data. They add to the forking-path count. None is a result.

## 2. Answer (five sentences)

In PW-D as built, the answer to the question as worded cannot be read from D2, because the failure memory does nothing at the environment change: `decoy_CDE` and `ydep_crit_CDE` are identical across all five dev-6 arms on 250 of 250 rows, and in a PW-D variant with no disjunctive targets S0F, SRF, O0F and SXF give identical `err_CDE` on 10 of 10 dev seeds at caps 650 and 700. The whole D2 difference lives in the three two-term disjunctive "unrelated" targets per world, where a stored negative stops the learner merging two disjuncts into one cell. On those targets the projected shadow is not the active ingredient: a raw whole-object store that admits a negative only when it caused a false positive beat O0F on 10 of 10 dev seeds at both caps and matched the uncapped optimum on 8 to 9 of 10, and a learner with no stored negatives at all (one freeze bit per cell plus a one-step weld undo) did the same. The draft controls are too weak to carry D2: a counterfeit whose random bits are drawn inside the target's support ties the true shadow (O0F ahead on 6 of 10 at cap 650 and 3 of 10 at cap 700), and changing only the order in which labels are processed takes O0F against raw FIFO from 9 of 10 to 6 and 5 of 10. So a compact failure memory can prevent recurring errors here, the compact form that worked best is a mark on the positive cell and not a set of projected negatives, and whether any of it survives label noise, drift of the boundary itself or a return phase is untested.

## 3. Literature

How to read the status column. "Opened" means I fetched the page today (2026-12-21). The fetch tool returns a small model's answer about the page, not the raw page, so for those entries I read a machine summary of the primary source. Two entries marked "raw text" I read directly from text I extracted from the PDF. "Snippet" means I saw only a search-result summary. "Memory" means I did not look it up today and it is unverified.

### 3.1 The same design question, already studied

| Source | Identifier | Status | What it says | How its assumptions differ from CHIASMA |
|---|---|---|---|---|
| Widmer and Kubat, "Learning in the presence of concept drift and hidden contexts", Machine Learning 23:69-101, 1996 | DOI 10.1007/BF00116900; OFAI TR-94-14 PDF | Opened, raw text (sections on description sets and the FLORA3 overview) | FLORA keeps three description sets: ADES (items matching only positives, "a DNF formula"), NDES (summarises the negatives) and PDES (items that became too general). A positive that matches nothing is generalised into an ADES item unless the result would subsume an item of PDES or NDES; otherwise the instance is added whole. Sets are kept non-redundant by subsumption checks. Examples leave a time window and counters are decremented. FLORA3 stores old concept descriptions and reuses them when a context returns. FLORA4 targets noise. | This is the CHIASMA weld rule and shadow almost item for item (ADES = P, NDES = N, refuse a generalisation that covers a stored negative, else store the instance whole). FLORA forgets by a time window, not a byte cap; it has one concept, not 60 sharing a budget; and it treats drift, recurrence and noise, which PW-D does not. It is the closest prior art I found and the natural baseline family for the "environment changes" half. |
| Hirsh, "Polynomial-time learning with version spaces", AAAI 1992, pp. 117-122 | mlanthology.org/aaai/1992/hirsh1992aaai-polynomial | Opened (abstract page) | Keeps the specific boundary S and replaces the general boundary G by a list N of raw negative data; worst-case polynomial for tree-structured attribute hierarchies. | This is the SRF side of D2, proposed as the cure for boundary-set blow-up. It has no byte cap. It says the raw list is the safe representation and the boundary set is the risky one, the opposite presumption to the charter's. |
| Hirsh, Mishra and Pitt, "Version spaces without boundary sets", AAAI 1997, pp. 491-496 | mlanthology.org/aaai/1997/hirsh1997aaai-version | Opened (abstract page) | Most version-space operations can be run directly on the training data when the consistency problem is tractable; boundary sets are not needed and can be exponentially large or infinite. | Same contrast. No budget, batch setting. |
| Hirsh, Mishra and Pitt, "Version spaces and the consistency problem", Artificial Intelligence, 2004 | not opened | Snippet | Journal version; tractable version-space reasoning if and only if consistency is tractable. | As above. |
| Haussler, "Quantifying inductive bias", Artificial Intelligence 36:177-221, 1988 | not opened | Snippet (via a later Haussler paper) | G can grow exponentially in the number of examples even for conjunctive concepts. | Relevant to scaling: the maximal-negative antichain CHIASMA stores is a G-like object. For a two-term disjunction with term sizes a and b it has a x b members over the tight support (my derivation, not from the paper): 4 to 9 masks for the unrelated targets, 25 masks of 8 bits (250 bytes) for INVALID. |
| Mannila and Toivonen, "Levelwise search and borders of theories in knowledge discovery", Data Mining and Knowledge Discovery 1(3):241-258, 1997 | DOI 10.1023/A:1009796218281 | Opened, raw text (border definitions) | A downward-closed set is fully described by either its positive border (most specific members, Mitchell's S) or its negative border (most general non-members). | Supports the minimum-description-length point in section 5: once P is exact, the negative border is derivable and carries no extra information. Storing both is redundancy unless P is still uncertain. |
| Mitchell 1982 (version spaces), Winston 1970 (near misses), Angluin 1988 (queries), Rivest and Sloan 1988 (reliable learning with "I don't know") | none checked | Memory | Background for boundary sets, near-miss negatives, membership queries and abstention. | Not verified today. |

### 3.2 Bounded stores of learned failures: what is kept matters more than how it is encoded

| Source | Identifier | Status | What it says | Difference |
|---|---|---|---|---|
| Gstrein, Pollitt, Schidler, Fleury and Biere, "Learn to Unlearn", SAT 2025 | DOI 10.4230/LIPIcs.SAT.2025.14 | Opened (HTML) | In Kissat on 400 SAT Competition 2024 instances: keeping every learned clause hurts (memory 167 to 240 GB); deleting all periodically is nearly harmless on satisfiable instances and raises conflicts more than 10x on 96 shared unsatisfiable ones; activity-based deletion performed worst; size and glue are nearly interchangeable; always keeping a small "critical" tier matters most; a "used since last reduction" flag improved every configuration by 3 to 13 solved instances. | Learned clauses are generalised failures (nogoods) under a memory budget, with twenty years of tuning. The lesson that transfers: a tiered store with an always-keep class and a use flag beats age order, and recency or activity alone is a poor policy. CHIASMA's only policy is age order. |
| Jabbour, Lonlac, Sais and Salhi, "Revisiting the learned clauses database reduction strategies" | arXiv:1402.1956 | Opened (abstract page) | Random and size-bounded deletion do surprisingly well; a size-bounded randomised policy is claimed to beat the glue-based one on then-recent competition instances. No numbers in the abstract. | A weak-baseline warning: a sophisticated quality measure was matched by "keep short, delete long at random". The analogue here is section 5.3. |
| Audemard and Simon, "Predicting learnt clauses quality in modern SAT solvers", IJCAI 2009, pp. 399-403 | ijcai.org/proceedings/2009/74 | Snippet | Literal block distance as a static quality score computed when the clause is learned. | Admission-time scoring. |
| Einziger, Friedman and Manes, "TinyLFU: a highly efficient cache admission policy" | arXiv:1512.00727 | Opened (abstract page) | An admission policy (should this new item displace the eviction candidate at all) improves several replacement policies; the admission state is a compact approximate frequency sketch. | Different domain (caches), same structural point: admission is a separate lever from eviction and from encoding. D2 varies encoding and holds a very poor admission rule fixed. |
| Xiong et al., "How memory management impacts LLM agents: an empirical study of experience-following behavior" | arXiv:2505.16067 v2 (10 Oct 2025) | Opened (full HTML, first 100,000 of 101,917 characters) | On four agents, add-everything memory was worse than a fixed memory (for example 55.48 against 67.53, 13.05 against 16.75, 32.32 against 40.11, 59.90 against 71.50) while strict selective addition was best with a smaller store (70.95, 38.50, 51.00, 85.40). Deletion by measured later usefulness helped with a strict evaluator and hurt with a noisy one (36.92 to 34.00 on one agent). Errors in stored items propagate. Under a simulated task shift periodic deletion was the more stable policy; no exact shift figures are given. | A different kind of system and not a failure memory. The direction matches what I measured: admit-all loses to selective admission at fewer bytes, and usage-based deletion depends on a reliable usefulness signal. |
| Minton, "Quantitative results concerning the utility of explanation-based learning", Artificial Intelligence 42:363-391, 1990 | not opened | Snippet | The utility problem: learned control knowledge can cost more to match than it saves. | The compute analogue of the byte budget; relevant to SPFF's 40x CPU. |
| Lykouris and Vassilvitskii, "Competitive caching with machine learned advice", ICML 2018 | arXiv:1802.05399 | Snippet | Eviction with predictions that stays robust when the predictions are wrong, for instance after drift. | Framing for the Sprint 29 transfer question (section 5.8): a use-based policy needs a worst-case fallback. |

### 3.3 Learning from failures as constraints; exceptions; description length

| Source | Identifier | Status | What it says | Difference |
|---|---|---|---|---|
| Cropper and Morel, "Learning programs by learning from failures", Machine Learning, 2021 | arXiv:2005.02259 | Opened (abstract page) | A failed hypothesis yields a constraint: too general prunes its generalisations, too specific prunes its specialisations. Constraints "drastically improve" learning. | The constraint is derived from the failed hypothesis, not stored as the failing example. That is the form the freeze bit in section 7 takes. The search there is complete and offline. |
| Cropper and Hocquette, "Learning logic programs by finding minimal unsatisfiable subprograms", ECAI 2024 | arXiv:2401.16383 | Snippet | Smaller failure explanations prune more. | Supports minimising a failure before storing it. Not evidence that minimised failures beat selected raw ones under a byte cap. |
| Quinlan and Rivest, "Inferring decision trees using the minimum description length principle", Information and Computation 80:227-248, 1989 | not opened | Snippet | Two-part code: a theory plus the exceptions to it. | The accounting frame I use in section 5: a negative is worth its bytes only if it is not already implied by the theory. |
| Gaines and Compton, "Induction of ripple-down rules applied to modeling large databases", J. Intelligent Information Systems 5:211-228, 1995 | not opened | Snippet | Rules with exceptions can be more compact than flat rules or trees. | Exception structure attached to the rule it qualifies, as in section 7. |

### 3.4 Abstention

| Source | Identifier | Status | What it says | Difference |
|---|---|---|---|---|
| El-Yaniv and Wiener, "On the foundations of noise-free selective classification", JMLR 11:1605-1641, 2010 | jmlr.org/papers/v11/el-yaniv10a.html | Opened (abstract page); the abstention rule itself is from a snippet of a later paper by the same authors | In the noise-free realizable case one can predict only where the whole version space agrees and never err; the question is how much coverage that leaves. | PW-D is noise-free and realizable, so this applies directly: in phases A and B no data separates "f is needed" from "f is redundant", so the critical probes lie in the disagreement region and a calibrated learner should abstain there. CHIASMA forces a prediction, which is the bet the outside review found. |
| Li, Littman and Walsh, "Knows what it knows", ICML 2008 | not opened | Snippet | A learner may say "I don't know" a bounded number of times and must otherwise be right. | A scoring rule for the abstention assay in experiment B. |

### 3.5 Recent work on failure memories in language-model agents (2026)

| Source | Identifier | Status | What it says | Difference |
|---|---|---|---|---|
| Dixit, Kamal and Oates, "Honest lying: understanding memory confabulation in reflexive agents" | arXiv:2605.29463 (v2, 31 May 2026) | Opened (abstract page) | Agents that store self-written diagnoses of failures can store a wrong diagnosis and keep acting on it: in 16 stuck environments 0 of 121 reflections named the right object; extracting the failure signal by program raised that to 86% and cut a repetition metric from 0.64 to 0.10, solving 3 of 16. | A stored failure summary that is wrong is worse than none. In CHIASMA the analogue is a stale or false negative blocking a valid weld, which no current arm can produce because labels are noise-free and nothing that was negative becomes positive. |
| Huang et al., "BenchTrace" | arXiv:2605.29225 (28 May 2026) | Opened (abstract page) | Defines a failure avoidance rate: the fraction of test cases in which the agent avoids the target failure. Reports that early lessons are forgotten as noise accumulates. No rate figures on the page. | The right kind of endpoint for "prevents recurring errors": count recurrences of a specific failure, not total error. I propose the same for CHIASMA in section 6. |
| Shen, Shen and Yao, "CoMem" | arXiv:2610.25790 (19 Oct 2026) | Opened (abstract page) | Failure hypotheses written from retrieved cases rather than the agent's own attempts. No numbers on the page. | Weak relevance; listed as the most recent lead found. |

### 3.6 Replay under tiny memory, and noise

Chaudhry et al., "On tiny episodic memories in continual learning" (arXiv:1902.10486; opened, abstract page): a plain joint-training baseline with one stored example per class beats specialised methods by 7 to 17%. Snippet only: Buzzega et al., "Dark experience replay" (arXiv:2004.07211); Kim et al., "Continual learning on noisy data streams via self-purified replay", ICCV 2021 (arXiv:2110.07735); "May the forgetting be with you: alternate replay for learning with noisy labels" (arXiv:2408.14284), which reports that replaying a small selection erodes the loss gap between clean and mislabelled items. These bear on my main uncertainty: a rule that admits only "surprising" negatives will preferentially admit mislabelled ones when labels are noisy. I did not find a direct negative result for that in a symbolic learner; this is an unverified lead.

Access gaps: Springer redirected to a login for the Widmer and Kubat article page, so I used the OFAI technical report PDF. No PDF renderer was available, so I extracted text streams with a short script and read the relevant passages; figures and tables in those PDFs were not read. I did not open the 2004 journal version of Hirsh et al., Haussler 1988, Minton 1990, Quinlan and Rivest 1989 or the KWIK paper.

## 4. Strongest claim, strongest rival, falsifying prediction

### 4.1 Strongest existing claim (reconstructed)

With the positive memory fixed (factored, never consolidating) and a cap between the factored and flat sizes of P, the projected maximal shadow O0F has lower `err_CDE` than raw FIFO failures (SRF), than a random counterfeit of equal bytes (SXF) and than no failure memory (S0F) on 8 to 9 of 10 dev seeds at caps 650 and 700. I reproduced the supporting rows: 12 of 12 re-run rows (O0F, SRF, SXF, S0F at cap 700, seeds 910001 to 910003) have endpoints, ops and event counters equal to `chiasma/runs/e1b-dev-6/rows.jsonl`, and two rows run through the unmodified `chiasma.e1b.sweep` have `endpoints` and `summary` equal to the dev-6 rows. Uncapped equivalence holds on the dev-8 rows (O0 equals O0F on 10 of 10). `bytes_peak <= cap` holds on every row I looked at.

The strongest honest wording of the claim is narrower than DEV_NOTES s13 item 1: "under this cap, with age-order eviction and admit-everything storage, the projected store keeps the weld test alive on more disjunctive targets than a raw store does."

### 4.2 Strongest rival explanation (my preferred one)

D2 measures how badly each arm wastes a small negative budget, on three targets per world, during acquisition. It does not measure compactness of a boundary and it does not involve the environment change.

1. Only disjunctive targets can use a negative. For a conjunctive target the intersection of two positives always contains the true conjunction, so no true negative can ever refute a weld. Measured: zero memory-caused weld refusals and zero false positives on conjunctive targets in every true-content arm across 139 instrumented runs. 48 ydep and decoy targets, 5 conjunctive unrelated targets and (in F) 6 new targets are conjunctive. The 3 disjunctive unrelated targets and INVALID are not.
2. The arms differ only there. In dev-6, `decoy_CDE`, `ydep_crit_CDE`, `bet_B_decoy_crit` and `recovery_obs` are identical to S0F's on 250 of 250 rows; `err_CDE - decoy_CDE - unrel_CDE` is 0 on every row. Per-target scoring on the re-run rows puts every between-arm difference on targets U00 to U02 (the disjunctive ones). INVALID's error is the same in S0F, SRF, SXF and O0F on the seeds inspected (for example 427 on seed 910001 in all four).
3. The negative budget is spent on targets that cannot use it. Every arm stores a negative for every negative label, about 50 per observation, in alphabetical order of target name (`organisms.py:108`), and evicts oldest first after the observation (`organisms.py:113`, `310-327`). The survivors are therefore the alphabetically last targets, the `Z*` ydep conjunctions. Measured at the end of F: SRF's raw store held only `Z*` targets; O0F's shadow held only ydep entries (39 of 39 entries in 3 runs).
4. The help comes early. At cap 700 on seed 910001 the split P/N is 408/289 at the end of A and 572/127 at the end of B: while P is still small there is room for a negative of a `U*` target to survive, and a disjunction that gets both cells tight never produces another false negative, so it never consults N again. The arms differ in how many of the three disjunctions get acquired in that window. One broken disjunctive target costs about 2,400 to 3,100 `err_CDE` (per-target figures in section 10), so `err_CDE` is close to "2,500 x number of unacquired disjunctions + an arm-invariant decoy term".
5. After the shift nothing remains for N to do. The shift is absorbed by one weld per decoy cell (drop f). The arms with a stable P have median `revise_DE` of 0.

### 4.3 A quantitative prediction that could prove the rival wrong

Written before I ran it: in PW-D with `n_unrel_disj=0` and `n_invalid_laws=1` (no disjunctive target; a spec change, no code change), S0F, SRF, O0F and SXF have identical `err_CDE` on every seed at caps 650 and 700. If O0F differed from S0F on 2 or more of 10 seeds my explanation would be wrong. Result on the dev seeds: identical on 10 of 10 at both caps, with 0 retractions and 0 cell evictions in all 80 runs (section 10, run R7). It is a dev-seed check and should be repeated as an instrument check on fresh seeds.

Still open, and able to prove me wrong on fresh seeds: (a) the FP-admitted raw store beats O0F on at least 8 of 10 seeds at caps 650 and 700 and has `unrel_CDE` of 0 on at least 7 of 10; (b) O0F beats the in-support counterfeit on fewer than 8 of 10 at both caps. If (a) fails and O0F wins, compaction matters after all. If (b) fails, true content matters for the legacy shadow.

## 5. Audit from the code

Paths are relative to the worktree root. Line numbers are from the files at 63f647aab.

### 5.1 What a stored negative can change

The only read of N is `_weld_ok` (`chiasma/organisms.py:180-194`), called from `_on_fn` (`:165-176`) when a positive is not covered. A stored negative changes one decision: whether a cell may be replaced by its intersection with the new positive. A refused weld leads to the next cell or to a new whole-object cell (`:177`). That is the entire effect of inherited negative knowledge on the next attainable computation. It cannot change a prediction directly, it cannot prevent a retraction, and it is not consulted on a false positive (`_on_fp`, `:196-210`, deletes the fired cell).

Consequence: for a target whose truth is one conjunction the answer is always "allowed", so N is dead weight. For a disjunction it switches the learner from an endless merge-and-retract cycle (S0F: 2,803 false positives on disjunctive targets in 3 runs) to a two-cell state that is then stable without N.

### 5.2 Byte and compute ledger (requested emphasis)

Charged means counted in `nbytes()` and therefore in the cap. "Peak" is `bytes_peak`, sampled only at checkpoints (`chiasma/e1b/run.py:41`, `:81`) and only after `_enforce_cap` has run.

Positive memory P, all arms (`organisms.py:296-305`):

| Item | Charged | Not charged |
|---|---|---|
| Implication table, 32 x 4 = 128 bytes (`:297`) | Yes, in every arm | It is never read by the non-consolidating arms in this comparison, yet they pay for it and pay ops to update it (`:115-126`). It is 18 to 20% of each cap. The same for every arm, so it shifts the cap, not the contrast. |
| Target id, 1 byte per target (`:300`) | Yes | The name-to-id dictionary. |
| Cell: 1 length byte + 1 byte per literal + 2-byte support (`:302`) | Yes | `born` (`:60`), used to break ties in weld order (`:165`) and in cell eviction (`arms.py:113`). About 13 bits per cell, roughly 64 cells, so about 100 bytes of real state. `consolidated`, `disputed` flags. |
| Anchor (`:303-304`) | Only if it differs from the premise | Never differs in these arms. |

Factored P (`chiasma/e1b/arms.py:72-89`, `chiasma/e1b/factor.py`):

| Item | Charged | Not charged |
|---|---|---|
| Stored vertex, 1 byte; rule, 3 bytes; rule only if used at least 4 times (`factor.py:28-29`) | Yes | Rule ids are numbered from 65536 (`factor.py:35`) but priced at 1 byte. Fine while primitives plus rules stay under 256 (16 rules seen). |
| The factored form itself | Its size | It is never built for use. Predictions, welds and eviction all read the flat masks in `c.premise`. The organism holds the flat P (about 743 bytes at the flat ruler) in memory and is charged the grammar's size (about 580). A real factored store would pay expansion ops on every subset test or keep the flat copy and pay its bytes. This is the encoding that "looks impressive because it hides a cost", and it is what makes D1 pass. |
| Grammar construction | Ops are added when the premise multiset changes (`arms.py:77-78`) | The pair-count table used by Re-Pair (working memory, `factor.py:38-43`). The sort that builds the cache key on every call (`factor.py:86`). |

Failure memory N:

| Arm | Charged | Not charged |
|---|---|---|
| SRF raw (`:266-269`, `:306`) | 2 + popcount(x) per stored object (target id, length, literals), about 18 to 20 bytes | (1) Transient: every negative label of the observation is appended before the cap is enforced once at the end of the observation (`:113`). About 50 negatives x about 19 bytes is about 950 bytes above the cap inside every step, never visible to `bytes_peak` (derived from the code and the label count, not instrumented). (2) Queue order is implicit in list position, which is fair for a queue. |
| O0F projected (`:270-293`, `:307`) | 2 + popcount(mask) per stored mask | (1) `proj_order` (`:88`, `:292`), a second list of (target, mask) that carries the global age order. Stored per target as it is, a real implementation needs a sequence number per mask (1 to 2 bytes on a 5 to 8 byte entry, 12 to 40%) or one global queue and a scan per weld test. (2) The support union computed for every negative label (`:270-272`) adds no ops. (3) Rebuilding `proj_order` on each replacement (`:288-289`) adds no ops. (4) The same within-step transient as raw, smaller. |
| SXF counterfeit (`:276-278`) | Same as O0F | The random stream. Its bits are drawn from `range(self.m)`, all 32 primitives. |
| SPFF (`arms.py:82-88`, `:92-103`) | Factored size of N; ops of every grammar rebuild are counted | The flat masks are still what the weld test reads (same "priced, not built" issue). The grammar is rebuilt after every single eviction (`arms.py:101`), which is the 40x CPU. Ops are counted but not budgeted. |
| O0 (flat P) | As O0F | As O0F. |

Compute. `ops` counts subset tests and scans. Not counted: sorting the cells by support on every false negative (`:165`), the scan for an eviction victim over all cells (`arms.py:110-114`), `nbytes()` itself each observation, and all probe scoring (`runner.py:75` resets it). Ops are reported and never matched. A correction to packet s2.4: in the dev-6 rows the shadow arm does not use about twice the ops of raw. Median ops in millions, O0F against SRF: 37.7/44.1 at cap 600, 32.1/39.6 at 650, 29.3/34.7 at 700, 20.0/32.2 at 800, 4.7/30.0 at 1200. Ops are dominated by churn, so the arm that learns the disjunctions is also the cheaper one. SPFF is the exception at 300 to 1,260 million.

Net effect on D2. The uncharged items mostly favour both stores equally or favour O0F slightly (`proj_order`). They do not explain the dev-6 gap. The gap is explained by 5.3.

### 5.3 Weak baselines

1. Raw FIFO is admit-everything plus age order plus alphabetical insertion. It retains negatives of `Z*` conjunctions, which can never be used. Changing only the processing order so that `U*` and INVALID labels come last (scratch arm SRFO; no other change) beat SRF on 9 of 10 seeds at cap 650 and 10 of 10 at cap 700, and O0F's lead over raw fell to 6 of 10 and 5 of 10. With both arms on the changed order the projected arm still led 8 of 10 at both caps, so projection keeps some advantage at matched order, exactly at the bar.
2. The counterfeit cannot refuse. SXF draws k bits from 32 while a weld candidate has 2 or more bits inside a support of a few literals. Measured in 3 runs: 42 memory-caused refusals against O0F's 301. A counterfeit drawn inside the support (scratch arm SXS) refused 909 times in 10 runs and scored: cap 650, O0F ahead on 6 of 10, SXS ahead on 4; cap 700, O0F ahead on 3, SXS ahead on 6, 1 tie. SXS beat S0F on 8 and 9 of 10. So on dev seeds "content matters" is not supported for the legacy shadow: random refusals inside the support help about as much as true ones. The likely reason is that any refusal splits a cell, and a split is what a disjunction needs.
3. No arm selects what to admit. Scratch arm SRFP stores whole raw objects, FIFO, but only the negative that just caused a false positive. Scratch arm O0FG is the projected maximal shadow restricted to targets that have had a false positive (1 byte per flagged target charged). Both reached the uncapped optimum on most seeds (table in 5.4) at one eighth of O0F's ops.
4. S0F is "no failure memory" only for a learner that deletes a refuted cell. A learner that undoes the refuted weld and marks the cell (scratch arm SUF, section 7) needs no stored negatives.
5. Projection without the maximality filter (scratch arm SPN) sits between raw and O0F: O0F ahead on 6 of 10 at both caps with 3 and 1 ties; SPN ahead of SRF on 5 of 10 (5 ties) and 7 of 10. Suspicion (b) in the packet is half right: byte saving from projection accounts for part of the gap and the maximality filter for part, and both are small next to admission.

### 5.4 Dev-seed table (median `err_CDE` over seeds 910001 to 910010; lower is better)

"= uncapped" counts seeds whose `err_CDE` equals the uncapped O0F value for that seed. Legacy rows are from dev-6; the rest are scratch-side arms defined in `pilot.py` (appendix), same world, same runner, same cap and cell-eviction rule.

| Arm | What changes | cap 650 | = uncapped | cap 700 | = uncapped | median ops (M) at 700 |
|---|---|---|---|---|---|---|
| Uncapped O0F (dev-8) | no cap | 1747 | 10 | 1747 | 10 | n/a |
| S0F | no N | 8343 | 0 | 8343 | 0 | 39.6 |
| SXF | random bits from all 32 | 8023 | 0 | 8025 | 0 | 39.8 |
| SRF | raw, admit all, FIFO | 7847 | 0 | 7560 | 0 | 34.7 |
| SPN (scratch) | projected, no maximality filter | 7079 | 0 | 6169 | 0 | 31.0 |
| SRFO (scratch) | SRF, `U*`/INVALID processed last | 6824 | 0 | 5593 | 0 | 30.6 |
| O0F | projected maximal | 6809 | 0 | 5266 | 0 | 29.3 |
| SXS (scratch) | random bits from inside the support | 6218 | 0 | 4491 | 0 | 32.0 |
| SPFF | O0F with factored N | 5071 | 0 | 3763 | 0 | 462.8 |
| O0FO (scratch) | O0F, `U*`/INVALID processed last | 4347 | 0 | 3754 | 0 | 19.3 |
| SRFP (scratch) | raw, admitted only on a false positive | 1749 | 8 | 1749 | 9 | 3.9 |
| O0FG (scratch) | projected maximal, only for targets with a false positive | 1747 | 9 | 1747 | 10 | 3.6 |
| SUF (scratch) | no stored negatives; undo and freeze | 1747 | 9 | 1747 | 9 | 5.3 |

Paired wins (strictly lower `err_CDE`): SRFP over O0F 10/10 and 10/10; O0FG over O0F 10/10 and 10/10; SUF over O0F 10/10 and 10/10; SRFP over SPFF 10/10 and 10/10. At cap 600, where P itself is squeezed (median 350 to 490 cell evictions), SRFP, O0FG and SUF have medians 1838.5, 1758 and 1763 and each beats dev-6 O0F at 600 (median 7079) on 10 of 10. `decoy_CDE` equals S0F's on every row of every scratch arm.

One scratch arm failed and is reported for completeness: SZS (refuse to weld into a cell that has fired 4 times since it last changed) solved the disjunctions (`unrel_CDE` 49) and wrecked the decoys (`decoy_CDE` 7,913 at cap 700 and 10,471 at 650 on seed 910001, with 687 and 2,740 cell evictions), because a frozen decoy cell forces a whole-object cell for every post-shift positive. I dropped it after one seed.

### 5.5 Leakage and hard-coded structure

- No label or phase leak to the learner found. The learner is not told the phase; the probes are scored outside it.
- The alphabetical label order (`organisms.py:108`) combined with the generator's target names (`world_d.py:123-137`: `D*`, `INVALID`, `N*`, `U*`, `Z*`) is hard-coded structure that decides which targets' negatives survive FIFO. It is an accident of naming with a measured effect on the D2 contrast (5.3 item 1).
- The caps 650 and 700 are chosen from the known sizes of flat and factored P (743 and about 580). The room for N, 70 to 120 bytes, is therefore set by the author's knowledge of the world.
- The disjunctions are tiny and fixed by the generator: 3 unrelated targets with two terms of 2 or 3 literals (`world_d.py:128-131`) and INVALID with two 5-literal laws (`:132-133`). The full boundary of an unrelated disjunction is 4 to 9 masks, which is why 100 bytes can matter at all.
- Supervision is dense and noise-free: every active target is labelled on every valid observation (`world.py:99-103`). A single false positive is therefore a certificate. Every admission rule that worked in my pilot leans on this.
- Weld order by support (`:165`) and cell eviction by support then age (`arms.py:110-114`) are author policies applied to every arm.

### 5.6 The endpoint

- `err_CDE` sums 30 checkpoints over all groups. Between 19 and 30% of it (median, caps 650 and 700) is `decoy_CDE`, which no arm can influence, and all of that is incurred in phase C where the bet cannot yet be corrected.
- The remainder is `unrel_CDE`, which moves in steps of one disjunctive target (about 2,400 to 3,100 each). O0F at cap 700: 427, 5591, 633, 7760, 3718, 5027, 2388, 2522, 4261, 5045.
- The 8-of-10 rule therefore compares a count from 0 to 3 per seed. Ties are frequent in the legacy arms (SRF equals S0F on most seeds at cap 650).
- `bytes_peak` is a checkpoint sample after enforcement (I2 in `verdict_d.py:45` checks only that), so I2 cannot fail in a way that reveals the within-step transient.
- "Prevents recurring errors" is not measured by any endpoint. The nearest counters are the event counts. A direct measure is the number of false positives per disjunctive target after its first: O0F had 1,176 false positives on disjunctive targets in 3 runs at cap 700 (S0F 2,803), SRFP 242 in 10 runs, O0FG 125 in 10 runs.

### 5.7 Unit of replication, and who supplies what

Unit of replication for D2: the disjunctive target within a world, 3 per seed (INVALID does not separate the legacy arms), so about 30 over 10 seeds, clustered by seed. It is not the 17,000 probe predictions per checkpoint and not the 56 targets.

| Party | Supplies |
|---|---|
| Environment | Objects; a dense, noise-free label vector every step; the block structure of cores; the forced f in A to C; the 2% exceptions in C. |
| Author | Everything that wins: the weld and retract rules, the projection rule, the maximality filter, FIFO, the label order, the cell-eviction rule, Re-Pair factoring and its price list, the caps, the probe set, the endpoint and the 8-of-10 bar. Also the target names. |
| Learner | Stores what the rules produce. It chooses nothing: no admission, no eviction priority, no decision to stop storing negatives for a target that has never needed one. |
| Search procedure | None. Welding is greedy first-fit in support order. There is no search over hypotheses, encodings or policies. |
| Verifier | The runner with ground truth, the paired-wins rule, I1 and I2. No check that a contrast vanishes where the mechanism cannot act, and no check for order dependence. |

This agrees with the outside review's "the winning mechanisms are designed by the author and applied by the harness" and extends it: the losing baselines were designed by the author too.

### 5.8 The transfer question (Sprint 29 P6)

From `git show 4891c563c:comp_sprint29_abstraction/s29_p6_chronological_utility.py` and its receipt (read, not run):

- The cap is a count of 6 schemas, not bytes (`cap: int = 6`); mean bytes differ by policy from 5,152 to 5,713.
- Selection happens once, at t = 80, from past use. It is not an online eviction policy. Frequency and recency give identical numbers to the last digit (161,616.3 and 329,541.2), so they selected the same set in every lineage; they are one policy here, not two.
- Exactness is the same for every capped policy after the shift (0.9823, FIFO 0.9853). Eviction costs search ops, not correctness, because an evicted schema can be re-derived by search. In CHIASMA an evicted cell costs errors until the stream re-teaches it.
- FIFO and the "richness" prior are the cheapest capped policies after the shift (305,906 and 289,765 against about 330,000) because they keep dormant families by accident. Use-based selection is optimal while stationary and worst at the shift.

What transfers to failure memory: a stored negative is "used" only when it blocks a weld. In a converged stationary regime it is never used, so any use-based eviction (hit count, recency) will delete exactly the boundary knowledge that a return phase needs. The Kissat result in 3.2 says the fix that works in practice is an always-keep tier chosen by a static property, plus a use flag for the rest. The freeze bit in section 7 is an always-keep tier of the smallest possible size. P6 has no return phase, so it cannot say whether relearning is cheaper than retention; that is the missing measurement in both lines.

## 6. Experiments

All arms below reuse the existing runner. Costs are from measured CPU on this machine: about 4 to 5 s per run for arms that learn the disjunctions, 14 to 19 s for arms that churn, 150 to 490 s for SPFF.

### Experiment A: attribution ladder for the failure memory (replaces D2 as drafted)

Question: on the targets where a negative can act, which ingredient carries the gain: admission, projection, maximality, or true content?

Arms, all with factored P and the same cap and cell-eviction rule:
- Legacy: S0F, SRF, O0F, SXF.
- Admission: SRFP (raw, admit on false positive), O0FG (projected maximal, flagged targets only).
- Encoding at fixed admission: SPN (projected, no filter).
- Content controls matched to each winner: SXS (in-support random for O0F); SRFP-X (on a false positive store a random object with the same number of literals); SRFP-T (store the false-positive object under a different target's id); O0FG-X (in-support random masks, flagged targets only).
- Drop SPFF: 40x CPU and it lost to SRFP on 10 of 10 dev seeds at both caps.

Minimal first test (already done here on dev seeds for 7 of the 11 arms): add the three content controls for SRFP and O0FG on the 10 dev seeds at caps 650 and 700. 60 runs, under 10 CPU-minutes.

Controls and instrument checks, each must hold or every verdict is NOT_VERIFIED:
- I1 and I2 as drafted.
- I3: in the no-disjunction world (`n_unrel_disj=0`, `n_invalid_laws=1`) every arm's `err_CDE` equals S0F's on every seed.
- I4: order invariance. Process labels in an order drawn per observation from a seeded stream; a contrast counts only if it holds under that order.
- I5: report the within-step maximum of bytes, not only the checkpoint sample, and enforce the cap after every stored item.

Endpoint: errors on disjunctive targets only over C to E, and the recurrence count (false positives on a target after its first). `err_CDE` reported, not deciding. Dose: `n_unrel_disj` in {3, 8} and term sizes up to 5, so that the full boundary of the flagged targets no longer fits in the N room; that is the regime where a compact encoding could matter and O0FG could separate from SRFP.

Decisive observation: (1) SRFP or O0FG beats O0F at both caps; (2) each beats its own content counterfeit; (3) O0FG beats SRFP in the large-boundary dose. (1) without (2) means the gain is "split on refutation", not knowledge. (1) and (2) without (3) means admission is sufficient and compaction is unproven. All three would be the first evidence that a compact boundary beats selected raw failures.

Sample size: the unit is the disjunctive target, 3 or 8 per seed. Dev effects are large and nearly deterministic (0 against a median of about 4,000), so 20 fresh seeds with a bar of 15 of 20 strict wins per contrast is enough: under a fair coin the chance of 15 or more of 20 is about 2.1%, against 5.5% for 8 of 10. Derive seeds from the frozen file's hash as PREREG_D does.

Compute: 11 arms x 2 caps x 2 doses x 20 seeds = 880 runs at about 4 to 19 s, about 2.5 core-hours, plus I3 and I4 at about 0.5.

Failure modes: FP-triggered admission is exact only because labels are noise-free; a flagged-target rule is a classifier of "this target is not a conjunction" and could be said to import the answer. Report the flag's precision and recall against ground truth.

Stop rule: stop and report if I3 or I4 fails. Stop the ladder if SRFP ties its counterfeits on dev seeds; in that case do not spend fresh seeds.

Successor for a null (no admission arm beats O0F on fresh seeds): the dev result was a forking-path artifact; fall back to the order-randomised O0F against SRFO contrast as the only surviving statement and close the line.

### Experiment B: a world where the boundary has to survive (noise, boundary drift, return) with abstention scored

Question: the second half of the brief's question. PW-D cannot ask it. This needs a new world family; call it PW-R.

World changes, one at a time, each a single spec parameter:
1. Label noise: each label flipped with probability eps in {0, 0.5%, 2%}. A false positive is no longer a certificate, so FP-triggered rules can store or freeze on a lie.
2. Boundary drift at the start of D, per disjunctive target, one of: a term is added (conjunction becomes disjunction); a term is removed (a formerly correct cell becomes too general); a term loses a literal (former negatives become positives, so stored negatives become false and block valid welds).
3. Return: regimes A, B, A' with B at least 2,000 observations, where B's targets leave A's disjunctive targets unlabelled, so their negatives go unused, and A' restores them after P has been squeezed by B's new targets.

Arms: S0F, O0F, SRFP, O0FG, SUF, each with FIFO and with a kept tier (entries that have ever refused a weld are evicted last), and a content counterfeit for each.

Endpoints:
- Recurrence in A': number of welds in A' that repeat a weld already refuted in A, per arm, and errors on A's disjunctive targets over the first 500 observations of A'.
- Relearning cost: observations in A' until those errors reach 0 and stay 0.
- Damage: errors caused by a false refusal (a weld refused by a stored item that the current truth does not support), counted directly with ground truth.
- Abstention. Each probe prediction may be 1, 0 or "unknown". Rule to test: answer "unknown" when the object contains all but one literal of a cell and no stored evidence certifies that literal as necessary (a near miss has never been seen for it). Score selective error and coverage per checkpoint. Calibration check: in A and B the critical probes (core and pair present, f absent) should be answered "unknown" by a calibrated learner, because no data distinguishes the two hypotheses; the random probes should not.

Minimal first test: drift type "term loses a literal" plus eps = 0 on the 10 dev seeds, arms S0F, O0F, SRFP, SUF, cap 700. This is the one condition where a stored negative is predicted to do harm. About 40 runs, under 10 CPU-minutes after the world variant is written and unit-tested.

Controls: eps = 0 with no drift must reproduce experiment A's ordering; the kept tier against FIFO at equal bytes; a no-return control (A, B only).

Decisive observation: a failure memory "prevents recurring errors under change" if, in A', its recurrence count is lower than S0F's and lower than its counterfeit's on the bar of experiment A, and its false-refusal damage under drift type 3 is smaller than the errors it saves. For abstention: selective error at most 1% of answered critical probes in A and B with coverage of random probes at least 95%.

Sample size: 20 seeds; unit is the disjunctive target that drifts (make it 6 to 8 per world so each seed carries more than 3 units).

Compute: 10 arms x 3 noise levels x 3 drift types x 20 seeds at about 10 s is about 5 core-hours; the return condition roughly doubles stream length for another 3 to 4.

Failure modes: the world is again built by the author who knows the mechanisms; freeze the world spec before writing the arms' drift handling, and have a second seat write one adversarial drift type. Noise makes the 8-of-10 style bar noisy; use the paired difference in recurrence counts with a sign test.

Stop rule: if at eps = 0.5% every FP-triggered arm falls to S0F's level, stop B and go to its successor.

Successor for a null: evidence-count admission (admit or freeze only after k independent refutations), which is the FLORA counter mechanism, with k as the single variable.

### Experiment C (small, different in kind): is the stored boundary ever more than a function of P?

A description-length test with no learner. For each dev world, take the true terms, compute (i) bytes of exact P, (ii) bytes of the maximal-negative antichain per target over its support, (iii) bytes of the smallest set of raw negatives that refutes every weld the learner can attempt from its reachable states (enumerated for the small disjunctions). If (ii) is computable from (i) the boundary has zero conditional description length given a converged P and only pays during acquisition. Report the acquisition-time curve: bytes of N in use at each checkpoint for SRFP and O0FG against welds refused per stored byte. Decisive observation: stored bytes that are never consulted after convergence. If more than 90% of byte-observations of N are after the last refusal for that target, the right design is a store that is emptied on convergence, and the question becomes when to declare convergence. Cost: minutes. Null successor: none needed; it is an accounting check.

## 7. One unconventional alternative

Keep no negative examples. Put the failure memory on the positive cell.

SUF, as piloted (scratch arm, 30 lines, appendix): when a positive is welded into a cell, remember the literals that weld dropped (one step only). If the cell then fires on a negative and restoring those literals excludes that negative, restore them and set a freeze bit on the cell: this cell has been refuted as a generalisation target and is never welded again. Otherwise delete the cell as now. A pending undo is cleared after the cell fires on 3 positives. When a weld makes one cell more general than another cell of the same target, the more specific one is deleted. Charged: 1 + (number of dropped literals) bytes per pending undo, counted in the total. Not charged: the freeze bit and the 2-bit confirmation counter, which I placed in the unused high bits of the 2-byte support counter (support never exceeds 7,000). That is my accounting choice and should be argued over.

Dev-seed pilot: `err_CDE` equal to the uncapped optimum on 9 of 10 seeds at caps 650 and 700 (the tenth is 980 against 972); beats O0F on 10 of 10 at 600, 650 and 700; median bytes of failure state at the end of E: 0; 677 false positives on disjunctive targets in 10 runs at cap 700 against O0F's 1,176 in 3 runs.

Why it is a failure-boundary memory and a compact one: the freeze bit is a certificate that "this cell, generalised toward anything outside it, was refuted". It is the constraint derived from the failed hypothesis (as in Popper) and not the failing example. It cannot be evicted separately from the knowledge it protects, so the use-based eviction problem of 5.8 does not arise. It costs 1 bit where the maximal-negative antichain costs 16 to 250 bytes per target.

Why it may be wrong: one mislabelled negative freezes or deletes a good cell; a cell frozen while still too specific is only removed when a competitor becomes more general; and it has had one design iteration on ten seeds that I had already seen. It is testable as an arm of experiments A and B at no extra cost.

A second, further-out option, not piloted: replace storage by queries. If the learner may ask the environment for the label of one constructed object before a weld (the candidate intersection itself, padded to a full object), no negative need ever be stored. The budget would then be queries per observation instead of bytes. It needs a world interface the current code does not have.

## 8. Ranked recommendation

1. Do not freeze PREREG_D as written. On fresh seeds D2 would probably pass (the effect is real for those two baselines) and would be read as support for a compressed failure boundary and for robustness to change. Neither reading is supported: the baselines are an admit-all FIFO that keeps the wrong targets and a counterfeit that cannot act, and the change plays no part.
2. Before any fresh seeds, add four gates to the starting proposal's step 1: the no-disjunction tie (I3), label-order invariance (I4), the in-support counterfeit, and the FP-admitted raw baseline. Restrict the deciding endpoint to disjunctive targets and add a recurrence count. Charge or declare `proj_order`, `born` and the within-step transient.
3. Run experiment A (about 3 core-hours). It decides whether there is anything to confirm about compaction at all.
4. Replace the starting proposal's ratio-reversal stress test. Prediction: with the loads reversed, every failure-memory arm will have identical `decoy_CDE` and `ydep_crit_CDE` on every seed, as they do now, so the test cannot discriminate between them. Build PW-R (experiment B) instead, with noise first, because noise is what every FP-triggered scheme in this report depends on being absent.
5. Keep D1 as an instrument check and state its hidden cost: the factored P is priced and never used as the working representation.
6. Starting proposal step 4 ("does the boundary predict failures on a new family") cannot be tested in PW-D: the new family is conjunctive, so the boundary predicts nothing about it. Use the abstention assay of experiment B, which is the bet-independent version of the same idea.
7. For the Sprint 29 line: add a return phase (A, B, A) before drawing any conclusion about use-based retention, and report frequency and recency as one policy unless they select different sets.

## 9. Most important uncertainty, and what I could not verify

Most important uncertainty: whether the admission and freeze-bit results are properties of noise-free, dense, monotone supervision and nothing more. Every scheme that won in my pilot treats one false positive as proof. With label noise, with targets whose negatives can later become positives, or with disjunctions whose full boundary does not fit in the room, the ordering between selected raw failures, a projected boundary and a freeze bit could reverse. I have no data on any of those. A second-order uncertainty: all my arms were designed today after reading the dev rows and the code, on the same ten seeds, with one iteration each (two for the unconventional arm, one of which failed).

Could not verify:
- Receipt hashes. Re-run rows match dev-6 on `endpoints`, `summary`, ops and event counters, but `receipt_sha256` differs, including for the unmodified sweep. The probable cause is that `WorldSpecD.marker` (`world_d.py:54`) entered the receipt's `world.spec` in commit 5067f9628, after the dev-6 rows were written at cc43e8420 (at that commit the file has one line mentioning "marker"). I did not rebuild the old tree to confirm, because that needs a checkout.
- SPFF. Not re-run (cost); its numbers are from dev-6.
- The within-step transient of about 950 bytes for raw is derived from the code and label counts, not instrumented.
- INVALID. It behaves differently from the unrelated disjunctions (constant error across the legacy arms, zero in the admission arms). I did not investigate why beyond its boundary size.
- `insert_F` differs between my arms and O0F at cap 650 on 5 to 10 of 10 seeds; not analysed.
- The Sprint 29 script was read, not executed.
- Literature marked "snippet" or "memory" in section 3; figures and tables of the two PDFs I read as extracted text; the exact abstention rule of El-Yaniv and Wiener.
- `chiasma/tests/test_e1b.py`, `chiasma/REPORT_E1.md`, DEV_NOTES s1 to s9, `mutation.py`, `world_h3.py` and the Hestia counter-world script were not read; the E1 history is taken from the packet and the Hestia review, which I did read in full.
- During my run `git status` in the worktree began to show `M roles/Hades/journal/2026-12-21.md`. I did not write it; I ran no command that writes inside the worktree. I assume the seat's own session did.
- Worktree head. The dispatch names commit 63f647aab. At the end of my run `git rev-parse HEAD` in the worktree gave ee12d2e36, one commit later ("Hades[m1-7c3a384f]: boot + reset Sprint 0 dispatch", committed 2026-12-21T12:16:09-05:00, during my run and not by me). `git diff --name-only 63f647aab HEAD -- chiasma roles/Hestia/reviews` lists no file, so every audited file and every run used content identical to 63f647aab; the commit changes only files under roles/Hades/.

## 10. Search terms, access gaps, commands and outputs

### 10.1 Search terms (all on 2026-12-21)

1. Hirsh "version spaces" negative examples boundary set size polynomial "consistency problem" Hirsh Mishra Pitt
2. Widmer Kubat "Learning in the presence of concept drift and hidden contexts" FLORA NDES negative description set
3. El-Yaniv Wiener "On the foundations of noise-free selective classification" JMLR version space disagreement abstain
4. Cropper Morel "Learning programs by learning from failures" Popper constraints arXiv 2005.02259
5. continual learning replay buffer negative results simple baseline matches 2025 2026 memory-constrained "reservoir" "GDumb" re-evaluation
6. LLM agent memory of failures "negative" lessons reflection memory hurts OR "no improvement" evaluation 2025 2026 arXiv experience memory error propagation
7. Audemard Simon "Predicting learnt clauses quality in modern SAT solvers" LBD clause deletion IJCAI 2009
8. Mannila Toivonen "Levelwise search and borders of theories in knowledge discovery" negative border
9. Haussler 1988 "Quantifying inductive bias" version space G boundary exponential conjunctive concepts
10. Minton 1990 "Quantitative results concerning the utility of explanation-based learning" utility problem learned knowledge slows
11. "ripple down rules" exceptions Compton Jansen 1990 OR Gaines Compton 1995 "Induction of ripple-down rules" exception structure compact
12. "exception" OR "exceptions" minimum description length rule learning two-part code "default rule" exceptions encoding cost Quinlan Rivest "Inferring decision trees using the minimum description length principle"
13. Li Littman Walsh "Knows what it knows: a framework for self-aware learning" KWIK abstain "I don't know" bound
14. negative results "nogood" OR "learned clause" memory bounded forgetting policy inprocessing "clause database reduction" study 2024 2025 which clauses useful
15. Cropper Hocquette "minimal unsatisfiable" subprograms learning logic programs arXiv 2024 smaller failure explanations prune more
16. learning-augmented caching distribution shift predictions wrong robustness Lykouris Vassilvitskii "Competitive caching with machine learned advice"
17. hard example mining OR "loss-based" replay selection amplifies label noise continual learning noisy labels memory selection negative result

Search 5 returned nothing dated 2025 or 2026. Pages fetched: arxiv.org/abs/2505.16067 and its HTML v2, 2605.29463, 2610.25790, 2605.29225, 1512.00727, 1902.10486, 1402.1956, 2005.02259; ofai.at/papers/oefai-tr-94-14.pdf; cs.helsinki.fi/u/htoivone/pubs/dmkd97borders.pdf; mlanthology.org pages for Hirsh 1992 and Hirsh, Mishra, Pitt 1997; jmlr.org/papers/v11/el-yaniv10a.html; the LIPIcs SAT 2025 paper 14 HTML. Failed: link.springer.com/article/10.1007/BF00116900 (redirect to login).

### 10.2 Files written (all under the scratch directory)

`C:\Users\jcrai\AppData\Local\Temp\claude\s\029105494617\scratchpad\fable_scratch\`: `pilot.py`, `nodisj.py`, `an1.py`, `an2.py`, `an3.py`, `pdftxt.py`; outputs `smoke.jsonl`, `smoke2.jsonl`, `smoke3.jsonl`, `repro.jsonl`, `pilot.jsonl`, `pilot2.jsonl`, `nodisj.jsonl`, `official_check/rows.jsonl`, `pilot_stdout.txt`, `pilot2_stdout.txt`; `s29_p6.py.txt` (output of `git show`); `widmer.txt`, `mannila.txt` (text extracted from two downloaded PDFs); this report.

### 10.3 Commands that ran CHIASMA code, with CPU

All were run from the worktree root `F:/Prometheus-worktrees/hades-reset-2026-12-21` with `python -B`, dev seeds only. `$S` is the scratch directory. Seeds are abbreviated `910001..910010` below; the actual commands listed each seed. The scratch scripts insert the working directory into `sys.path` and import `chiasma` unchanged; new arms are subclasses defined in the scratch file.

| Run | Command | Jobs | CPU s |
|---|---|---|---|
| R0 smoke (phases shortened to 200/200/100/100/100/100) | `python -B $S/pilot.py $S/smoke.jsonl O0F,SRF,SXF,S0F,SXS,SPN,SRFP,O0FG,SZS 700 910001 4 short` | 9 | 17.4 |
| R1 reproduction | `python -B $S/pilot.py $S/repro.jsonl O0F,SRF,SXF,S0F 700 910001,910002,910003 6` | 12 | 172.8 |
| R2 pilot, one seed | `python -B $S/pilot.py $S/pilot.jsonl SXS,SPN,SRFP,O0FG,SZS 650,700 910001 6` | 10 | 107.8 |
| R0b smoke | `python -B $S/pilot.py $S/smoke2.jsonl SUF,S0F 700 910001 2 short` | 2 | 2.6 |
| R3 pilot, nine seeds | `python -B $S/pilot.py $S/pilot.jsonl SXS,SPN,SRFP,O0FG 650,700 910002..910010 6` | 72 | 752.4 |
| R4 undo-and-freeze | `python -B $S/pilot.py $S/pilot.jsonl SUF 650,700 910001..910010 6` | 20 | 84.2 |
| R0c smoke | `python -B $S/pilot.py $S/smoke3.jsonl SRFO,O0FO 700 910001 2 short` | 2 | 3.3 |
| R5 label order | `python -B $S/pilot.py $S/pilot2.jsonl SRFO,O0FO 650,700 910001..910010 6` | 40 | 516.5 |
| R6 cap 600 | `python -B $S/pilot.py $S/pilot2.jsonl SRFP,O0FG,SUF 600 910001..910010 6` | 30 | 195.8 |
| R8 unmodified sweep | `python -B -m chiasma.e1b.sweep $S/official_check 910001 --worlds D --arms O0F,SRF --caps-d 700 --pevict --procs 2` | 2 | 16.3 |
| R7 no-disjunction world | `python -B $S/nodisj.py $S/nodisj.jsonl` | 80 | 325.8 |
| Total | | 279 | 2,194.9 (0.61 core-hours) |

Read-only analysis of existing rows (`an1.py`, `an2.py`, `an3.py` and two inline scripts over `chiasma/runs/e1b-dev-6/rows.jsonl` and `e1b-dev-8/rows.jsonl`) ran no CHIASMA code and took a few seconds. Read-only git commands used: `git ls-files`, `git show 4891c563c:<path>` (to the terminal or to scratch), `git ls-tree`, `git log --format`, `git status --short`.

### 10.4 Outputs

Program stdout: R0 `jobs 9 cpu_s 17.449`; R1 `jobs 12 cpu_s 172.822`; R2 `jobs 10 cpu_s 107.824`; R0b `jobs 2 cpu_s 2.577`; R3 `jobs 72 cpu_s 752.435`; R4 `jobs 20 cpu_s 84.179`; R0c `jobs 2 cpu_s 3.311`; R5 `jobs 40 cpu_s 516.484`; R6 `jobs 30 cpu_s 195.846`; R8 `wrote 2 rows to .../fable_scratch/official_check\rows.jsonl`; R7 below.

Dev-6 decomposition by arm and cap (from `an1.py` over the committed rows; medians over 10 seeds). Columns: err_CDE, ydep_crit_CDE, decoy_CDE, unrel_CDE, remainder | bytes_peak median and max | N at end of B, N at end of E, P at end of E | welds, weld_refused, new cells, retractions, cells evicted | ops in millions, CPU s.

```
1200 O0F  | 1747 0 1747    0 0 | 1200 1200 | 614 613 585 |  376  58   91  24   0 |    4.69   5.1
1200 S0F  | 8343 0 1747 7156 0 |  628  656 |   0   0 571 | 3881 314 1000 937   0 |   39.61  16.8
1200 SPFF | 1747 0 1747    0 0 | 1200 1200 | 616 614 585 |  353  54   81  14   0 | 1257.11 488.3
1200 SRF  | 5486 0 1747 4274 0 | 1200 1200 | 624 620 575 | 2749 211  686 621   0 |   29.99  14.0
1200 SXF  | 5343 0 1747 4302 0 | 1200 1200 | 626 624 573 | 2818 179  715 651   0 |   31.67  15.9
600  O0F  | 7079 0 1747 5215 0 |  600  600 |  27  25 572 | 2835 283 1288 651 515 |   37.67  16.8
600  S0F  | 8343 0 1747 7173 0 |  599  600 |   0   0 571 | 3666 283 1432 874 502 |   44.02  18.5
600  SPFF | 7122 0 1747 5375 0 |  600  600 |  25  25 573 | 2831 206 1244 649 500 |  301.64 150.4
600  SRF  | 8343 0 1747 7173 0 |  600  600 |  24  19 571 | 3665 283 1432 875 502 |   44.09  18.6
600  SXF  | 8040 0 1747 6587 0 |  600  600 |  30  25 572 | 3442 290 1428 850 502 |   44.12  20.1
650  O0F  | 6809 0 1747 5046 0 |  650  650 |  76  74 573 | 2917 234  759 696   1 |   32.07  14.7
650  S0F  | 8343 0 1747 7156 0 |  628  646 |   0   0 571 | 3881 314 1001 937   0 |   39.61  16.8
650  SPFF | 5071 0 1747 3292 0 |  650  650 |  80  75 571 | 2246 144  588 524   0 |  377.45 182.0
650  SRF  | 7847 0 1747 6048 0 |  650  650 |  75  70 572 | 3708 319  985 922   0 |   39.59  17.1
650  SXF  | 8023 0 1747 6570 0 |  650  650 |  79  77 571 | 3778 325  996 932   0 |   39.84  18.6
700  O0F  | 5266 0 1747 3989 0 |  700  700 | 128 125 572 | 2546 190  646 583   0 |   29.25  13.8
700  S0F  | 8343 0 1747 7156 0 |  628  656 |   0   0 571 | 3881 314 1000 937   0 |   39.61  16.6
700  SPFF | 3763 0 1747 2391 0 |  700  700 | 128 125 573 | 1690 119  414 349   0 |  462.77 218.9
700  SRF  | 7560 0 1747 5681 0 |  700  700 | 125 120 572 | 3308 299  838 773   0 |   34.72  15.5
700  SXF  | 8025 0 1747 6550 0 |  700  700 | 130 127 572 | 3697 280  981 918   0 |   39.75  18.6
800  O0F  | 3735 0 1747 2363 0 |  800  800 | 226 222 576 | 1698 137  415 350   0 |   19.99  10.4
800  S0F  | 8343 0 1747 7156 0 |  628  656 |   0   0 571 | 3881 314 1000 937   0 |   39.61  16.7
800  SPFF | 2513 0 1747  685 0 |  800  800 | 227 219 579 |  835 113  215 149   0 |  679.65 294.4
800  SRF  | 7079 0 1747 5215 0 |  800  800 | 222 220 572 | 2967 233  761 697   0 |   32.21  14.7
800  SXF  | 7424 0 1747 5482 0 |  800  800 | 228 223 572 | 3359 238  857 792   0 |   35.09  16.9
```

Invariance over the 250 dev-6 rows (rows whose value differs from S0F's at the same cap and seed): `decoy_CDE` 0; `ydep_crit_CDE` 0; `bet_B_decoy_crit` 0; `recovery_obs` 0; `insert_F` 17; `revise_DE` 137; `bet_B` 121. Rows with nonzero `err_CDE - decoy_CDE - unrel_CDE`: 0.

Reproduction (R1, R8): for all 12 R1 rows `err_CDE`, `unrel_CDE`, `ops_total`, `bytes_peak`, the phase-F event counters and `world_sha256` equal the dev-6 row; `receipt_sha256` differs in all 12. R8: `O0F 700 910001 receipt_sha256 equal: False, endpoints equal: True, summary equal: True`; same for SRF.

Per-target errors on random probes over C to E (R1, cap 700; `*` marks a disjunctive target):

```
seed 910001  O0F {INVALID*: 427}
             SRF {INVALID*: 427, U00*: 2414, U02*: 2481}   SXF and S0F identical to SRF
seed 910002  O0F {INVALID*: 608, U00*: 1009, U01*: 1829, U02*: 2145}
             SRF, SXF, S0F {INVALID*: 655, U00*: 1005, U01*: 1832, U02*: 2150}
seed 910003  O0F {INVALID*: 633}
             SRF {INVALID*: 633, U01*: 3076}
             SXF, S0F {INVALID*: 633, U00*: 2284, U01*: 3076, U02*: 2300}
```

Uncapped (dev-8 rows): O0 and O0F `err_CDE` equal on 10/10; values 1977, 2397, 1367, 1003, 1582, 1774, 1742, 1903, 972, 1752; `unrel_CDE` 0 on all; N at the end of E 12,586 to 17,979 bytes.

Per-seed `err_CDE`, seeds 910001 to 910010 in order (legacy arms from dev-6; scratch arms from R2 to R6):

```
cap 650
O0F   4818 8023 4300 8632 7686 6779  7502 4425 5272 6840
S0F   7299 8039 9660 8648 7686 9051 10470 7657 8008 9549
SRF   7299 8039 7360 8648 7686 9051 10470 7657 8008 6860
SXF   7299 8039 7360 8648 7686 9051 10470 7657 8008 9549
SPFF  4818 8036 2000 5391 5325 6782  4113 4425 3003 6816
SXS   7307 6207 7376 5391 3324 9051  4113 6229 5747 6860
SPN   7299 8039 5076 8648 7686 6790  7502 4425 3011 6860
SRFO  7299 8030 5034 5391 5717 6817  7424 6273 7974 6831
O0FO  2411 8052 2004 3375 5325 6722  4134 4480 4215 6852
SRFP  1977 2397 1367 1031 1582 1774  1746 1903  972 1752
O0FG  1977 2935 1367 1003 1582 1774  1742 1903  972 1752
SUF   1977 2397 1367 1003 1582 1774  1742 1903  980 1752
cap 700
O0F   2404 7988 2000 8763 5300 6801  4130 4425 5233 6797
S0F   7299 8039 9660 8648 7686 9051 10470 7657 8008 9549
SRF   7299 8039 5076 8648 5717 9051  7463 7657 8008 6860
SXF   7299 8039 9660 8648 7642 9020 10362 4425 8012 6861
SPFF  2404 7985 2000 3375 3290 4489  4152 4480 2969 6776
SXS   2404 6207 7376 3354 4265 9051  2345 2590 5745 4718
SPN   4877 8047 5006 8786 7561 6777  5562 4425 2961 6794
SRFO  2404 7946 5062 5472 5663 6797  5524 6228 5231 6835
O0FO  2411 8052 2004 3375 3296 6722  4134 4480 2980 4505
SRFP  1977 2397 1367 1003 1582 1774  1746 1903  972 1752
O0FG  1977 2397 1367 1003 1582 1774  1742 1903  972 1752
SUF   1977 2397 1367 1003 1582 1774  1742 1903  980 1752
cap 600
O0F (dev-6)  7299 8039 5076 8644 5718 6790 7464 7657 5747 6860
SRFP         1977 2397 1367 1003 2190 1774 2351 1903  972 1752
O0FG         1977 3004 1367 1003 1582 1774 1742 1903  972 2440
SUF          1984 2397 1367 1419 1582 1774 1798 2175 1010 1752
```

Maximum `bytes_peak` equals the cap or less in every scratch row (SUF 648 and 685; the others at the cap). `decoy_CDE` equals S0F's on every scratch row.

Paired strict wins out of 10 (ties in brackets), cap 650 then cap 700:

```
O0F  > SRF   9 (1)   9 (0)        O0F  > SXF   9 (1)   8 (1)
O0F  > SXS   6 (0)   3 (1)        SXS  > O0F   4       6
SXS  > S0F   8 (1)   9 (1)        O0F  > SPN   6 (3)   6 (1)
SPN  > SRF   5 (5)   7 (0)        SRFO > SRF   9 (1)  10 (0)
O0F  > SRFO  6 (0)   5 (1)        SRFO > O0F   4       4
O0FO > O0F   7 (0)   5 (0)        O0FO > SRFO  8 (0)   8 (0)
SRFP > O0F  10      10            O0FG > O0F  10      10
SUF  > O0F  10      10            SRFP > SPFF 10      10
SRFP > O0FG  1 (7)   0 (9)        O0FG > SRFP  2 (7)   1 (9)
SUF  > SRFP  2 (7)   1 (8)        SUF  > S0F  10      10
```

Memory-caused weld refusals and false positives, summed over the runs of each cell (R1 to R6). "conj" is all non-disjunctive targets.

```
arm  cap  runs  refusals disj / conj   false positives disj / conj   N entries at end of F by group
O0F  700   3     301 / 0               1176 / 0                      ydep 39, others 0
SRF  700   3      59 / 0               2234 / 0                      raw store holds only Z* targets
SXF  700   3      42 / 0               2794 / 0                      ydep 42
S0F  700   3       0 / 0               2803 / 0                      none
SXS  700  10     909 / 20              4766 / 0                      ydep 99
SPN  700  10    1022 / 0               6659 / 0                      ydep 151, unrel 1
SRFO 700  10     959 / 0               6286 / 0                      raw store holds U* and INVALID
O0FO 700  10    1186 / 0               3831 / 0                      ydep 109, unrel 23, unrel* 18, invalid 6
SRFP 700  10     548 / 0                242 / 0                      raw store holds U* and INVALID
O0FG 700  10     386 / 0                125 / 0                      unrel* 71, invalid 50
SUF  700  10       0 / 0                677 / 0                      none
```

Bytes for seed 910001 at cap 700, (P, N) at the end of A, B, E: O0F (408, 289), (572, 127), (578, 120); SRF (413, 276), (570, 126), (562, 128). Median failure-state bytes (N + U) at the end of E, cap 700: SRFP 39, O0FG 113, SUF 0; median P 585.5 for all three. Median `revise_DE` at cap 700: SRFP 0, O0FG 0, SUF 0, O0F 2779.5.

SZS (dropped): seed 910001, cap 700 `err 7962 unrel 49 decoy 7913 p_evicted 687`; cap 650 `err 10520 unrel 49 decoy 10471 p_evicted 2740`.

R7, the no-disjunction world, full stdout:

```
jobs 80 cpu_s 325.777 disjunctive targets per world [0]
650 S0F err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 620 med P 561 med N 0 ops M 2.91
650 SRF err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 650 med P 561 med N 80 ops M 2.92
650 O0F err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 650 med P 561 med N 88 ops M 3.13
650 SXF err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 650 med P 561 med N 88 ops M 3.18
700 S0F err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 620 med P 561 med N 0 ops M 2.91
700 SRF err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 700 med P 561 med N 128 ops M 2.92
700 O0F err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 700 med P 561 med N 138 ops M 3.23
700 SXF err_CDE [1893, 1729, 1410, 944, 1514, 1779, 1767, 1979, 1398, 1782] identical to S0F on 10 /10 | unrel_CDE sum 0 retract sum 0 p_evicted sum 0 max peak 700 med P 561 med N 136 ops M 3.3
```

(The "ops M" column in R7 is the sum over 10 seeds divided by 10^7, i.e. the mean in millions.)

Sprint 29 P6 receipt values read from `git show 4891c563c:comp_sprint29_abstraction/receipts/S29_P6_CHRONOLOGICAL_UTILITY_RECEIPT.json`: they match the packet's table; frequency and recency rows are identical in every field shown (161616.3, 139116.3, 0.9915, 329541.2, 284541.2, 0.9823, 491060.8, 5403.2, 96.8).

### 10.5 Appendix: scratch scripts (verbatim)

The two scripts that define and run the scratch arms follow. They import the CHIASMA modules unchanged.

`pilot.py`:

```python
"""Scratch-side diagnostic harness (Fable 5.2 study). Imports the CHIASMA code unchanged.
Run from the worktree root:  python -B <scratch>/pilot.py <out.jsonl> <arms> <caps> <seeds> [procs] [short]
Dev seeds 910001-910010 only. Writes only to the out path given (scratch).
"""
import json, os, sys, time
sys.path.insert(0, os.getcwd())
sys.dont_write_bytecode = True
from multiprocessing import Pool
from chiasma.e1b import arms as arms_mod, run as run_mod
from chiasma.e1b.arms import E1bOrganism
from chiasma.e1b.world_d import WorldSpecD, make_world_d
from chiasma.organisms import Cell
from chiasma.world import popcount, bits

DEV = set(range(910001, 910011))
K_STABLE = 4
F = dict(consolidate=False, seams="none", factor=True)


class Pilot(E1bOrganism):
    ARMS = dict(E1bOrganism.ARMS,
                SXS=dict(neg="proj_insup", **F),    # counterfeit: random k bits drawn INSIDE the support
                SPN=dict(neg="proj_nomax", **F),    # projected bits, FIFO, NO maximality/subsumption filter
                SRFP=dict(neg="raw_fp", **F),       # raw whole objects, admitted only when they caused a false positive
                O0FG=dict(neg="proj_gated", **F),   # projected maximal shadow, only for targets that have had a false positive
                SZS=dict(neg="none", stable=True, **F),
                SUF=dict(neg="none", undo=True, **F),
                SRFO=dict(neg="raw", ulast=True, **F),   # SRF, but U*/INVALID labels processed last in each observation
                O0FO=dict(neg="proj", ulast=True, **F))  # O0F, same order change    # no stored negatives: one-step weld undo + freeze bit on refutation  # no failure memory; welds refused into cells stable for K fires

    def __init__(self, arm, m, cap, seed=0, pevict=False):
        super().__init__(arm, m, cap, seed, pevict)
        self.stable = bool(self.ARMS[arm].get("stable"))
        self.flag = set()
        self.undo = bool(self.ARMS[arm].get("undo"))
        self.refuse_by = {}      # weld refusals caused by failure memory, per target
        self.fp_by = {}
        self.subsumed = 0

    def observe(self, x, labels):
        if not self.ARMS[self.arm].get("ulast"):
            return super().observe(x, labels)
        self.t += 1
        self._update_imp(x)
        for name in sorted(labels, key=lambda n: (n[0] in "UI", n)):
            if name not in self.tid:
                self.tid[name] = len(self.tid)
                self.cells[name] = []
            self._learn(name, x, labels[name])
        self._enforce_cap()

    # -- instrumentation + raw_fp weld test
    def _weld_ok(self, name, inter):
        if self.neg == "raw_fp":
            tid, ok = self.tid[name], True
            for t, n in self.raw:
                self.ops += 1
                if t == tid and inter & n == inter:
                    ok = False
                    break
        else:
            ok = super()._weld_ok(name, inter)
        if not ok:
            self.refuse_by[name] = self.refuse_by.get(name, 0) + 1
        return ok

    def _insert_max(self, name, n):
        lst = self.proj.setdefault(name, [])
        for e in lst:
            self.ops += 1
            if n & e == n:
                return
        keep = [e for e in lst if e & n != e]
        self.ops += len(lst)
        if len(keep) != len(lst):
            dropped = set(lst) - set(keep)
            self.proj_order = [(nm, e) for nm, e in self.proj_order if not (nm == name and e in dropped)]
        keep.append(n)
        self.proj[name] = keep
        self.proj_order.append((name, n))
        self.events["neg_stored"] += 1

    def _support(self, name):
        s = 0
        for c in self.cells[name]:
            s |= c.premise if c.anchor is None else c.anchor
        return s

    def _store_negative(self, name, x):
        if self.neg == "raw_fp":
            return
        if self.neg == "proj_gated":
            if name in self.flag:
                super()._store_negative(name, x)
            return
        if self.neg in ("proj_nomax", "proj_insup"):
            support = self._support(name)
            n = x & support
            if not n:
                return
            if self.neg == "proj_nomax":
                self.proj.setdefault(name, []).append(n)
                self.proj_order.append((name, n))
                self.events["neg_stored"] += 1
                return
            k = popcount(n)
            n = sum(1 << b for b in self.rng.sample(bits(support), k))
            self._insert_max(name, n)
            return
        super()._store_negative(name, x)

    def _on_fp(self, name, x, fired):
        self.fp_by[name] = self.fp_by.get(name, 0) + 1
        if self.neg == "raw_fp":
            self.raw.append((self.tid[name], x))
            self.events["neg_stored"] += 1
        if self.neg == "proj_gated":
            self.flag.add(name)
            Organism_store(self, name, x)
        if self.undo:
            cells = self.cells[name]
            for c in fired:
                if c.undo and (c.undo & ~x):   # restoring the dropped literals excludes this negative
                    c.premise = c.anchor = c.premise | c.undo
                    c.undo, c.frozen = 0, True
                    self.events["repair"] += 1
                else:
                    cells.remove(c)
                    self.events["retract"] += 1
            return
        super()._on_fp(name, x, fired)

    def _maybe_consolidate(self, c):
        if not self.undo:
            return super()._maybe_consolidate(c)
        if c.undo:                             # called when the cell fires on a positive
            c.conf += 1
            if c.conf >= 3:
                c.undo = 0

    def nbytes(self):
        b = super().nbytes()
        if self.undo:
            u = sum(1 + popcount(c.undo) for cells in self.cells.values() for c in cells if c.undo)
            b = dict(b, U=b["U"] + u, total=b["total"] + u)
        if self.flag:
            b = dict(b, N=b["N"] + len(self.flag), total=b["total"] + len(self.flag))
        return b

    # -- SZS: positive-evidence abstention. support = fires since the cell last changed.
    def _on_fn(self, name, x):
        if self.undo:
            cells = self.cells[name]
            for c in sorted(cells, key=lambda c: (-c.support, c.born)):
                if c.frozen:
                    continue
                self.ops += 1
                inter = c.anchor & x
                if inter:
                    c.undo, c.conf = c.premise & ~inter, 0
                    c.anchor = c.premise = inter
                    c.support += 1
                    self.events["weld"] += 1
                    for d in list(cells):
                        self.ops += 1
                        if d is not c and d.premise & inter == inter:
                            cells.remove(d)
                            self.subsumed += 1
                    return
                self.events["weld_refused"] += 1
            cells.append(SCell(x, self.t))
            self.events["new_cell"] += 1
            return
        if not self.stable:
            return super()._on_fn(name, x)
        cells = self.cells[name]
        for c in sorted(cells, key=lambda c: (-c.support, c.born)):
            if c.support > K_STABLE:
                continue                       # stable cell: refuse to generalise it
            self.ops += 1
            inter = c.anchor & x
            if inter:
                c.anchor = c.premise = inter
                c.support = 1
                self.events["weld"] += 1
                for d in list(cells):          # drop cells the welded cell now implies
                    self.ops += 1
                    if d is not c and d.premise & inter == inter:
                        cells.remove(d)
                        self.subsumed += 1
                return
            self.events["weld_refused"] += 1
        cells.append(Cell(x, self.t))
        self.events["new_cell"] += 1


class SCell(Cell):
    __slots__ = ("undo", "conf", "frozen")

    def __init__(self, x, born):
        super().__init__(x, born)
        self.undo, self.conf, self.frozen = 0, 0, False


def Organism_store(org, name, x):
    from chiasma.organisms import Organism
    Organism._store_negative(org, name, x)


def job(args):
    arm, cap, seed, short = args
    assert seed in DEV
    spec = WorldSpecD(phase_len=(("A", 200), ("B", 200), ("C", 100), ("D", 100), ("E", 100), ("F", 100))) if short else WorldSpecD()
    w = make_world_d(spec, seed)
    holder, pt = {}, {}
    disj = [t for t in w.targets if t.group in ("unrel", "invalid")]

    def mk(a, m, c, s=0, pe=False):
        holder["org"] = Pilot(a, m, c, s, pe)
        return holder["org"]

    orig_score = run_mod._score

    def score(org, w_, prb, phase):
        out = orig_score(org, w_, prb, phase)
        if phase in ("C", "D", "E"):
            q0 = org.ops
            for fam, x in prb:
                if fam != "random":
                    continue
                if w_.invalid.holds(x):
                    ts = [w_.invalid]
                else:
                    ts = disj
                for t in ts:
                    if org.predict(x, t.name) != int(t.holds(x)):
                        key = t.name + ("*" if len(t.terms) > 1 else "")
                        pt[key] = pt.get(key, 0) + 1
            org.ops = q0
        return out

    arms_mod.make, run_mod._score = mk, score
    t0 = time.process_time()
    r = run_mod.run(w, arm, cap, pevict=True)
    cpu_ms = int((time.process_time() - t0) * 1000)
    org = holder["org"]
    e = r["endpoints"]
    grp = {t.name: t.group + ("*" if len(t.terms) > 1 else "") for t in w.targets}
    ref_g, fp_g = {}, {}
    for n, v in org.refuse_by.items():
        ref_g[grp[n]] = ref_g.get(grp[n], 0) + v
    for n, v in org.fp_by.items():
        fp_g[grp[n]] = fp_g.get(grp[n], 0) + v
    rawnames = sorted({n for n, i in org.tid.items() for t, _x in org.raw if t == i})
    projn = {}
    for n, lst in org.proj.items():
        if lst:
            projn[grp[n]] = projn.get(grp[n], 0) + len(lst)
    return {"arm": arm, "cap": cap, "seed": seed, "short": short, "cpu_ms": cpu_ms,
            "world_sha256": r["world_sha256"], "receipt_sha256": r["receipt_sha256"],
            "err_CDE": e["err_CDE"], "ydep_crit_CDE": e["ydep_crit_CDE"], "decoy_CDE": e["decoy_CDE"],
            "unrel_CDE": e["unrel_CDE"], "bet_B": e["bet_B"], "revise_DE": e["revise_DE"], "insert_F": e["insert_F"],
            "bytes_peak": e["bytes_peak"], "bytes_end_E": e["bytes_end"]["E"], "ops_total": e["ops_total"],
            "events_F": e["events_phase"]["F"], "summary_cells": r["summary"]["cells"],
            "per_target_err_CDE_rand": dict(sorted(pt.items())),
            "refusals_by_group": ref_g, "fp_by_group": fp_g, "raw_targets_at_end": rawnames,
            "proj_entries_by_group_at_end": projn, "flags": len(org.flag), "subsumed": org.subsumed}


if __name__ == "__main__":
    out, arms_, caps, seeds = sys.argv[1], sys.argv[2].split(","), [int(c) for c in sys.argv[3].split(",")], [int(s) for s in sys.argv[4].split(",")]
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    short = len(sys.argv) > 6 and sys.argv[6] == "short"
    assert out.replace("\\", "/").find("fable_scratch") >= 0
    jobs = [(a, c, s, short) for a in arms_ for c in caps for s in seeds]
    tot = 0
    with Pool(procs) as pool, open(out, "a", encoding="utf-8", newline="\n") as fh:
        for row in pool.imap_unordered(job, jobs):
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
            tot += row["cpu_ms"]
    print("jobs", len(jobs), "cpu_s", tot / 1000.0)
```

`nodisj.py`:

```python
"""Falsification check: PW-D with NO disjunctive targets (n_unrel_disj=0, n_invalid_laws=1). Existing code only.
python -B <scratch>/nodisj.py <out.jsonl>   (from the worktree root)"""
import json, os, sys, time
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
from multiprocessing import Pool
from chiasma.e1b.run import run
from chiasma.e1b.world_d import WorldSpecD, make_world_d

def job(a):
    arm, cap, seed = a
    assert 910001 <= seed <= 910010
    w = make_world_d(WorldSpecD(n_unrel_disj=0, n_invalid_laws=1), seed)
    t0 = time.process_time(); r = run(w, arm, cap, pevict=True); e = r["endpoints"]
    return {"arm": arm, "cap": cap, "seed": seed, "err_CDE": e["err_CDE"], "unrel_CDE": e["unrel_CDE"], "decoy_CDE": e["decoy_CDE"],
            "bytes_peak": e["bytes_peak"], "P_end_E": e["bytes_end"]["E"]["P"], "N_end_E": e["bytes_end"]["E"]["N"], "p_evicted": e["events_phase"]["F"]["p_evicted"],
            "weld_refused": e["events_phase"]["F"]["weld_refused"], "retract": e["events_phase"]["F"]["retract"], "ops": e["ops_total"],
            "n_disj_targets": sum(1 for t in w.targets if len(t.terms) > 1), "cpu_ms": int((time.process_time() - t0) * 1000)}

if __name__ == "__main__":
    assert "fable_scratch" in sys.argv[1].replace("\\", "/")
    jobs = [(a, c, s) for a in ("S0F", "SRF", "O0F", "SXF") for c in (650, 700) for s in range(910001, 910011)]
    rows = []
    with Pool(6) as p, open(sys.argv[1], "w", newline="\n") as fh:
        for r in p.imap_unordered(job, jobs):
            fh.write(json.dumps(r, sort_keys=True) + "\n"); rows.append(r)
    print("jobs", len(rows), "cpu_s", sum(r["cpu_ms"] for r in rows) / 1000.0, "disjunctive targets per world", sorted(set(r["n_disj_targets"] for r in rows)))
    for cap in (650, 700):
        by = {(r["arm"], r["seed"]): r for r in rows if r["cap"] == cap}
        for arm in ("S0F", "SRF", "O0F", "SXF"):
            v = [by[(arm, s)] for s in range(910001, 910011)]
            print(cap, arm, "err_CDE", [x["err_CDE"] for x in v], "identical to S0F on", sum(1 for s in range(910001, 910011) if by[(arm, s)]["err_CDE"] == by[("S0F", s)]["err_CDE"]), "/10",
                  "| unrel_CDE sum", sum(x["unrel_CDE"] for x in v), "retract sum", sum(x["retract"] for x in v), "p_evicted sum", sum(x["p_evicted"] for x in v), "max peak", max(x["bytes_peak"] for x in v), "med P", sorted(x["P_end_E"] for x in v)[5], "med N", sorted(x["N_end_E"] for x in v)[5], "ops M", round(sum(x["ops"] for x in v) / 1e7, 2))
```
