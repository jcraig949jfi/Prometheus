# PROMETHEUS SPRINT 25 — AI RESEARCH PROVENANCE LEDGER

- **Branch:** `sprint25/structural-discovery`
- **Frozen Parent:** `sprint24/temporal-abstraction @ 08985de8a`
- **Additional Paid LLM Spend:** `$0.0000` (`0` paid API calls; runtime LLM reasoning & adjudication strictly prohibited)
- **Execution Mode:** Single-worker, independent, offline deterministic Python verification

## 1. Attribution & Provenance Separation

| Role | Actor / Artifact | Verification Basis |
|---|---|---|
| Experimental design & contract governance | Operator + Antigravity session (offline planning) | `SPRINT25_EXPERIMENTAL_CONTRACT.md` frozen BEFORE P2–P6 execution |
| Prior-art literature verification | Primary-source web citations (`DreamCoder` Ellis et al. 2021 PLDI; `Soos & Bryant 2023`; `CryptoMiniSat`; `SatELite` Eén & Biere 2005; `egg` Willsey et al. 2021 POPL) | `SPRINT25_PRIOR_ART_AND_MECHANISM_LEDGER.md` |
| Autonomous Stage-1 structural discovery (`P2`) | Deterministic local Boolean truth-table & functional determinacy engine (`s25_p2_discovery.py`) operating strictly on metadata-stripped `RawCNF` | `S25_P2_AUTONOMOUS_DISCOVERY_RECEIPT.json` & `S25_DISCOVERED_ARTIFACTS_REGISTRY.json` (`0` supplied domain primitives; AST-verified in `F2`) |
| Safe zero-`exec`/`eval` abstraction compilation & solving (`P3`, `P4`, `CONFIRM`) | `CompiledSchemaLibrary` + `execute_compiled_abstraction_solver` (`s25_p3_executable_abstraction.py`) | `S25_P3_EXECUTABLE_ABSTRACTION_RECEIPT.json`, `S25_P4_STRUCTURAL_TRANSFER_RECEIPT.json`, `S25_UNTOUCHED_CONFIRM_RESULTS.json` (`0` soundness errors; AST-verified in `F4`) |
| Knowledge-Assisted Discovery (`P5`, `KADA_CONFIRM`) | Compositional Stage-1 bridge collapse + independent raw-clause `2^k` verification (`s25_p5_kada.py`) | `S25_P5_KNOWLEDGE_ASSISTED_DISCOVERY_RECEIPT.json` & `S25_UNTOUCHED_CONFIRM_RESULTS.json` (`F12=True`, `F13=True`) |
| Adversarial falsification (`P6`) & cryptographic EKG custody | `s25_p6_falsification.py` + `s25_final_adjudication_and_ekg.py` | `S25_P6_FALSIFICATION_RECEIPT.json` (`14/14` PASS), `S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json`, `S25_FINAL_EKG.json` (`aaa6154870a2d1bf`, `0` errors) |

## 2. Zero Runtime LLM & Zero Paid Spend Verification
- AST audit (`F3`) confirms `0` imports of `openai`, `anthropic`, `google`, `requests`, `httpx`, `urllib`, or `socket` anywhere in `comp_sprint25_structural/`.
- Total paid LLM spend across Sprint 25: **`$0.0000`**.
- All claims in `SPRINT25_RESULTS_AND_EXTERNAL_REVIEW_PACKET.md` are directly traced to machine-generated JSON receipts and cryptographically signed EKG artifacts.
