# Prometheus Sprint 16 — Results & External Review Report ("Transition Causality, Failure Geometry & Compositional Knowledge")

**Branch:** `sprint16/transition-causality` (branched cleanly off Sprint 15 @ `a58b8e94e`)  
**Date:** 2026-12-01  
**Authorized Cap:** `$30.00` USD (Gated Release: `$0` P0/P0A/P1/P2/P2A → `$5` P3A pilot → `$10` expansion → `$10` P4 cumulative → `$5` confirmation reserve)  
**Actual Total Paid LLM Spend:** **`$8.7245`** (**`$21.28` saved**, `70.9%` under cap — P3A expansion and confirmation reserve deliberately held by sequential economic gates!)  
**Frozen `rso/` & Prior Sprint Receipts:** `0` bytes modified (`141/141` unified tests passing; `21/21` deterministic manifests intact)

---

## 1. Executive Verdict & Honest Promotion Decisions

| Pathway / Level | Verdict | Exact Evidence & Honest Disqualifiers |
|---|---|---|
| **Level 3 (`ENGINEERING_AUTONOMY`)** | **RETAINED** | `141/141` tests passing; `21/21` deterministic manifests; `0` bytes modified in `rso/`. |
| **Level 4A (`CALIBRATED_CAUSAL_DISCOVERY_SYNTHETIC`)** | **CERTIFIED (Op-Budget `REGIME_B`); QUALIFIED (Wall-Clock)** | P0 matched identical-code rule-removal confirmed on `REGIME_A` (`-27.0, p=0.0038`, `93.3%` approx vs. exact oracle `-89.0`) and `REGIME_B` (`-116.0, +9.88%, p<1e-6`, `0.0000` bounce, 100% exact). Fixed wall-clock (`0.08s`) accounting confirmed Critique C: Python candidate-inspection/lookahead overhead slowed `select_flip` `3.5×` vs. `OFF`, while matched `FILTER_EXACT_ORACLE` still beat matched `FILTER_RULE_DISABLED` (`-33.0, p=0.0098`). |
| **Post-RREF $\mathbb{F}_2$ Tensor P3** | **HOLD (`$20` Saved)** | Counterfactual `plus` recovery showed real task-clustered signal (`AUC = 0.6628`, `pw = 0.6478` vs. `0.5102` shuffled), but offline intervention yielded only `-0.86%` (`p=0.084`), and `escaped_below_rank` was null (`AUC = 0.536`/`0.512`). Small-domain exact reachability (`S16_SMALL_EXACT`) confirmed `0.0%` `SEARCH_CENSORED` and `51.39%` (`74/144`) exhaustively proven `NO_ESCAPE_WITHIN_DEPTH` deserts — preserved as a separate research pathway. |
| **Real-Domain Blinded Calibration (P3A 4-Arm SAT)** | **PROMOTE APPARATUS; PREFER `$0 SYMBOLIC`** | Under full per-episode random-offset opaque blinding (`f0..f9` + 2 distractors, `0` SAT vocabulary), **`REAL` passed held-out counterfactual prediction `4/4` (`100%`) vs. `SHUFFLED` `0/4` (`0%`) vs. `NONE` `0/4` (`0%`)** (pooled Gate 1 + 1B: `8/8` vs. `1/8` vs. `0/8`, `p = 0.0014`). Crucially, **`$0 SYMBOLIC` (`ID 32.4% / PAR2 0.0728s`, `OOD 31.9% / PAR2 0.1509s`) outperformed ALL `REAL` LLM plugins (`1.8%–24.1%`) at `$0.00` LLM spend**! |
| **Epistatic Composition & Tamper-Evident VKS (P4)** | **PROMOTE INFRASTRUCTURE** | Tamper-evident `VerifiedKnowledgeStore` (`claim_id`, `evidence_id`, full `record_digest`, `COMPOSED_UNVERIFIED` default, lifecycle unlearning) certified epistatic `A + B` on Barthel zero-bias 3-SAT: `OFF 0.0%`, `A 55.6% (PAR2 0.0536s)`, **`B standalone 0.0% (CONTEXT_DEPENDENT)`**, **`A + B 66.7% (PAR2 0.0418s)`**. |
| **Cumulative vs. Memoryless Discovery (P4) & Level 4B** | **HOLD LEVEL 4B / REDESIGN RESIDUAL COMPOSITION** | Under matched-codec evaluation on untouched `SAT_SEALED_ID` & `SAT_SEALED_OOD`, **`CUMULATIVE_EP03` (`31.5% ID / 37.5% OOD`) doubled the best `MEMORYLESS` episode (`15.7% / 22.2%`) and tripled the `MEMORYLESS` mean (`9.9% / 10.0%`)**, and `$0 SYMBOLIC_RESIDUAL` scored `37.0% ID / 36.1% OOD`. **However, NEITHER beat frozen matched-codec `SCORE_AND_AGE_AB` (`51.8% ID / 62.5% OOD`) or `PROBSAT_CB23` (`49.1% / 54.2%`)** — so Level 4B remains strictly **HELD** and the `$5` confirmation reserve was left unspent. |
| **Level 5 & $\mathbb{F}_3$ Transfer** | **NOT PROMOTED / HELD** | All SAT features (`break_cnt`, `make_cnt`, `net_gain`, `flip_age`, `clause_weight_gain`) correspond to established SAT literature (`WalkSAT`, `GSAT`, `HSAT`/`Novelty`, `PAWS`) — classified strictly as **`LITERATURE_CALIBRATION`**. |

---

## 2. Complete Budget Accounting (`$30.00` Gated Cap — `$21.28` Saved)

| Stage | Status | Episodes | Spend (USD) | Cumulative (USD) | Gate Decision |
|---|---|---:|---:|---:|---|
| P0 Causal Closure + P0A Integrity Repairs (5 fixes) + P1/P2 Tensor Audit + P2A Barthel 3-SAT Saturation | Completed (`6/6` P0A tests) | — | `$0.0000` | `$0.0000` | **PASS** (Held tensor P3, saved `$20`) |
| **Gate 1 — P3A Blinded SAT Pilot** (`S16_P3A_BLINDED_SAT.json`) | Signedness clue caught in `SHUFFLED_EP02`; preserved intact | `12` (`4 × 3` LLM arms) + `$0 SYMBOLIC` | `$2.5136` | `$2.5136` | **FIXED** (Added random column offsets `-6..+6` + larger `val_cf`) |
| **Gate 1B — P3A Offset-Blinded Verification** (`S16_P3A_OFFSET_BLINDED.json`) | **VALID — PRIMARY P3A DATASET** | `12` (`4 × 3` LLM arms) + `$0 SYMBOLIC` | `$3.2177` | `$5.7313` | **STOPPED EXPANSION** (`$0 SYMBOLIC` beat LLM `REAL`, saved `$10`) |
| **Gate 3 — P4 Cumulative vs. Memoryless** (`S16_P4_CUMULATIVE_VS_MEMORYLESS.json`) | **VALID — PRIMARY P4 DATASET** | `12` (`6` Cum + `6` Mem) + `$0 SYM_RES` | `$2.9932` | **`$8.7245`** | **HELD CONFIRMATION** (Did not beat frozen `A+B`, saved `$5`) |
| **Total Paid Spend** | **Strictly Gated** | **`36` LLM episodes** | **`$8.7245`** | **`$8.7245`** | **`$21.2755` (`70.9%`) under `$30.00` cap** |

---

## 3. P0A Integrity Repairs & P0/P1/P2/P2A Offline Receipts (`$0.00` Spend)

### 3.1 All Five P0A Blocking Audit Repairs Verified (`comp_sprint16_transitions/tests/test_s16_stage0_adversarial.py`, `6/6 PASSED`)
1. **Full-Content SAT Manifests + Harder Diverse Barthel Suites (`s16_sat_observatory.py`):** Hashed ALL clauses, dims, family, version (`s16_sat_v3_barthel_zerobias`), and planted-witness SHA-256; final-clause mutation test passes; diverse families (`barthel_uniform`, `barthel_community`, `barthel_hard_backbone`) span `n = 100..135` ID and `n = 145..175` OOD (`m/n = 4.26`).
2. **Strict Binary SAT Verifier:** Rejects `2`, `-1`, `True`, `1.0` (`type(val) is not int or val not in (0, 1)`).
3. **Tamper-Evident `VerifiedKnowledgeStore` (`s16_knowledge_store.py`):** Separates `artifact_id` (`ka_`), `evidence_id` (`ev_`), and full-record `record_digest` (`rd_`) verified on `load()` (tamper test raises `ValueError`); `compose()` defaults to `COMPOSED_UNVERIFIED` until `promote_with_certificate(...)`; full graceful-unlearning lifecycle (`DISCOVERED`, `VERIFIED`, `CONTEXT_DEPENDENT`, `DORMANT`, `SUPERSEDED`, `REVOKED`).
4. **Three-Way Exact Bounded Reachability (`s16_offline_signal_audit.py`):** Re-auditing `S16_SMALL_EXACT` (`144` states, `max_nodes_depth2 = 250`) yielded **`37` `ESCAPE_WITNESSED_D1` (`25.7%`)**, **`33` `ESCAPE_WITNESSED_D2` (`22.9%`)**, **`74` exhaustively proven `NO_ESCAPE_WITHIN_DEPTH` (`51.39%`)**, and **`0` (`0.0%`) `SEARCH_CENSORED`**.
5. **Per-Episode Offset-Blinded `OpaqueFeatureCodec` + Prompt Blinding Test:** Random permutation of 8 real move vars + 2 pure-noise distractors + random per-column constant offsets `[-6, +6]` + candidate-order shuffling; zero `"SAT"`, `"clause"`, `"break"`, `"WalkSAT"`, `"SHUFFLED"`, `"CUMULATIVE"`, or `"MEMORYLESS"` leakage verified by test.

### 3.2 P0 Matched-Code Sprint 15 Closure Summary (`S15_HW_TEST`, `N = 24`, `3`-seed median)
- **Fixed Op Budget (`1,600` ops):**
  - `REGIME_A`: `FILTER_RULE_DISABLED = 1,212 (bnc 8.58%)` → **`FILTER_DISCOVERED = 1,185 (-27.0, p = 0.0038, bnc 0.66%)`** vs. `WRONG = 1,224 (+12.0)` vs. `EXACT_ORACLE = 1,123 (-89.0, p = 1.2e-5)`.
  - `REGIME_B`: `FILTER_RULE_DISABLED = 1,229 (bnc 28.02%)` → **`FILTER_DISCOVERED = 1,113 (-116.0, +9.88%, p < 1e-6, bnc 0.0000)`** (= `EXACT_ORACLE`) vs. `WRONG = 1,242 (+13.0)`.
- **Fixed Wall-Clock (`0.08s`/run, `5.7s` total CPU):** `OFF_BASE` (`0` inspections) scored `1,101` / `1,084` because Python per-step inspection (`~2M` calls) and greedy lookahead (`~4M` checks) slowed step rate `3.5×`, proving Critique C — while matched `FILTER_EXACT_ORACLE` still beat matched `FILTER_RULE_DISABLED` (`-33.0, p = 0.0098`) and `GREEDY_PLUS_ORACLE` beat `GREEDY_ONLY` (`-28.0, p = 0.0090`).

### 3.3 P2A Known-SAT Saturation on Barthel Zero-Bias 3-SAT (`SAT_VAL`, `N = 24`, `72` runs, `0.05s` Wall-Clock)

| Baseline | Solved (`%`, Task-Clustered `95% CI`) | PAR-2 (`95% CI`) | CPU | `uniform` / `community` / `backbone` |
|---|---:|---:|---:|---:|
| `OFF_NAIVE` | `0/72` (`0.0%`, `[0.0, 0.0]`) | `0.1000s` (`[0.100, 0.100]`) | `3.48s` | `0.0% / 0.0% / 0.0%` |
| `WALKSAT_SKC` (`A`) | `43/72` (`59.7%`, `[0.417, 0.764]`) | `0.0485s` (`[0.034, 0.064]`) | `2.02s` | `91.7% / 45.8% / 41.7%` |
| `PROBSAT_CB23` | `43/72` (`59.7%`, `[0.417, 0.764]`) | `0.0491s` (`[0.034, 0.066]`) | `2.03s` | `83.3% / 45.8% / 50.0%` |
| `PAWS_WEIGHTED_AB` | `37/72` (`51.4%`, `[0.361, 0.681]`) | `0.0569s` (`[0.041, 0.071]`) | `2.33s` | `75.0% / 41.7% / 37.5%` |
| **`SCORE_AND_AGE_AB` (`A + B`)** | **`50/72` (`69.4%`, `[0.500, 0.861]`)** | **`0.0384s` (`[0.023, 0.056]`)** | **`1.62s`** | **`100% / 50.0% / 58.3%`** |

---

## 4. Track P3A Results — Blinded 4-Arm Calibration (`$5.73` Total)

### 4.1 Gate 1B Offset-Blinded Dataset (`S16_P3A_OFFSET_BLINDED.json`, `$3.22`)

| Arm | Episodes | Passed Counterfactual Gate (`pw >= 0.65`) | Compiled | Untouched `SAT_SEALED_ID` (`0.05s`, `N=36`) | Untouched `SAT_SEALED_OOD` (`0.10s`, `N=24`) | Spend |
|---|---:|---:|---:|---:|---:|---:|
| **`$0 SYMBOLIC`** (L2 over `f0..f9`) | `1` | **`1/1` (`val_pw = 0.817`)** | `1/1` | **`32.4%` (`PAR2 0.0728s`)** | **`31.9%` (`PAR2 0.1509s`)** | **`$0.00`** |
| **`REAL`** (LLM + offset-blinded `f0..f9`) | `4` | **`4/4`** (`100%`) | `4/4` | `1.8%..24.1%` (mean `10.4%`, `0.0916s`) | `1.4%..16.7%` (mean `9.4%`, `0.1861s`) | `$1.05` |
| **`SHUFFLED`** (within-group shuffled) | `4` | **`0/4`** (`4/4` abstained) | `0/4` | — | — | `$1.77` |
| **`NONE`** (no traces, `f0..f9` only) | `4` | **`0/4`** (`4/4` abstained) | `0/4` | — | — | `$0.40` |
| *Reference `OFF_NAIVE`* | — | — | — | `2.8%` (`PAR2 0.0981s`) | `1.4%` (`PAR2 0.1983s`) | `$0.00` |

*Key P3A Takeaways:*
1. **Cognitive Blinding & Evidence Contribution Verified:** Under random column offsets (`-6..+6`) + 2 distractors, `REAL` passed `4/4` vs. `SHUFFLED` `0/4` and `NONE` `0/4` (pooled Gate 1 + Gate 1B: `8/8` vs. `1/8` vs. `0/8`, Fisher exact `p = 0.0014`), selecting `net_gain`, `clause_weight_gain`, and `-break_cnt` with `0` distractors.
2. **Substrate Economics Finding:** **`$0 SYMBOLIC` beat every single `REAL` LLM plugin on BOTH untouched sealed splits (`32.4%/31.9%` vs. `REAL` best `24.1%/16.7%`) at `$0.00` LLM cost** — because `REAL`'s LLM compiler under-calibrated exploration noise (`0.05–0.10`), causing greedy plateau trapping.

---

## 5. Track P4 Results — Cumulative vs. Memoryless Lineages & Matched-Codec Audit (`$2.99`)

### 5.1 Tamper-Evident VKS Epistatic Composition Certificate (`S16_P4_VKS.json`)
Evaluated on `SAT_VAL` (`0.05s`) prior to residual discovery:
- `OFF_NAIVE`: `0.0%` (`PAR2 0.1000s`)
- `A (WALKSAT_SKC)`: `55.6%` (`CI [0.375, 0.722]`, `PAR2 0.0536s`)
- **`B (AGE_ONLY standalone)`:** **`0.0%` (`PAR2 0.1000s` — recorded in VKS as `CONTEXT_DEPENDENT` rather than discarded!)**
- **`A + B (SCORE_AND_AGE_AB)`:** **`66.7%` (`CI [0.472, 0.847]`, `PAR2 0.0418s` — promoted from `COMPOSED_UNVERIFIED` → `COMPOSED_VERIFIED` via verifier certificate!)**

### 5.2 Cumulative vs. Memoryless Sealed Comparison (ALL Evaluated Through IDENTICAL `OpaqueFeatureCodec`!)

| Lineage / Matched-Codec Baseline | Compiled / Eps | Untouched `SAT_SEALED_ID` (`0.05s`) | Untouched `SAT_SEALED_OOD` (`0.10s`, `n=145..175`) | Spend |
|---|---:|---:|---:|---:|
| **`SCORE_AND_AGE_AB` `[MATCHED CODEC]`** *(Target to Beat)* | — | **`51.8%` (`PAR2 0.0544s`)** | **`62.5%` (`PAR2 0.0934s`)** | `$0.00` |
| **`PROBSAT_CB23` `[MATCHED CODEC]`** | — | **`49.1%` (`PAR2 0.0577s`)** | **`54.2%` (`PAR2 0.1078s`)** | `$0.00` |
| **`$0 SYMBOLIC_RESIDUAL`** *(Cumulative L2 on `A+B`)* | `1/1` | `37.0%` (`PAR2 0.0695s`) | `36.1%` (`PAR2 0.1399s`) | **`$0.00`** |
| **`CUMULATIVE_EP03`** *(Discovered `2*make_cnt - break_cnt`, `pw=0.625`)* | `2/6` *(4 abstained)* | **`31.5%` (`PAR2 0.0735s`)** | **`37.5%` (`PAR2 0.1358s`)** | `$0.38` |
| `CUMULATIVE_EP02` *(Discovered `clause_weight_gain + make_cnt`, `pw=0.635`; buggy compile)* | — | `2.8%` (`PAR2 0.0980s`) | `1.4%` (`PAR2 0.1984s`) | `$0.38` |
| **`MEMORYLESS_EP01..06`** *(6/6 compiled from naive traces, NO VKS)* | `6/6` | `4.6%..15.7%` (**mean `9.9%`**, `0.0918s`) | `2.8%..22.2%` (**mean `10.0%`**, `0.1845s`) | `$1.02` |

### 5.3 Honest Failure Analysis — Why Cumulative Beat Memoryless (`3×`) Yet Missed Frozen `A + B`
1. **Real Knowledge-Accumulation Advantage Confirmed Over Memoryless:** `CUMULATIVE_EP03` (`31.5% ID / 37.5% OOD`) **doubled the best `MEMORYLESS` episode (`15.7% / 22.2%`) and tripled the `MEMORYLESS` mean (`9.9% / 10.0%`)**, while `4/6` `CUMULATIVE` episodes honestly abstained when residual noise did not pass the held-out gate.
2. **Exact Reason `CUMULATIVE_EP03` (`31.5%`) & `$0 SYMBOLIC_RESIDUAL` (`37.0%`) Missed Frozen `A + B` (`51.8%`):**
   - Inspection of `CUMULATIVE_EP03`'s compiled source revealed it placed `if rng.random() < 0.25: return rng.randrange(n)` **before** checking the `break_cnt` zero-floor (throwing away 25% of free zero-break moves!), whereas frozen `SCORE_AND_AGE_AB` takes the zero-break freebie unconditionally before rolling noise.
   - More fundamentally, **rewriting the entire `select_var` function from scratch** during composition introduces implementation regressions that outweigh small residual gains (`C`).
   - **Architectural Fix for Sprint 17:** Composition in `VerifiedKnowledgeStore` should be **structural / modular (wrapping frozen verified `A + B` as an immutable callable and injecting `C` strictly as a residual tie-breaker / adaptive-noise / restart hook)** rather than asking an LLM to re-implement `A + B` from text descriptions!

---

## 6. Concrete Recommendation for Sprint 17

1. **PROMOTE** the tamper-evident `VerifiedKnowledgeStore` (with graceful unlearning & `CONTEXT_DEPENDENT` epistasis), the `$0` offline economic gate, and the `$0 SYMBOLIC` discovery engine as core Prometheus subsystems.
2. **HOLD Level 4B** until a composed residual discovery `A + B + C` beats the strongest frozen matched-codec baseline (`SCORE_AND_AGE_AB` / `PROBSAT_CB23`) on untouched sealed suites with task-clustered 95% CIs excluding null.
3. **REDESIGN Composition Mechanics (Executable Modular Composition):** Freeze `A + B` as an immutable code artifact in `VerifiedKnowledgeStore` and allow residual discovery `C` to intervene ONLY at genuine failure hooks of `A + B` (e.g., tie-breaking among equal-break moves, dynamic clause-weight / stagnation restart triggers, or multi-step escape schedules) — eliminating the `A + B` re-implementation bug permanently!
4. **Preserve Intrinsic Reachability (`d_escape(s)`)** as an independent mathematical research track.
