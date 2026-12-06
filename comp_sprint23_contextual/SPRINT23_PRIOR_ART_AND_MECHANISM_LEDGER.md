# Project Prometheus — Sprint 23 Prior-Art & Mechanism Attribution Ledger

> **Scientific Discipline Note:** This ledger strictly separates **established algorithms from the literature**, **project-specific implementations**, and **genuinely novel empirical research questions** tested in Sprint 23. No established algorithm is claimed as an autonomous discovery.

---

## 1. Verified Primary Literature References

| Mechanism Family | Verified Primary Source | Established Theoretical Guarantee / Core Result | Role in Sprint 23 |
|---|---|---|---|
| **Linear Contextual Bandits (LinUCB)** | Chu, Li, Reyzin, & Schapire (2011), *Contextual Bandits with Linear Payoff Functions*, AISTATS 2011 (`proceedings.mlr.press/v15/chu11a.html`) | High-probability regret upper bound $O(\sqrt{T d \ln^3(K T \ln T / \delta)})$ matching the $\Omega(\sqrt{T d})$ lower bound up to logarithmic factors for stochastic linear payoffs over $K$ arms and $d$-dim contexts. | `LINEAR_CONTEXTUAL_UCB` arm in P1 (`S23-CDE-04`) and contextual acquisition baseline in P3/P5. |
| **Lipschitz Contextual Bandits** | Lu, Pál, & Pál (2010), *Contextual Multi-Armed Bandits*, AISTATS 2010 (`proceedings.mlr.press/v9/lu10a.html`) | Minimax regret characterization $O(T^{(a+b+1)/(a+b+2)+\epsilon})$ / $\Omega(T^{(\tilde{a}+\tilde{b}+1)/(\tilde{a}+\tilde{b}+2)-\epsilon})$ in terms of context covering/packing dimension $a$ and action dimension $b$ under joint Lipschitz payoffs. | Theoretical framing for continuous context-action smoothness vs discrete exact memoization in P1/P2. |
| **Linear Thompson Sampling** | Agrawal & Goyal (2013), *Thompson Sampling for Contextual Bandits with Linear Payoffs*, ICML 2013 (`proceedings.mlr.press/v28/agrawal13.html`) | High-probability frequentist regret bound $\tilde{O}(d^{3/2}\sqrt{T})$ (or $\tilde{O}(d\sqrt{T\log N})$) via martingale concentration for Gaussian posterior sampling $\tilde{\theta}_t \sim \mathcal{N}(\hat{\theta}_t, v^2 A_t^{-1})$. | `LINEAR_THOMPSON_SAMPLING` arm in P1 (`S23-CDE-04`). |
| **Non-Stationary Linear Bandits (Restart Strategy)** | Zhao, Zhang, Jiang, & Zhou (2020), *A Simple Approach for Non-stationary Linear Bandits*, AISTATS 2020 (`proceedings.mlr.press/v108/zhao20a.html`, revised arXiv 2021) | Shows periodic restart (*RestartUCB*) attains competitive dynamic regret in terms of horizon $T$ and parameter path-length $P_T$ without maintaining sliding-window covariance matrices. | Motivates change-detection / reset baselines (`PH_RESET_UCB`) in P3 selective unlearning. |
| **Switching Bandits (Discounted & Sliding-Window UCB)** | Garivier & Moulines (2011), *On Upper-Confidence Bound Policies for Switching Bandit Problems*, ALT 2011 | Establishes logarithmic-factor near-optimal regret bounds for Discounted UCB (D-UCB, discount $\gamma$) and Sliding-Window UCB (SW-UCB, window $\tau$) under piecewise-stationary abrupt shifts via self-normalized martingale inequalities. | Mandatory non-stationary statistical forgetting baselines (`SW_UCB`, `D_UCB`) in P3. |
| **Recursive Ridge & Sufficient Statistics** | Sherman & Morrison (1950); Gauss-Markov / Bayesian Linear Regression (Bishop 2006) | Exact rank-1 inverse precision update $A_t^{-1} = A_{t-1}^{-1} - \frac{A_{t-1}^{-1} x_t x_t^T A_{t-1}^{-1}}{1 + x_t^T A_{t-1}^{-1} x_t}$ retains exact sufficient statistics $(A, b)$ in $O(d^2)$ space with zero information loss for Gaussian linear models. | Exact sufficient-statistic learner (`RecursiveBayesRidge`) across P1, P2, P4. |
| **Adaptive Operator Selection (AOS-UCB) & ALNS** | Auer, Cesa-Bianchi, & Fischer (2002); Fialho et al. (2010); Ropke & Pisinger (2006) | Context-free UCB1 operator credit assignment (`AOS_UCB`) and Destroy-and-Repair Adaptive Large Neighborhood Search (`ALNS`). | Mandatory conventional solver baselines across P1, P2, P3, P5. |
| **Reservoir Sampling** | Vitter (1985), *Random Sampling with a Reservoir*, ACM TOMS | Uniform-probability $O(1)$-amortized streaming subsample of fixed capacity $M$ from unknown-length streams (Algorithm R). | Fixed-capacity memory control (`ReservoirRidge`) in P4 compression Pareto analysis. |
| **Change-Point Detection (Page-Hinkley)** | Page (1954), *Continuous Inspection Schemes*, Biometrika | Cumulative-sum sequential test for abrupt mean shift detection. | Change-detection reset trigger in `PH_RESET_UCB` (P3). |

---

## 2. Explicit Boundary: Established vs Project-Specific vs Research Questions

1. **Established Algorithms (Attributed to Literature — NOT Claimed as Novelty):**
   - `RecursiveBayesRidge` (Sherman-Morrison recursive Bayesian linear regression)
   - `LINEAR_CONTEXTUAL_UCB` (LinUCB), `LINEAR_THOMPSON_SAMPLING` (Linear TS)
   - `AOS_UCB`, `SW_UCB`, `D_UCB`, `PH_RESET_UCB`, `ALNS`
   - `FactoredBilinearModel` (regularized ALS low-rank bilinear regression)
   - `ReplayBufferRidge` and `ReservoirRidge` (FIFO replay & Vitter Algorithm R)
2. **Project-Specific Engineering Implementations:**
   - Pre-action, relabeling-invariant structural feature extractors for planted 3-SAT (`extract_sat_preaction_features`: 6 unlabeled incidence-graph invariants) and RCPSP (`extract_rcpsp_preaction_features`: 6 static precedence/resource invariants).
   - Integration into Prometheus's deterministic C-VM SAT solver (`s19_dsl_vm`) and transactional structural RCPSP VM (`s20_structural_op_vm`) with exact end-to-end CPU accounting and exact verifier checking.
   - Context-local revocable empirical interaction graph (`ContextLocalRevocableGraph`) separating non-revocable `FormalDependencyEdge` preconditions from context-indexed revocable `EmpiricalInteractionEdge` records with reinstatement provenance.
3. **Genuine Scientific Questions Adjudicated in Sprint 23 (`S23-CKH-01` .. `S23-CKH-05`):**
   - Does context-dependent uncertainty-aware utility modeling actually outperform **context-free `S22_RIDGE_13`**, **`RESET_EACH_PROBLEM`**, **`EXACT_MEMOIZATION`**, and **`AOS_UCB`** on strictly unseen SAT problems and paired independent probes (`S23-CKH-01`, `S23-CKH-02`)?
   - Can interaction-aware or bilinear conditional models resolve S22's RCPSP utility-sign inversion (`AUC = 0.305`) on unseen selectors/problem families — and do counterfactual cloned-state evaluations separate selector-dependent utility from state-visitation confounds?
   - Does context-local revocable knowledge provide measurable selective-unlearning advantage (retaining unaffected contexts + lower reacquisition cost on `A->B->C->A` recurrence) over standard `SW_UCB` / `D_UCB` / `PH_RESET_UCB` (`S23-CKH-03`)?
   - What is the exact empirical Pareto frontier across serialized bytes, compute cost, and verified performance (`S23-CKH-04`)?
   - When combined in a clean factorial (gated on independent component validity), is there genuine superadditivity beyond the strongest constituent and additive null (`S23-CKH-05`)?
