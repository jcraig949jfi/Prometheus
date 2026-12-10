"""Sprint 29 Adversarial, Custody, Symbolic Induction, Reversible Ablation & EKG Integrity Tests."""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint29_abstraction.s29_final_adjudication_and_ekg import PERMITTED_S29_VERDICTS
from comp_sprint29_abstraction.s29_p3_p4_parameterized_discovery import (
    _build_seed_base_dag,
    discover_parameterized_operators_autonomous,
    execute_parameterized_vocabulary_on_raw,
)
from comp_sprint29_abstraction.s29_substrate import (
    gen_s29_frontier_task,
    verify_parameterized_certificate_independent,
)

S29_DIR = Path(__file__).resolve().parents[1]
RECEIPTS_DIR = S29_DIR / "receipts"


def test_s29_all_16_falsification_attacks_and_zero_llm_spend() -> None:
    f16 = json.loads((RECEIPTS_DIR / "S29_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))
    assert f16["paid_llm_spend_usd"] == 0.0
    assert f16["n_total"] == 16
    assert f16["n_passed"] == 16
    assert f16["all_16_passed"] is True


def test_s29_level3_autonomous_discovery_and_witness_verification_unseen_L9() -> None:
    dag, _, _ = _build_seed_base_dag(20261229_88801)
    ops, _, proof_ops, _ = discover_parameterized_operators_autonomous(dag)
    assert len(ops) == 3
    assert proof_ops > 0
    assert all(op.proof_level == "LEVEL_3_VERIFIER_PROVEN_INDUCTION_ALL_N" for op in ops)

    rng = random.Random(20261229_88802)
    for fam in ("CHAIN_EQUIV_L9", "CYCLE_EQUIV_UNSAT_L9", "CHAIN_XOR_L8", "CHAIN_AND_L8", "HYBRID_AND6_XOR5"):
        finst = gen_s29_frontier_task(f"test_{fam}", "TEST", fam, rng)
        raw = strip_metadata(finst.cnf)
        res = execute_parameterized_vocabulary_on_raw(raw, dag, ops, enable_vocab_composition=True)
        assert res["found"] is True, f"Failed on {fam}"
        ok, reason = verify_parameterized_certificate_independent(raw, res["param_cert"])
        assert ok is True, f"Witness check failed on {fam}: {reason}"
        assert tuple(sorted(res["param_cert"]["ext_vars"])) == finst.target_ext_vars


def test_s29_non_associative_nand_chain_rejected_zero_false_positives() -> None:
    dag, _, _ = _build_seed_base_dag(20261229_88803)
    ops, _, _, _ = discover_parameterized_operators_autonomous(dag)
    rng = random.Random(20261229_88804)
    finst = gen_s29_frontier_task("test_nand", "TEST", "IND_NON_ASSOC_NAND_CHAIN_L4", rng)
    raw = strip_metadata(finst.cnf)
    res = execute_parameterized_vocabulary_on_raw(raw, dag, ops, enable_vocab_composition=True)
    # Must NEVER falsely fold non-associative NAND chain into an associative monoid!
    assert res["found"] is False


def test_s29_custody_31_historical_reserves_preserved_and_verdicts_valid() -> None:
    cust = json.loads((RECEIPTS_DIR / "S29_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    assert cust["paid_llm_spend_usd"] == 0.0
    assert cust["frozen_rso_and_s16_s28_bytes_modified"] == 0
    assert cust["preserved_historical_31_reserves_count"] == 31
    assert cust["admitted_mathematical_errors"] == 0
    assert cust["falsification_f1_to_f16_passed"] is True
    for rec in cust["consumed_reserves_never_reopened"].values():
        assert rec.get("reopened") is False
    for v in cust["final_scoped_verdicts"].values():
        assert v in PERMITTED_S29_VERDICTS
    assert cust["final_scoped_verdicts"]["UNRESTRICTED_RECURSIVE_SELF_IMPROVEMENT"] == "HELD"


def test_s29_final_ekg_sha256_chain_integrity() -> None:
    ekg = json.loads((RECEIPTS_DIR / "S29_FINAL_EKG.json").read_text(encoding="utf-8"))
    assert ekg["paid_llm_spend_usd"] == 0.0
    assert ekg["integrity_errors"] == []
    assert ekg["falsification_all_16_passed"] is True
    assert ekg["untouched_historical_31_reserves_preserved"] == 31
    chain = ekg["parent_s28_ekg_sha256"]
    for node in ekg["artifacts"]:
        fpath = S29_DIR / node["relative_path"]
        assert fpath.exists(), f"Missing {fpath}"
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert actual_sha == node["sha256"], f"SHA mismatch {node['artifact_id']}"
        chain = hashlib.sha256(f"{chain}|{node['artifact_id']}|{actual_sha}".encode("utf-8")).hexdigest()
        assert chain == node["chained_digest"]
    assert chain == ekg["root_chain_sha256"]
