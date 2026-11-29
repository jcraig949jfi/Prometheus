"""Sprint 12 Offline Baseline Calibration, Headroom Verification & Deterministic Replay Fixture Generator.

Runs 100% offline ($0.00 LLM spend) under externally enforced wall-clock deadlines (`EnforcedWallClockRunner`):
  1. Verifies `KM2023_REF` and `AIH2024_ADAPTIVE` on `CALIBRATION` (`N = 6`) and `DEV` (`N = 24`).
  2. Quantifies exact headroom above `witness_rank_upper_bound` on `DEV` (confirming non-saturation!).
  3. Saves deterministic neutral replay fixtures (`s12_failure_trace_v1`) + matched `SHUFFLED_CONTROL`
     fixtures validated by `assert_neutral_telemetry`.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint12_discovery.s12_benchmarks import build_s12_benchmarks
from comp_sprint12_discovery.s12_observatory import assert_neutral_telemetry, make_shuffled_control_trace
from comp_sprint12_discovery.s12_timing import EnforcedWallClockRunner


def run_offline_observatory_calibration(
    out_fixture_path: Path,
    *,
    dev_time_limit_sec: float = 0.25,
    cal_time_limit_sec: float = 0.25,
    seeds: tuple[int, ...] = (0, 1, 2),
) -> Dict[str, Any]:
    suites, manifests = build_s12_benchmarks()
    cal_tasks = suites["CALIBRATION"]
    dev_tasks = suites["DEV"]

    cal_rows: List[Dict[str, Any]] = []
    dev_rows: List[Dict[str, Any]] = []
    replay_traces: List[Dict[str, Any]] = []
    shuffled_traces: List[Dict[str, Any]] = []
    hard_kills = 0
    late_rejects = 0

    with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as runner:
        hw = runner.hardware_info

        # 1. Calibration set (certified optima)
        for t in cal_tasks:
            km_ranks, aih_ranks = [], []
            for sd in seeds:
                rk = runner.run_task(t.tensor, solver_kind="builtin", solver_name="KM2023_REF", time_limit_sec=cal_time_limit_sec, seed=sd)
                ra = runner.run_task(t.tensor, solver_kind="builtin", solver_name="AIH2024_ADAPTIVE", time_limit_sec=cal_time_limit_sec, seed=sd)
                km_ranks.append(rk["rank"]); aih_ranks.append(ra["rank"])
                hard_kills += int(rk["hard_killed"]) + int(ra["hard_killed"])
                late_rejects += rk["late_submissions_rejected"] + ra["late_submissions_rejected"]
            cal_rows.append(
                {
                    "task_id": t.task_id,
                    "dims": [t.tensor.na, t.tensor.nb, t.tensor.nc],
                    "base_rank": t.base_rank,
                    "certified_optimum_rank": t.certified_optimum_rank,
                    "km2023_med": int(statistics.median(km_ranks)),
                    "aih2024_med": int(statistics.median(aih_ranks)),
                }
            )

        # 2. Hard DEV set (unsaturated headroom check + neutral trace capture on first 6 stalled tasks)
        km_wall_sum = aih_wall_sum = 0.0
        km_cpu_sum = aih_cpu_sum = 0.0
        verify_sec_sum = 0.0
        init_overhead_vals: List[float] = []

        for idx, t in enumerate(dev_tasks):
            km_ranks, aih_ranks = [], []
            for sd in seeds:
                rec = idx < 6 and sd == 0
                rk = runner.run_task(
                    t.tensor,
                    solver_kind="builtin",
                    solver_name="KM2023_REF",
                    time_limit_sec=dev_time_limit_sec,
                    seed=sd,
                    record_trace=rec,
                )
                ra = runner.run_task(
                    t.tensor,
                    solver_kind="builtin",
                    solver_name="AIH2024_ADAPTIVE",
                    time_limit_sec=dev_time_limit_sec,
                    seed=sd,
                    record_trace=rec,
                )
                km_ranks.append(rk["rank"]); aih_ranks.append(ra["rank"])
                km_wall_sum += rk["wall_sec"]; aih_wall_sum += ra["wall_sec"]
                km_cpu_sum += float(rk["cpu_sec"] or 0.0); aih_cpu_sum += float(ra["cpu_sec"] or 0.0)
                verify_sec_sum += rk["verify_sec"] + ra["verify_sec"]
                init_overhead_vals.extend([rk["init_overhead_sec"], ra["init_overhead_sec"]])
                hard_kills += int(rk["hard_killed"]) + int(ra["hard_killed"])
                late_rejects += rk["late_submissions_rejected"] + ra["late_submissions_rejected"]

                if rec:
                    for tr in (rk["meta"]["trace"], ra["meta"]["trace"]):
                        assert_neutral_telemetry(tr)
                        replay_traces.append(tr)
                        shuf = make_shuffled_control_trace(tr, seed=100 + idx)
                        assert_neutral_telemetry(shuf)
                        shuffled_traces.append(shuf)

            dev_rows.append(
                {
                    "task_id": t.task_id,
                    "dims": [t.tensor.na, t.tensor.nb, t.tensor.nc],
                    "family": t.family,
                    "start_kind": t.start_kind,
                    "base_rank": t.base_rank,
                    "witness_rank_upper_bound": t.witness_rank_upper_bound,
                    "km2023_med": int(statistics.median(km_ranks)),
                    "aih2024_med": int(statistics.median(aih_ranks)),
                    "km2023_seed_range": max(km_ranks) - min(km_ranks),
                    "aih2024_seed_range": max(aih_ranks) - min(aih_ranks),
                }
            )

    base_tot = sum(r["base_rank"] for r in dev_rows)
    wit_tot = sum(r["witness_rank_upper_bound"] for r in dev_rows)
    km_tot = sum(r["km2023_med"] for r in dev_rows)
    aih_tot = sum(r["aih2024_med"] for r in dev_rows)

    summary = {
        "hardware": hw,
        "manifests": manifests,
        "dev_time_limit_sec": dev_time_limit_sec,
        "seeds": list(seeds),
        "calibration_summary": cal_rows,
        "dev_headroom_summary": {
            "n_tasks": len(dev_rows),
            "base_rank_total": base_tot,
            "witness_rank_upper_bound_total": wit_tot,
            "km2023_total": km_tot,
            "aih2024_total": aih_tot,
            "km2023_headroom_above_witness_ub": km_tot - wit_tot,
            "aih2024_headroom_above_witness_ub": aih_tot - wit_tot,
            "km2023_mean_seed_range": round(statistics.mean(r["km2023_seed_range"] for r in dev_rows), 3),
            "aih2024_mean_seed_range": round(statistics.mean(r["aih2024_seed_range"] for r in dev_rows), 3),
            "km2023_total_wall_sec": round(km_wall_sum, 3),
            "aih2024_total_wall_sec": round(aih_wall_sum, 3),
            "km2023_total_cpu_sec": round(km_cpu_sum, 3),
            "aih2024_total_cpu_sec": round(aih_cpu_sum, 3),
            "total_verify_sec": round(verify_sec_sum, 4),
            "median_init_overhead_sec": round(statistics.median(init_overhead_vals), 6),
            "hard_kills": hard_kills,
            "late_submissions_rejected": late_rejects,
        },
        "dev_rows": dev_rows,
        "replay_traces_count": len(replay_traces),
        "replay_traces": replay_traces,
        "shuffled_control_traces": shuffled_traces,
    }
    out_fixture_path.parent.mkdir(parents=True, exist_ok=True)
    out_fixture_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import sys
    out_p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("comp_sprint12_discovery/fixtures/s12_dev_replay_fixtures.json")
    res = run_offline_observatory_calibration(out_p)
    ds = res["dev_headroom_summary"]
    print(f"CALIBRATION (N={len(res['calibration_summary'])}):")
    for r in res["calibration_summary"]:
        print(f"  {r['task_id']:16s}: opt={r['certified_optimum_rank']:2d} | KM2023={r['km2023_med']:2d} | AIH2024={r['aih2024_med']:2d}")
    print(f"\nDEV UNSATURATED HEADROOM (N={ds['n_tasks']}, 0.25s enforced wall-clock, 3-seed median):")
    print(f"  Base={ds['base_rank_total']} | Witness_UB={ds['witness_rank_upper_bound_total']}")
    print(f"  KM2023_REF     = {ds['km2023_total']} (headroom above witness UB: +{ds['km2023_headroom_above_witness_ub']}, wall={ds['km2023_total_wall_sec']}s, cpu={ds['km2023_total_cpu_sec']}s)")
    print(f"  AIH2024_ADAPT  = {ds['aih2024_total']} (headroom above witness UB: +{ds['aih2024_headroom_above_witness_ub']}, wall={ds['aih2024_total_wall_sec']}s, cpu={ds['aih2024_total_cpu_sec']}s)")
    print(f"  Verify={ds['total_verify_sec']}s | MedInit={ds['median_init_overhead_sec']}s | HardKills={ds['hard_kills']} | LateRejects={ds['late_submissions_rejected']}")
    print(f"  Replay Fixtures Saved: {res['replay_traces_count']} neutral + {len(res['shuffled_control_traces'])} shuffled -> {out_p}")
