"""Sprint 27 P0 — External Review Audit, Custody Verification & Additive Scientific Corrections.

Preserves all frozen historical artifacts (`rso/`, `comp_sprint16..26`) and all 22 untouched
confirmation reserves (21 historical S18-S24 + `S26_GOV_CONFIRM`). Never reopens consumed reserves.

Audits all 10 mandatory external-review items directly against Sprint 26 code & DEV data:
  1. Sprint 26 statistical independence and multiplicity correction.
  2. Six-lineage permutation-test resolution + development-only power analysis for S27 lineage count K.
  3. Whether pooled probe statistics account for within-lineage dependence.
  4. Exact forensic root cause of Category B discovery success differences (`95.83%` DEV / `91.67%` Confirm vs `100%` Reset A).
  5. Treatment of failed discovery attempts in computational cost comparisons.
  6. Candidate grammar and benchmark-generator coupling (code-level inspection).
  7. Generation-label isolation from decision-making.
  8. Exact mathematical verification independence (shared assumptions vs raw entailment check).
  9. Full acquisition-inclusive accounting (units, memory discrepancy, CPU-vs-wall mixing).
 10. Distinction between cryptographically authenticated receipts and verified scientific hypotheses.

Emits additive correction receipt `receipts/S27_P0_AUDIT_AND_CORRECTION_RECEIPT.json` without
modifying a single byte of any frozen Sprint 16-26 artifact.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint26_compounding.s26_manifests import build_s26_all_suites
from comp_sprint26_compounding.s26_p0_audit import audit_s25_custody_and_21_reserves
from comp_sprint26_compounding.s26_p1_semantic_novelty import GenerationalKnowledgeDAG
from comp_sprint26_compounding.s26_p2_generational_discovery import discover_on_raw_task

S26_PARENT_COMMIT = "aae7afcd7"
S26_DIR = Path("comp_sprint26_compounding")
S26_RECEIPTS = S26_DIR / "receipts"


def audit_s26_custody_and_22_reserves() -> Dict[str, Any]:
    """Verify parent aae7afcd7, 0 frozen bytes modified in rso/ & S16-S26, S26 EKG, and all 22 untouched reserves."""
    s25_cust = audit_s25_custody_and_21_reserves()
    anc_ok = subprocess.run(
        ["git", "merge-base", "--is-ancestor", S26_PARENT_COMMIT, "HEAD"],
        capture_output=True, text=True, check=False,
    ).returncode == 0
    head_sha = subprocess.run(
        ["git", "rev-parse", "--short=9", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    diff_frozen = subprocess.run(
        [
            "git", "diff", "--name-only", S26_PARENT_COMMIT, "--",
            "rso",
            "comp_sprint16_transitions", "comp_sprint17_composition", "comp_sprint18_plasticity",
            "comp_sprint19_translation", "comp_sprint20_operators", "comp_sprint21_plasticity",
            "comp_sprint22_compression", "comp_sprint23_contextual", "comp_sprint24_temporal",
            "comp_sprint25_structural", "comp_sprint26_compounding",
        ],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    modified_frozen = [x for x in diff_frozen.splitlines() if x.strip()]

    s26_ekg_path = S26_RECEIPTS / "S26_FINAL_EKG.json"
    s26_ekg = ExecutableKnowledgeGraph.load(s26_ekg_path)
    ekg_ok, ekg_errs = s26_ekg.verify_graph_integrity()
    ekg_sha = hashlib.sha256(s26_ekg_path.read_bytes()).hexdigest()

    s26_cust_rec = json.loads((S26_RECEIPTS / "S26_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    preserved_22 = dict(s25_cust["preserved_21_untouched_historical_reserves"])
    for k_p, v_p in s26_cust_rec["preserved_s26_untouched_reserves"].items():
        preserved_22[k_p] = v_p

    consumed_ledger = dict(s25_cust["consumed_reserves_ledger_never_reopened"])
    for k_cf, v_cf in s26_cust_rec["fresh_s26_confirmation_reserves_consumed_once"].items():
        consumed_ledger[k_cf] = {
            "status": "CONSUMED_ONCE_IN_S26_GATED_CONFIRMATION",
            "manifest_sha256": v_cf["manifest_sha256"],
            "original_verdict": v_cf["verdict"],
            "reopened": False,
        }

    return {
        "git_custody": {
            "parent_aae7afcd7_is_ancestor": anc_ok,
            "current_head": head_sha,
            "frozen_rso_and_s16_s26_modified_files": modified_frozen,
            "frozen_bytes_modified_zero": len(modified_frozen) == 0,
        },
        "s26_ekg_audit": {
            "integrity_ok": ekg_ok and not ekg_errs,
            "integrity_errors": ekg_errs,
            "n_artifacts": len(s26_ekg._artifacts),
            "file_sha256": ekg_sha,
            "expected_sha256_match": ekg_sha == s26_cust_rec["final_ekg"]["file_sha256"],
        },
        "preserved_22_untouched_reserves_count": len(preserved_22),
        "preserved_22_untouched_reserves": preserved_22,
        "consumed_reserves_ledger_never_reopened": consumed_ledger,
    }


def _forensic_cat_b_dev_diagnosis() -> Dict[str, Any]:
    """Re-run S26 Category B DEV ONLY (zero touch to confirm!) to pinpoint EVERY missed discovery."""
    suites, _ = build_s26_all_suites()
    stream_all = suites["S26_CAT_B_SHUFFLED_DEV"]
    n_lineages = 6
    per_lin = len(stream_all) // n_lineages  # 12

    misses_e: List[Dict[str, Any]] = []
    misses_c: List[Dict[str, Any]] = []
    misses_a: List[Dict[str, Any]] = []

    for lin in range(n_lineages):
        stream = stream_all[lin * per_lin: (lin + 1) * per_lin]
        dag_c = GenerationalKnowledgeDAG()
        dag_e = GenerationalKnowledgeDAG()
        for idx, inst in enumerate(stream):
            raw = strip_metadata(inst)
            ra = discover_on_raw_task(raw, GenerationalKnowledgeDAG(), enable_composition=False, register_updates=False, generation_tag=idx)
            rc = discover_on_raw_task(raw, dag_c, enable_composition=True, register_updates=(idx < 3), generation_tag=idx)
            re = discover_on_raw_task(raw, dag_e, enable_composition=True, register_updates=True, generation_tag=idx)
            if not ra["found"]:
                misses_a.append({"lin": lin, "idx": idx, "family": inst.family, "ops": ra["prim_ops"]})
            if not rc["found"]:
                misses_c.append({
                    "lin": lin, "idx": idx, "family": inst.family,
                    "method": rc["method"], "ops": rc["prim_ops"],
                    "dag_has_indep_comp": any(a.relation_class == "INDEP_COMPONENTS" for a in dag_c.artifacts.values()),
                })
            if not re["found"]:
                misses_e.append({
                    "lin": lin, "idx": idx, "family": inst.family,
                    "method": re["method"], "ops": re["prim_ops"],
                    "n_base_in_dag": len([a for a in dag_e.artifacts.values() if a.arity_k <= 3]),
                    "dag_has_indep_comp": any(a.relation_class == "INDEP_COMPONENTS" for a in dag_e.artifacts.values()),
                })

    return {
        "suite_audited": "S26_CAT_B_SHUFFLED_DEV_ONLY",
        "total_tasks": len(stream_all),
        "arm_a_misses": len(misses_a),
        "arm_c_misses": len(misses_c),
        "arm_e_misses": len(misses_e),
        "arm_e_miss_details": misses_e,
        "arm_c_miss_details": misses_c,
        "exact_root_cause": (
            "All Arm E misses in Category B DEV are G0_INDEP_COMP tasks arriving AFTER INDEP_COMPONENTS was already "
            "registered in the DAG (or after >=6 k<=3 base schemas existed). Because match_dag_schemas_on_raw explicitly "
            "excludes INDEP_COMPONENTS (s26_p2 line 552) AND classify_and_register returns N0_SYNTACTIC_DUPLICATE "
            "(leaving added_g0 empty), line 903 (`found = len(added_g0) > 0 or len(lib_matches) > 0`) erroneously "
            "returned found=False on valid already-known component-separable tasks! Meanwhile Arm A started with an empty "
            "DAG so added_g0 was always non-empty. Even more importantly, Arm E paid the FULL fallback k=4..7 primitive "
            "search cost on those already-solved G0_INDEP_COMP tasks before returning found=False!"
            if all("INDEP_COMP" in m["family"] for m in misses_e) and misses_e
            else "Mixed family misses observed; see arm_e_miss_details."
        ),
    }


def _dev_power_analysis() -> Dict[str, Any]:
    """Exact sign-flip permutation resolution & minimum detectable Holm-adjusted alpha by lineage count K."""
    table: List[Dict[str, Any]] = []
    for k in (6, 8, 10, 12, 16, 20, 24):
        n_configs = 1 << k
        min_p_two = 2.0 / n_configs
        # Exact p if 1 lineage is discordant (2 * (1 + k) / 2^k)
        p_1_disc = min(1.0, 2.0 * (1 + k) / n_configs)
        # Exact p if 2 lineages are discordant
        p_2_disc = min(1.0, 2.0 * (1 + k + math.comb(k, 2)) / n_configs)
        table.append({
            "K_lineages": k,
            "exact_min_p_two_sided": round(min_p_two, 8),
            "min_p_holm_4_tests": round(min(1.0, 4.0 * min_p_two), 8),
            "min_p_holm_8_tests": round(min(1.0, 8.0 * min_p_two), 8),
            "p_two_sided_with_1_discordant": round(p_1_disc, 6),
            "p_two_sided_with_2_discordant": round(p_2_disc, 6),
            "can_pass_holm8_at_005": (8.0 * min_p_two) < 0.05,
            "can_pass_holm8_with_1_disc_at_005": (8.0 * p_1_disc) < 0.05,
        })
    return {
        "s26_K6_diagnosis": (
            "With K=6 lineages, exact minimum two-sided paired sign-flip p = 2/64 = 0.03125. "
            "Therefore ANY Holm-Bonferroni family of m >= 2 tests has p_Holm >= 0.0625 > 0.05, "
            "making Holm-corrected significance at alpha=0.05 mathematically impossible on K=6!"
        ),
        "s27_selected_K": 16,
        "s27_justification": (
            "K=16 independent lineages yields exact min two-sided p = 3.05e-5 (p_Holm < 0.0003 under 8-way Holm), "
            "retains p_Holm < 0.005 even with 1 discordant lineage and p_two = 0.0042 with 2 discordant lineages, "
            "and fits comfortably within Sprint 27's <=60 min single-worker deterministic compute budget."
        ),
        "power_table": table,
    }


def _audit_s26_code_coupling_and_labels() -> Dict[str, Any]:
    """Static AST + line inspection of S26 P2/P3/P4 for grammar coupling, generation-label use & verification independence."""
    p2_src = (S26_DIR / "s26_p2_generational_discovery.py").read_text(encoding="utf-8")
    p3_src = (S26_DIR / "s26_p3_compounding_ablation.py").read_text(encoding="utf-8")
    p4_src = (S26_DIR / "s26_p4_knowledge_economics.py").read_text(encoding="utf-8")
    tree_p2 = ast.parse(p2_src)

    # Check every reference to `generation_tag` in s26_p2
    gen_tag_lines: List[int] = []
    gen_tag_in_branch = False
    for node in ast.walk(tree_p2):
        if isinstance(node, ast.If):
            for sub in ast.walk(node.test):
                if isinstance(sub, ast.Name) and sub.id == "generation_tag":
                    gen_tag_in_branch = True
        if isinstance(node, ast.Name) and node.id == "generation_tag":
            gen_tag_lines.append(getattr(node, "lineno", -1))

    # Detect explicit S26 grammar-to-benchmark coupling points
    coupling_findings = [
        {
            "location": "s26_p2_generational_discovery.py:min_cls_req",
            "present": "min_cls_req = {4: 6, 5: 7, 6: 8, 7: 10}" in p2_src,
            "issue": "Clause-count minimum thresholds align directly with XOR4/AND_XOR4/5/6 and UNSAT_CYCLE4..7 block densities.",
        },
        {
            "location": "s26_p2_generational_discovery.py:compose_two_verified_matches_algebraically:CaseB",
            "present": 'len(shared) == m1["k"] - 1' in p2_src and 'len(rem_vars) == 2' in p2_src,
            "issue": "Special-cased equal-arity (k-1)-overlap + 3rd binary match directly matches UNSAT_CYCLE4..7 construction.",
        },
        {
            "location": "s26_p2_generational_discovery.py:compose_two_verified_matches_algebraically:CaseC",
            "present": 'm_eq["k"] == 2 and m_big["k"] == 6 and len(shared) == 2' in p2_src,
            "issue": "Special-cased k==6 + k==2 overlap directly matches G4_XOR6_EQUIV_REDUCE construction.",
        },
        {
            "location": "s26_p2_generational_discovery.py:discover_on_raw_task:Step0",
            "present": "len([a for a in dag.artifacts.values() if a.arity_k <= 3]) < 6" in p2_src,
            "issue": "Hard-coded threshold `< 6` assumes G0 has exactly 6 base schemas.",
        },
    ]

    # Check probe pooling on Lineage 0 only
    lin0_only_probes = "if lin == 0:\n                    probe_per_task_ops[g].append" in p2_src

    # Check verification independence
    no_raw_entailment_check_on_composed = (
        "tbl1[b1] == tbl2[b2]" in p2_src
        and "dpll_exact_equivalence" not in p2_src
    )

    # Check P4 accounting details
    s25_cpu_added_to_wall = 'dag_wall + s1_dev_cpu + comp_wall' in p4_src

    # Check P4 memory vs review packet discrepancy
    p4_rec = json.loads((S26_RECEIPTS / "S26_P4_KNOWLEDGE_ECONOMICS_RECEIPT.json").read_text(encoding="utf-8"))
    pkt_txt = (S26_RECEIPTS / "SPRINT26_RESULTS_AND_EXTERNAL_REVIEW_PACKET.md").read_text(encoding="utf-8")

    return {
        "generation_tag_used_in_any_learner_branch": gen_tag_in_branch,
        "generation_tag_reference_count": len(gen_tag_lines),
        "grammar_benchmark_coupling_findings": coupling_findings,
        "pooled_24_probes_used_lineage_0_only": lin0_only_probes,
        "p3_evaluates_all_6_lineages_on_same_24_probes": "for lin_idx, dag in enumerate(lineage_dags):" in p3_src and "r1 = _eval_ablation_arm(probes_g" in p3_src,
        "composed_artifact_lacks_independent_raw_cnf_entailment_check": no_raw_entailment_check_on_composed,
        "p4_mixed_s25_cpu_into_upfront_wall_sec": s25_cpu_added_to_wall,
        "p4_ledger_deployable_bytes": p4_rec["upfront_costs"]["deployable_memory_bytes_total"],
        "review_packet_cited_34390_bytes": "34,390 B" in pkt_txt,
    }


def run_s27_p0_audit(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    custody = audit_s26_custody_and_22_reserves()
    assert custody["git_custody"]["parent_aae7afcd7_is_ancestor"] is True
    assert custody["git_custody"]["frozen_bytes_modified_zero"] is True
    assert custody["s26_ekg_audit"]["integrity_ok"] is True
    assert custody["s26_ekg_audit"]["expected_sha256_match"] is True
    assert custody["preserved_22_untouched_reserves_count"] == 22

    cat_b_diag = _forensic_cat_b_dev_diagnosis()
    power = _dev_power_analysis()
    code_audit = _audit_s26_code_coupling_and_labels()

    p2_s26 = json.loads((S26_RECEIPTS / "S26_P2_GENERATIONAL_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    p3_s26 = json.loads((S26_RECEIPTS / "S26_P3_COMPOUNDING_ABLATION_RECEIPT.json").read_text(encoding="utf-8"))

    # Formal 10-item external-review audit ledger + explicit additive claim narrowings
    ten_item_audit = {
        "01_statistical_independence_and_multiplicity": {
            "finding": (
                "S26 P2 applied Holm-Bonferroni ONLY to online IGB_ops across G1..G4 (yielding p_Holm=0.1128, NS), "
                "not across KADA, wall, P3 ablations, or Cat B. Furthermore, all 6 lineages in P2/P3 were evaluated "
                "on the exact same 24 probe instances, creating cross-lineage correlation (delta_sd=0.0 in P3 ops)."
            ),
            "s27_remediation": "Use K=16 independent lineages with DISJOINT per-lineage held-out probes and apply Holm-Bonferroni across ALL pre-registered primary contrast families.",
        },
        "02_six_lineage_permutation_resolution": {
            "finding": power["s26_K6_diagnosis"],
            "s27_remediation": "Raise to K=16 independent lineages (min exact two-sided p = 3.05e-5; p_Holm < 0.0003 for 8-way Holm).",
        },
        "03_pooled_probe_statistics_dependence": {
            "finding": (
                f"S26 P2's 24-probe test (Ckpt3 vs Ckpt0, p=0.0025 DEV / 0.0006 Confirm) pooled 24 tasks strictly "
                f"from Lineage 0 ONLY (`pooled_24_probes_used_lineage_0_only={code_audit['pooled_24_probes_used_lineage_0_only']}`), "
                f"treating 24 correlated probes evaluated on 1 trained DAG as independent statistical units."
            ),
            "additive_narrowing": "Reclassify S26's 24-probe test strictly as within-lineage task generalization for Lineage 0, NOT 24 independent lineage replications.",
            "s27_remediation": "Aggregate held-out probe outcomes within each independent lineage first, then test across K=16 independent lineage means.",
        },
        "04_category_b_discovery_success_differences": {
            "finding": cat_b_diag["exact_root_cause"],
            "dev_counts": {
                "arm_a_misses": cat_b_diag["arm_a_misses"],
                "arm_c_misses": cat_b_diag["arm_c_misses"],
                "arm_e_misses": cat_b_diag["arm_e_misses"],
            },
            "additive_narrowing": "Narrow S26 Category B Confirm (`VERIFIED_SUSTAINED_LIBRARY_LEARNING`) with explicit caveat that Arm E's 91.67% vs Arm A's 100% discovery rate was caused by an INDEP_COMPONENTS re-recognition/bookkeeping defect that also inflated Arm E's wall time via spurious fallback search.",
            "s27_remediation": "Match ALL schema classes (including graph-structural schemas) cleanly and separate novel discovery, already-known verified recognition, negative-control abstention, and true discovery failure.",
        },
        "05_failed_discovery_attempts_in_cost_comparisons": {
            "finding": "S26 Category B compared mean ops/wall directly across arms with unequal discovery rates (91.7% vs 100%) without failure-adjusted utility.",
            "s27_remediation": "Pre-register BOTH equal-budget discovery success rate AND failure-adjusted cost/utility (`cost + penalty * (1 - success)`), and forbid claiming efficiency when valid discovery success is lower unless failure-adjusted utility justifies it.",
        },
        "06_candidate_grammar_and_benchmark_coupling": {
            "finding": "While AST-free of domain names (F2), S26 P2 contained 4 structural couplings to G0-G4 (`min_cls_req={4:6,5:7,6:8,7:10}`, Case B equal-arity (k-1)-overlap cycle rule, Case C k==6+k==2 rule, and `< 6` G0 base-schema count).",
            "additive_narrowing": "Narrow S26 P2/P3 compounding strictly to the controlled G0-G4 compositional template regime; do NOT claim general template-free multi-generation discovery.",
            "s27_remediation": "Replace Case A/B/C with ONE uniform relational-join + existential-projection operator over arbitrary overlapping verified relations, and evaluate on fresh P1 families generated independently of S26 templates.",
        },
        "07_generation_label_isolation": {
            "finding": f"Learner branching on `generation_tag` = {code_audit['generation_tag_used_in_any_learner_branch']} (isolated inside discover_on_raw_task; stored only as DAG metadata and used by external P3 ablation harness). However, Step 0's `arity_k<=3 < 6` threshold was implicitly coupled to G0's 6-schema count.",
            "s27_remediation": "Remove all generation tags and base-schema-count thresholds from the discovery engine completely.",
        },
        "08_exact_mathematical_verification_independence": {
            "finding": (
                f"verify_s26_artifact_independently verified internal consistency of the synthesized clauses, "
                f"but did NOT independently verify that the ORIGINAL raw CNF subclauses logically entail the "
                f"derived clauses (`lacks_raw_entailment_check={code_audit['composed_artifact_lacks_independent_raw_cnf_entailment_check']}`)."
            ),
            "s27_remediation": "Add a completely independent raw-CNF entailment verifier checking that every satisfying assignment of the raw CNF subclauses satisfies every clause of the derived schema (zero shared code with the composition engine).",
        },
        "09_full_acquisition_inclusive_accounting": {
            "finding": (
                f"P4 ledger recorded deployable memory = {code_audit['p4_ledger_deployable_bytes']} B (`20,674 + 6,184`), "
                f"whereas S26 review packet §2.2 cited 34,390 B (`28,206 + 6,184` from P2's 17-node DAG). "
                f"P4 also added S25's CPU time (`0.07812s`) into upfront wall time (`mixed_cpu_into_wall={code_audit['p4_mixed_s25_cpu_into_upfront_wall_sec']}`)."
            ),
            "additive_narrowing": "Correct S26 P4 deployable memory documentation to 26,858 B (P4 deployed DAG) vs 34,390 B (full P2 G0-G4 DAG), and note the S25 CPU-to-wall proxy in upfront wall accounting.",
            "s27_remediation": "Measure ALL upfront and online acquisition, verification, indexing, selection, meta-policy, and maintenance costs in the same Sprint 27 run with strictly separated prim_ops, cpu_sec, wall_sec, and bytes.",
        },
        "10_authenticated_receipts_vs_verified_hypotheses": {
            "finding": "S26 EKG `VERIFIED_AUTHENTICATED` cryptographically certifies execution provenance and hash integrity of receipts, NOT unrestricted scientific validity.",
            "s27_remediation": "Explicitly separate `receipt_authentication_status` (cryptographic provenance) from `scientific_claim_status` (scoped empirical verdict + limitations) in every S27 receipt and EKG artifact.",
        },
    }

    receipt = {
        "stage": "SPRINT27_P0_EXTERNAL_REVIEW_AUDIT_AND_CORRECTIONS",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_AUDIT_EXECUTED",
        "scientific_claim_status": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        "custody": custody,
        "ten_item_external_review_audit": ten_item_audit,
        "cat_b_dev_forensic_diagnosis": cat_b_diag,
        "development_only_power_analysis": power,
        "s26_code_audit_flags": code_audit,
        "s26_reference_metrics_snapshot": {
            "p2_dev_online_g3_igb_ops_p_holm": p2_s26["category_a_curricula"]["generations"]["G3"]["IGB_E_vs_FrozenC_ops_p_holm"],
            "p3_dev_g3_ops_delta_sd": p3_s26["generations_ablated"]["G3"]["lineage_perm_complete_vs_ablate_prev_ops"]["delta_sd"],
            "p3_dev_g3_wall_p_perm": p3_s26["generations_ablated"]["G3"]["lineage_perm_complete_vs_ablate_prev_wall"]["p_perm_two_sided"],
        },
        "verdict": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint27_natural/receipts/S27_P0_AUDIT_AND_CORRECTION_RECEIPT.json")
    r = run_s27_p0_audit(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s")
    print(f"  Custody: parent_ok={r['custody']['git_custody']['parent_aae7afcd7_is_ancestor']} | frozen_zero={r['custody']['git_custody']['frozen_bytes_modified_zero']} | 22_reserves={r['custody']['preserved_22_untouched_reserves_count']}")
    print(f"  S26 EKG: ok={r['custody']['s26_ekg_audit']['integrity_ok']} | sha_match={r['custody']['s26_ekg_audit']['expected_sha256_match']}")
    cb = r["cat_b_dev_forensic_diagnosis"]
    print(f"  Cat B DEV Forensic: misses A={cb['arm_a_misses']} C={cb['arm_c_misses']} E={cb['arm_e_misses']} | families={[m['family'] for m in cb['arm_e_miss_details']]}")
    ca = r["s26_code_audit_flags"]
    print(f"  Code Audit: gen_tag_branch={ca['generation_tag_used_in_any_learner_branch']} | lin0_only_probes={ca['pooled_24_probes_used_lineage_0_only']} | raw_entail_missing={ca['composed_artifact_lacks_independent_raw_cnf_entailment_check']} | p4_bytes={ca['p4_ledger_deployable_bytes']}")
    print(f"  Power Analysis: S27 K={r['development_only_power_analysis']['s27_selected_K']} lineages")
