"""Priority 0.5 — Independent Semantic Re-Audit of All 8 Sprint 12 Hypotheses (`s12_hyp_01`..`s12_hyp_08`).

Preserves original Sprint 12 receipts byte-for-byte untouched while independently auditing every
submitted Sprint 12 hypothesis using ONLY verifier-owned semantic evaluators, non-vacuity checks,
targeted adversarial edge cases, and verifier-owned Z3 formal certificates (zero trust in
model-written `check_instance()` code).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint13_structure.s13_verifier import CanonicalClaim, verify_canonical_claim


AUDIT_TARGETS = [
    ("s12_hyp_01", "s12_hyp_01_bucket_degree", "Shared-factor bucket law: reduced flip_degree == sum C(k,2) <= C(R,2)", {"num_trials": 600, "na": 5, "nb": 5, "nc": 5, "min_rank": 2, "max_rank": 14}, False),
    ("s12_hyp_02", "s12_hyp_02_span_injectivity", "Reduced fixed-point bucket injectivity & factor-span >= flattening rank", {"num_trials": 600, "na": 5, "nb": 5, "nc": 5, "min_rank": 2, "max_rank": 14}, False),
    ("s12_hyp_03", "s12_hyp_03_flattening_sandwich", "Flattening-rank / bucket-count sandwich law (R-U <= B(R,U) <= P <= C(R-rho+1,2))", {"num_trials": 600, "na": 5, "nb": 5, "nc": 5, "min_rank": 2, "max_rank": 14}, False),
    ("s12_hyp_04", "s12_hyp_04_flip_merge_locality", "Flip-merge locality & forbidden-pattern law on flippable pairs", {"num_trials": 600, "na": 4, "nb": 4, "nc": 4, "min_rank": 3, "max_rank": 12}, False),
    ("s12_hyp_05", "s12_hyp_05_bucket_transport", "Exact one-flip bucket-transport Delta-F identity", {"num_trials": 600, "na": 4, "nb": 4, "nc": 4, "min_rank": 3, "max_rank": 12}, False),
    ("s12_hyp_06", "s12_hyp_06_gallai_triangles", "Two-colour-free triangle (Gallai) law of reduced share graph G(D)", {"num_trials": 600, "na": 4, "nb": 4, "nc": 4, "min_rank": 3, "max_rank": 14}, True),
    ("s12_hyp_07", "s12_hyp_07_slice_contraction_lb", "Flip-invariant slice-contraction rank averaging lower bound R >= B_m(T)", {"num_trials": 350, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 10}, False),
    ("s12_hyp_08", "s12_hyp_08_bucket_slice_packing", "Bucket-slice Sylvester/packing rank law (k<=5 nonzero; first zero-sum at k=6)", {"num_trials": 600, "na": 4, "nb": 4, "nc": 4, "min_rank": 4, "max_rank": 16}, False),
]


def run_independent_s12_audit() -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for idx, (hid, ckind, desc, dspec, has_univ_z3) in enumerate(AUDIT_TARGETS, start=1):
        claim = CanonicalClaim(
            claim_id=f"p0_audit_{hid}",
            claim_kind=ckind,
            domain_spec=dspec,
            parameters={},
        )
        emp = verify_canonical_claim(claim, min_witnesses=20, seed=20261129_500 + idx)

        formal_res = None
        if has_univ_z3:
            z3_claim = CanonicalClaim(
                claim_id=f"p0_z3_{hid}",
                claim_kind=ckind,
                domain_spec={},
                parameters={"use_verifier_prover": True},
            )
            formal_res = verify_canonical_claim(z3_claim)

        # For s12_hyp_08, ALSO run verifier-owned bounded Z3 checks at k=3,4,5 (UNSAT) and k=6 (SAT witness!)
        bounded_z3: Dict[str, Any] = {}
        if hid == "s12_hyp_08":
            for k_val, n_bits in ((3, 4), (4, 4), (5, 4), (6, 3)):
                bc = CanonicalClaim(
                    claim_id=f"p0_z3_h08_k{k_val}",
                    claim_kind="s12_hyp_08_no_zerosum_bounded",
                    domain_spec={},
                    parameters={"use_verifier_prover": True, "k": k_val, "n_bits": n_bits},
                    bound_spec={"k": k_val, "n_bits": n_bits},
                )
                bounded_z3[f"k={k_val}_n={n_bits}"] = verify_canonical_claim(bc)

        final_tier = "FORMALLY_VERIFIED" if (formal_res and formal_res["status"] == "PROVEN") else (
            "STRUCTURAL_INFERENCE" if emp["status"] == "EMPIRICALLY_SUPPORTED" else "FALSIFIED_OR_UNRESOLVED"
        )
        rows.append(
            {
                "hypothesis_id": hid,
                "canonical_kind": ckind,
                "description": desc,
                "independent_empirical_status": emp["status"],
                "non_vacuous_witnesses": emp["witnesses_checked"],
                "verifier_owned_formal_z3": formal_res,
                "bounded_z3_checks": bounded_z3,
                "s13_promotion_tier": final_tier,
                "receipt_sha256": emp["receipt_sha256"],
            }
        )
    return {"audited_count": len(rows), "rows": rows}


if __name__ == "__main__":
    res = run_independent_s12_audit()
    for r in res["rows"]:
        fz = r["verifier_owned_formal_z3"]["status"] if r["verifier_owned_formal_z3"] else "none"
        bz = {k: v["status"] for k, v in r["bounded_z3_checks"].items()}
        print(
            f"  {r['hypothesis_id']}: emp={r['independent_empirical_status']:21s} (w={r['non_vacuous_witnesses']:4d}) "
            f"| z3_univ={fz:6s} | z3_bnd={bz} | tier={r['s13_promotion_tier']}"
        )
