# Project Prometheus — Sprint 24 Prior-Art & Mechanism Attribution Ledger

> **Scientific Discipline Note:** Strictly separates **established literature mechanisms**, **project-specific engineering implementations**, and **genuinely novel empirical hypotheses** tested in Sprint 24 (`S24-TAH-01` .. `S24-TAH-05`). No established technique is claimed as an autonomous discovery.

---

## 1. Verified Primary Literature References

| Mechanism Family | Verified Primary Source | Established Theoretical Guarantee / Core Result | Role in Sprint 24 |
|---|---|---|---|
| **Options Framework & Semi-MDPs (Temporal Abstraction)** | Sutton, Precup, & Singh (1999), *Between MDPs and Semi-MDPs: A Framework for Temporal Abstraction in Reinforcement Learning*, Artificial Intelligence 112(1–2), 181–211 (`doi:10.1016/S0004-3702(99)00052-1`) | Formalizes temporally extended actions as options $(\mathcal{I}, \pi, \beta)$ (initiation set, internal policy, termination condition); proves an MDP augmented with options induces an embedded SMDP; establishes termination improvement and intra-option learning. | Conceptual blueprint for typed executable strategies (applicability predicate, bounded operator sequence/policy, termination condition, work cap) in P3–P5. |
| **Rollout Algorithms & Delayed Utility** | Bertsekas & Castañón (1999), *Rollout Algorithms for Stochastic Scheduling Problems*, Journal of Heuristics 5, 89–108 | Formulates multi-step lookahead using a base continuation policy $\pi$ (approximate policy iteration); establishes conditions under which rollout strictly improves upon the base heuristic. | Direct mathematical basis for P1's counterfactual delayed utility estimand $U_H(s, a; \pi)$ across horizons $H \in \{1, 2, 4, 8, 16, 32\}$ and P3 Arm J (lookahead baseline). |
| **Macro-Operator Discovery in Search** | Botea, Enzenberger, Müller, & Schaeffer (2005), *Macro-FF: Improving AI Planning with Automatically Learned Macro-Operators*, JAIR 24, 581–621 (`doi:10.1613/jair.1696`); Fikes, Hart, & Nilsson (1972), STRIPS Macrops | Establishes the 4-stage pipeline for automated macro-operator learning (domain analysis, trajectory macro extraction, filtering/ranking to avoid branching blowup, search integration). | Motivates P3's trajectory subsequence extraction, causal utility filtering (separating frequency from utility), and branching-overhead accounting (`F9`). |
| **Hyper-Heuristics (Selection vs Generation)** | Burke, Gendreau, Hyde, Kendall, Ochoa, Özcan, & Qu (2013), *Hyper-heuristics: A Survey of the State of the Art*, JORS 64(12), 1695–1724 (`doi:10.1057/jors.2013.71`) | Standard taxonomy distinguishing *heuristic selection* (choosing predefined operators online/offline) from *heuristic generation* (constructing new composite heuristic programs). | Distinguishes P2's conventional cumulative operator selection (`AOS_UCB`) from P3–P5's autonomous executable strategy construction. |
| **Variable Neighborhood Search (VNS)** | Mladenović & Hansen (1997), *Variable Neighborhood Search*, Computers & Operations Research 24(11), 1097–1100 (`doi:10.1016/S0305-0548(97)00031-2`) | Formalizes systematic alternation of shaking (perturbation to escape local optima via temporary deterioration) and local descent across ordered neighborhoods. | Direct theoretical explanation for why P1 tests whether temporary deterioration (`cur_mk` rising at $H=1$) precedes later incumbent improvement at $H \ge 4$. |
| **Adaptive Large Neighborhood Search (ALNS) & AOS-UCB** | Ropke & Pisinger (2006), Transportation Science; Auer, Cesa-Bianchi, & Fischer (2002); Fialho et al. (2010) | Established destroy-and-repair neighborhood selection (`ALNS`) and UCB1 adaptive operator selection (`AOS_UCB`). | Mandatory conventional baselines in P1, P2, P3, and P4 (`F10` substitution attack). |
| **Delayed Credit Assignment (TD / n-Step Returns)** | Sutton (1988), *Learning to Predict by the Methods of Temporal Differences*, Machine Learning 3, 9–44 | Establishes $n$-step return estimators trading immediate bias against multi-step variance for temporal credit assignment. | Frames P1's horizon signal-to-noise decomposition across $H = 1..32$. |

---

## 2. Explicit Attribution Boundary

1. **Established Literature Techniques (NOT Claimed as Novelty):**
   - `AOS_UCB` (UCB1 operator selection), `ALNS`, VNS shake-then-descent patterns, rollout evaluation $U_H(s, a; \pi)$, options $(\mathcal{I}, \pi, \beta)$, and macro-operator subsequence extraction.
2. **Project-Specific Implementations:**
   - Counterfactual cloned-state multi-horizon RCPSP harness (`s24_p1_temporal_utility.py`) evaluating 20 canonical operators across $H \in \{1, 2, 4, 8, 16, 32\}$ under two distinct frozen continuation policies (`UNIFORM_RANDOM` and `AOS_UCB`) with matched random streams and exact CPU/work separation.
   - Fresh `S24` independent cumulative SAT confirmation harness (`s24_p2_cumulative_sat.py`) measuring `0 → 256` checkpoints on `ID` and `SHIFT` probes with explicit `EIRA(n)` and `EIRA_AMORTIZED(n, m)` accounting.
   - Gated typed executable strategy grammar (`ExecutableStrategy`) and reversible sequence ablation harness (executed ONLY if P1 clears its preregistered delayed-utility gate!).
3. **Genuine Empirical Questions Adjudicated in Sprint 24:**
   - Does evaluating RCPSP operators at multi-step horizons $H \in \{2, 4, 8, 16, 32\}$ unlock genuine, continuation-robust predictive utility over $H = 1$ (beyond noise smoothing, extra work, or state artifacts)? (`S24-TAH-01`)
   - Does Sprint 23's conventional `AOS_UCB` cumulative SAT learning independently confirm on fresh S24 manifests across `0 → 256` problems, what is its exact break-even horizon `m*` under `EIRA_AMORTIZED(n, m)`, and does it survive a family shift? (P2)
   - *Conditionally (if P1 passes):* Can autonomous offline discovery synthesize multi-step executable strategies whose sequence structure transfers out-of-distribution and outperforms resource-matched conventional baselines? (`S24-TAH-02` .. `S24-TAH-05`)
