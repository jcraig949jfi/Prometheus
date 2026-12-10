"""Sprint 28 Adversarial, Custody, Native-Kernel Differential & EKG Integrity Tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint27_natural.s27_engine import S27KnowledgeDAG, verify_raw_cnf_entailment_independent
from comp_sprint28_coupled.s28_final_adjudication_and_ekg import PERMITTED_S28_VERDICTS
from comp_sprint28_coupled.s28_p5_native_kernel import S28NativeKernel, run_differential_verification_f15
from comp_sprint28_coupled.s28_substrate import adjudicate_s28_task, discover_s28_task_with_artifact, gen_s28_task
import random

S28_DIR = Path(__file__).resolve().parents[1]
RECEIPTS_DIR = S28_DIR / "receipts"


def test_s28_all_18_falsification_attacks_and_zero_llm_spend() -> None:
    f18 = json.loads((RECEIPTS_DIR / "S28_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))
    assert f18["paid_llm_spend_usd"] == 0.0
    assert f18["n_total"] == 18
    assert f18["n_passed"] == 18
    assert f18["all_18_passed"] is True


def test_s28_f1_exact_target_semantic_adjudication_rejects_maj3_distractor() -> None:
    rng = random.Random(20261210_77701)
    dag = S27KnowledgeDAG()
    inst_maj = gen_s28_task("t_maj", "TEST", "BASE_MAJ3", rng, bg_extra_vars=6, bg_clauses=8)
    r_maj = discover_s28_task_with_artifact(strip_metadata(inst_maj), dag, enable_composition=True, register_updates=True)
    assert r_maj["found"] is True
    ev = adjudicate_s28_task("DISTRACTOR_VALID_PLUS_XOR_AND4", r_maj, dag)
    assert ev["status"] == "VALID_OFF_TARGET"
    assert ev["exact_ok"] is False
    assert ev["valid_off_target"] is True


def test_s28_f15_native_c99_kernel_differential_and_corrupted_certificates() -> None:
    kernel = S28NativeKernel.compile_and_load()
    diff = run_differential_verification_f15(kernel)
    assert diff["f15_passed"] is True
    assert diff["semantic_divergences"] == 0
    assert diff["corrupted_and_boundary_passed"] == 12
    assert diff["total_differential_tests"] >= 1000


def test_s28_custody_31_untouched_reserves_and_gated_confirmation_discipline() -> None:
    cust = json.loads((RECEIPTS_DIR / "S28_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    assert cust["paid_llm_spend_usd"] == 0.0
    assert cust["frozen_rso_and_s16_s27_bytes_modified"] == 0
    assert cust["preserved_historical_27_reserves_count"] == 27
    assert cust["preserved_fresh_s28_reserves_count"] == 4
    assert cust["total_untouched_reserves_in_custody_count"] == 31
    assert cust["admitted_mathematical_errors"] == 0
    # Held / conventional-only confirmation splits MUST remain untouched!
    for key in (
        "S28_S28_P1_META_CONFIRM",
        "S28_S28_P1_FAMILY_HOLDOUT_CONFIRM",
        "S28_S28_P3_COUPLED_CONFIRM",
        "S28_S28_P3_PROBES_CONFIRM",
    ):
        assert key in cust["untouched_reserves_registry"]
    # Consumed reserves must never be reopened
    for rec in cust["consumed_reserves_never_reopened"].values():
        assert rec.get("reopened") is False
    # All verdicts strictly in permitted Sprint 28 set, and RSI strictly held!
    for v in cust["final_scoped_verdicts"].values():
        assert v in PERMITTED_S28_VERDICTS
    assert cust["final_scoped_verdicts"]["RECURSIVE_SELF_IMPROVEMENT"] == "HELD"


def test_s28_final_ekg_sha256_chain_integrity() -> None:
    ekg = json.loads((RECEIPTS_DIR / "S28_FINAL_EKG.json").read_text(encoding="utf-8"))
    assert ekg["paid_llm_spend_usd"] == 0.0
    assert ekg["integrity_errors"] == []
    assert ekg["falsification_all_18_passed"] is True
    assert ekg["untouched_reserves_preserved_count"] == 31
    chain = ekg["parent_s27_ekg_sha256"]
    for node in ekg["artifacts"]:
        fpath = S28_DIR / node["relative_path"]
        assert fpath.exists(), f"Missing artifact {fpath}"
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert actual_sha == node["sha256"], f"SHA mismatch for {node['artifact_id']}"
        chain = hashlib.sha256(f"{chain}|{node['artifact_id']}|{actual_sha}".encode("utf-8")).hexdigest()
        assert chain == node["chained_digest"]
    assert chain == ekg["root_chain_sha256"]
