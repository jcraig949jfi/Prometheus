# Prometheus Sprint 12 — Pre-Registered Experimental Contract

**Status:** PRE-REGISTERED CONTRACT — OFFLINE INFRASTRUCTURE ONLY (**`$0.00` PAID LLM SPEND AUTHORIZED YET**)  
**Branch:** `sprint12/failure-observatory-contract`  
**Date:** 2026-11-29  
**Stop Gate:** No paid LLM proposal batches may execute until (1) all offline instrumentation, enforced timing, benchmark headroom, neutrality linter, and verifier tests pass, AND (2) the user explicitly authorizes a dollar spending cap.

---

## 1. Research Objective & Primary Falsifiable Questions

Transform Prometheus's exact-verification pipeline into a controlled experimental apparatus that can **falsifiably distinguish**:
1. Prompt-supplied mathematical implementation (`GUIDED_POSITIVE`),
2. Format/context-length placebo effects (`SHUFFLED_CONTROL`),
3. Unguided model prior knowledge (`API_ONLY`), and
4. Failure-trace-grounded structural inference (`FAILURE_GROUNDED`).

### Explicit Null Hypotheses (Pre-Registered)

- **`H0_1` (Failure-Grounded vs. API-Only):** On the sealed $\mathbb{F}_2$ test suite (`N_test = 40`), proposals from `FAILURE_GROUNDED` do not achieve lower median rank than `API_ONLY` at matched externally enforced wall-clock deadlines (tested at both proposal level across `K` independent proposals and task level via selected validation winners).
- **`H0_2` (Failure-Grounded vs. Shuffled Control):** On `N_test = 40`, proposals from `FAILURE_GROUNDED` do not achieve lower median rank than `SHUFFLED_CONTROL` (ruling out prompt-length / trace-formatting placebo effects).
- **`H0_3` (Discovery vs. Strong Published Baselines):** The validation-selected `FAILURE_GROUNDED` solver does not beat the stronger of `KM2023_REF` and `AIH2024_ADAPTIVE` on `N_test = 40` at matched externally enforced wall-clock deadlines.
- **`H0_S8` (Parallel Sprint 8 Attribution):** On disjoint `{CNOT, T, S, Z}` phase-polynomial circuits (`n = 8..12`), specifying the `RM(n-4, n)` 4-flat family while withholding the greedy iterative doubling heuristic (`FAMILY_ONLY`) does not produce higher T-reduction than `UNGUIDED_NO_FAMILY` or match `EXPLICIT_GUIDED_DOUBLING`.

---

## 2. Four-Arm Attribution Design (Priority 2)

Every arm uses the **exact same**:
- Foundation model (single fixed model ID across all 4 arms, 100% tool-less `--tools ""` in an empty temporary working directory),
- Primitive API (`na, nb, nc, init_terms, seed, reduce_terms, flip_pair, plus_split, submit_best, rem_time_sec`) with **complete parent signatures** (fixing Sprint 11 Phase C H2),
- Output JSON schema,
- **Fixed uniform compilation-repair policy:** Every proposal failing JSON parsing, AST safety, or smoke execution receives **at most `R_repair = 1` automated error-message-only syntax repair call** (applied identically across all 4 arms; no mathematical hints in repair prompts; both initial and repaired attempts logged permanently),
- Externally enforced wall-clock evaluation budget (`1.00s`/run per task, 3-seed median per distinct task, hard process kill at `+0.25s` grace).

| Arm | Prompt Contents | Role in Design |
|---|---|---|
| **A. `API_ONLY`** | Problem statement, primitives, exact verifier contract, parent signatures. Zero strategy hints, zero traces. | Unguided model-prior baseline |
| **B. `FAILURE_GROUNDED`** | Everything in A + deterministic neutral failure traces (`s12_failure_trace_v1`) from `DEV` stalled runs. Zero interpretations or named techniques. | Treatment arm |
| **C. `SHUFFLED_CONTROL`** | Everything in A + deliberately shuffled / non-informative traces matched in exact JSON schema and within `±5%` byte size of B. | Formatting / token-length placebo control |
| **D. `GUIDED_POSITIVE`** | Everything in A + explicit mathematical strategy guidance (e.g., GF(2) slice-rank compression, multi-step lookahead, adaptive restarts). | Positive control verifying harness sensitivity |

### Strict Separation of Selection vs. Confirmation
1. **Proposal Generation:** Generate `K` independent proposals per arm (`K = 16` primary tier; `K = 12` budget tier) with distinct RNG seeds / independent stateless calls.
2. **Development Screening (`DEV`, `N = 24`):** Evaluate all valid proposals on `DEV`; use `DEV` traces only to feed `FAILURE_GROUNDED` (never `VAL` or `SEALED_TEST`!).
3. **Candidate Selection (`VAL`, `N = 24`):** Select the single pre-registered winner per arm strictly by lowest total 3-seed-median rank on `VAL` (ties broken by mean wall-clock time, then deterministic proposal ID).
4. **Sealed Final Confirmation (`SEALED_TEST`, `N = 40`):** Evaluate (a) **all valid proposals** (for proposal-level distribution comparison across `K` independent draws, eliminating winner's-curse selection bias!) AND (b) the **single `VAL`-selected winner per arm** (for paired task-level comparison on untouched `SEALED_TEST`). `SEALED_TEST` is never inspected, traced, or used for selection.

---

## 3. Statistical Analysis Plan

- **Primary Proposal-Level Endpoint (Eliminates Selection Bias):** Mean and median sealed-test total rank across all `K` independent proposals per arm (assigning a pre-registered worst-case penalty equal to `base_rank` for unrecoverable compile failures so invalid proposals cannot be dropped silently; also reporting valid-only sensitivity analysis). Tested via two-sided Mann–Whitney U and permutation test (`10,000` resamples) across the `K` independent proposals per arm.
- **Primary Task-Level Endpoint (Selected Winners on Untouched Sealed Test):** Paired two-sided Wilcoxon signed-rank test and exact two-sided sign test over `N_test = 40` distinct tensors (each tensor scored by the median of 3 fixed seeds `{0, 1, 2}` — repeated seeds NEVER counted as independent tasks!).
- **Multiplicity Correction:** Holm–Bonferroni family-wise error correction across the 3 primary confirmatory contrasts (`B vs A`, `B vs C`, `B vs max(KM2023, AIH2024)`) at family-wise `alpha = 0.05`. All secondary/exploratory subgroup contrasts explicitly labeled exploratory.
- **Complete Failure Accounting:** Every schema failure, repair attempt, runtime exception, verifier rejection, and hard timeout kill is preserved in the ledger and reported in the summary table.

---

## 4. Benchmark Specification (`s12_benchmarks.py` — Priority 3)

All suites stay in $\mathbb{F}_2$ initially with **0 tensor-mask overlap** across `CALIBRATION`, `DEV`, `VAL`, `SEALED_TEST`, Sprint 10, and Sprint 11:

1. **Certified-Optimum Calibration Set (`N = 6`):**
   - Classic matmul tensors with published proven optimum $\mathbb{F}_2$ ranks: `2×2×2` (`rank* = 7`, Winograd 1971), `2×2×3` (`rank* = 11`, Hopcroft–Kerr 1971), `2×2×4` (`rank* = 14`, Hopcroft–Kerr 1971), plus 3 basis-transformed diagonal tensors (`3×3×3`, `4×4×4`, `5×5×5`, ranks `3, 4, 5`) whose exact minimum rank is independently certified via exact mode-0 flattening lower bound (`flattening_rank == witness_rank`).
2. **Unsaturated Hard Splits (`DEV = 24`, `VAL = 24`, `SEALED_TEST = 40`):**
   - Dimensions: `8×8×8`, `9×9×9`, `10×10×10` in `DEV`/`VAL`, plus **held-out rectangular & higher dimensions** (`7×9×10`, `8×10×11`, `9×9×10`, `10×10×10`) in `SEALED_TEST`.
   - Construction: Explicit verified witness decompositions (`witness_rank_upper_bound`, explicitly NEVER equated with `rank*(T)`) across structurally diverse families (dense random witnesses, block-structured witnesses, shared-subspace witnesses) paired with **diverse starting decompositions** (canonical entry expansion AND rank-inflated randomized starting schemes via random flips/Plus/subspace embeddings).
   - **Pre-Registration Headroom Requirement:** Verified offline that both `KM2023_REF` and `AIH2024_ADAPTIVE` sit substantially above `witness_rank_upper_bound` at `0.50s–1.00s` enforced wall time (eliminating Sprint 11's near-witness ceiling).

---

## 5. Neutral Failure-Landscape Telemetry Schema (`s12_observatory.py` — Priority 1)

Immutable versioned schema `s12_failure_trace_v1`:
- **Run Metadata:** `trace_id`, `schema_version`, `task_id`, `dims`, `baseline_name`, `seed`, `time_limit_sec`, `init_rank`, `final_best_rank`, `witness_gap_hidden = True` (witness rank is NEVER exposed to models!).
- **Observable Stall Snapshots & Trajectory:** `elapsed_wall_sec`, `elapsed_cpu_sec`, `total_ops`, `stagnation_steps`, `stagnation_wall_sec`, `state_hash`, `cycle_revisits`, `current_rank`, `best_rank`, `flip_degree`, `mode_flip_degrees` (`[d0, d1, d2]`), `mode_unique_factors` (`[u0, u1, u2]`), `mode_max_bucket` (`[m0, m1, m2]`), `factor_freq_summary` (top-k frequencies & entropy per mode), `transition_counts` (`flips_attempted`, `flips_reduced`, `flips_rank_preserving`, `plus_attempted`, `plus_succeeded`, `restarts`), `available_move_delta`, and `rank_trajectory` (sampled checkpoints).
- **Automated Neutrality Linter (`assert_neutral_telemetry`):** Deterministically fails if any model-facing telemetry JSON contains forbidden strategy/hint terms (`gf2`, `rref`, `slice_rank`, `lookahead`, `xor_triangle`, `gauss`, `strassen`, `laderman`, `todd`, `flat_kick`, etc.).

---

## 6. Autonomous Conjecture Verification & Provenance (`s12_conjecture_verifier.py` — Priorities 4 & 5)

- **Conjecture Submission Contract:** Model outputs must contain `observation_trace_ids`, `hypothesis_statement`, `formal_predicate_source`, `unseen_predictions`, `counterexample_search_spec`, and optional `candidate_modification_spec`.
- **Strict 5-State Verifier Taxonomy:** Every hypothesis is independently tested offline and classified strictly as:
  - `FALSIFIED` (explicit verified counterexample witness attached),
  - `EMPIRICALLY_SUPPORTED` (survived systematic + randomized checks without counterexample; explicitly NOT a proof),
  - `FINITE_DOMAIN_EXHAUSTIVE` (exhaustively verified over every element of a stated finite domain),
  - `PROVEN` (ONLY assignable when backed by an independently machine-checked proof certificate, e.g., Z3 UNSAT / Lean 4 kernel check — NEVER assignable from randomized tests),
  - `UNRESOLVED` (timeout, invalid predicate, or inconclusive search).
- **Provenance Graph (`ProvenanceLedger`):** SHA-256 hash-linked DAG connecting `trace_id → prompt_sha256 → hypothesis_id → source_sha256 → verifier_receipt_sha256 → benchmark_receipt_sha256`.
- **4-Way Novelty Classification (Priority 5):** Every surviving mechanism is audited against the 2023–2026 tensor-search literature (`KM-2023`, `AIH-2024`, `Moosbauer-Poole-2025`, `Kauers-Wood-2025`, `Khoruzhii-2025`, `AlphaEvolve-2025`) and classified as `PROMPT_SUPPLIED`, `LITERATURE_OR_MODEL_RETRIEVED`, `NOVEL_COMBINATION`, or `UNIDENTIFIED_CANDIDATE`.

---

## 7. Parallel Small Experiment — Sprint 8 `g2_flat_kick` Attribution

- **Suite:** Fresh disjoint `{CNOT, T, S, Z}` phase-polynomial circuits (`n = 8..12`, `N_val = 20`, `N_test = 40`, `0` overlap with Sprints 7–9).
- **Three Arms (`K = 12` independent proposals per arm, same fixed 1-retry repair policy):**
  1. `S8_UNGUIDED`: Phase-polynomial API + exact `Z/8Z` verifier only (no mention of `RM(n-4, n)` 4-flats or doubling).
  2. `S8_FAMILY_ONLY`: Specifies the `RM(n-4, n)` weight-15/16 4-flat family mathematically, while strictly withholding the greedy iterative doubling majority-voting heuristic.
  3. `S8_EXPLICIT_GUIDED`: Explicitly supplies both the 4-flat family and the greedy iterative doubling heuristic.
- **Reporting Rule:** Reported strictly as a separate phase-polynomial attribution result, never conflated with $\mathbb{F}_2$ tensor discovery.

---

## 8. Estimated Compute & LLM Cost (Awaiting Explicit Spend Authorization)

Based on Sprint 11 measured pricing (`$2.26` for 8 Opus proposal calls ≈ `$0.28`/call; conservatively budgeted at `$0.40`/call to accommodate longer trace contexts and up to 1 syntax-repair retry at ~35% trigger rate):

| Budget Tier | Main 4-Arm $\mathbb{F}_2$ Experiment | Conjecture Loop Batch | Parallel Sprint 8 (3 Arms) | Total Max LLM Calls | **Estimated Cost (USD)** | Local Wall-Clock Compute (Offline Eval) |
|---|---|---|---|---:|---:|---:|
| **Tier 0 (Current)** | Offline infrastructure, baselines, traces, verifier & unit tests | Offline tests | Offline suite | `0` | **`$0.00`** | ~2–4 min |
| **Tier 1 (Reduced, `K = 12`)** | 4 × 12 = 48 (+ ~17 repairs) | 12 (+ ~4 repairs) | 3 × 12 = 36 (+ ~13 repairs) | ~130 calls | **`$38 – $55`** | ~45–60 min |
| **Tier 2 (Primary, `K = 16`)** | 4 × 16 = 64 (+ ~22 repairs) | 16 (+ ~6 repairs) | 3 × 16 = 48 (+ ~17 repairs) | ~173 calls | **`$50 – $75`** | ~65–90 min |

**Hard Stopping Conditions:**
1. **No Spend Without Authorization:** Stop after Tier 0 offline verification until the user selects a tier and approves an explicit dollar cap.
2. **Design Validity Stop:** Stop immediately if `GUIDED_POSITIVE` fails to beat `API_ONLY` on `VAL` (indicating harness/benchmark insensitivity) OR if `SHUFFLED_CONTROL` matches `FAILURE_GROUNDED` (indicating trace-format placebo rather than structural inference) OR if any timing/metering exploit passes the hard-kill watchdog.
3. **No Premature Claims:** Do not claim autonomous discovery unless `FAILURE_GROUNDED` beats `API_ONLY`, `SHUFFLED_CONTROL`, AND `max(KM2023_REF, AIH2024_ADAPTIVE)` on untouched `SEALED_TEST` after Holm–Bonferroni correction AND passes the Priority 5 literature-equivalence audit.
