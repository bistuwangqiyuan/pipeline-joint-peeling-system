"""数据集统计 — 复现论文表5-4。

所有指标均由原始 CSV 直接计算，可复现，并与论文标称值对账。
运行: python -m analysis.stats
"""
import json
import os

import numpy as np

from . import dataset as ds

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# 论文表5-4 标称值 (用于对账)
PAPER_REFERENCE = {
    "board_samples": 674,
    "board_P300": 594,
    "board_P600": 80,
    "pipe_samples": 5,
    "total_strips": 9893,
    "total_points_approx": 3.55e6,
    "mean_force_n": 60.83,
    "mean_peak_force_n": 98.49,
    "representative_pass_rate_pct": 70.9,
    "dataset_pass_rate_pct": 47.5,
    "representative_sample": ds.REPRESENTATIVE_PIPE,
}


def compute(pass_threshold=ds.DEFAULT_PASS_THRESHOLD_N):
    """遍历全部试样，计算统计指标。返回 dict。"""
    counts = {"board_300": 0, "board_600": 0, "pipe_1016": 0, "pipe_1219": 0, "unknown": 0}
    total_strips = 0
    total_points = 0
    sum_force = 0.0
    pass_points = 0
    peak_values = []  # 每条带峰值

    rep_pass_rate = None
    rep_id = ds.REPRESENTATIVE_PIPE

    for sid, kind, path in ds.list_samples():
        counts[kind] = counts.get(kind, 0) + 1
        mat = ds.load_matrix(path)
        if mat.size == 0:
            continue
        n_strip = mat.shape[1]
        total_strips += n_strip

        finite = mat[np.isfinite(mat)]
        total_points += finite.size
        sum_force += float(np.sum(finite))
        pass_points += int(np.count_nonzero(finite >= pass_threshold))

        # 每条带峰值
        with np.errstate(all="ignore"):
            col_peaks = np.nanmax(mat, axis=0)
        peak_values.extend([float(v) for v in col_peaks if np.isfinite(v)])

        if sid == rep_id:
            rep_pass_rate = float(np.count_nonzero(finite >= pass_threshold)) / finite.size * 100.0

    mean_force = sum_force / total_points if total_points else 0.0
    mean_peak = float(np.mean(peak_values)) if peak_values else 0.0
    dataset_pass_rate = pass_points / total_points * 100.0 if total_points else 0.0

    board_samples = counts["board_300"] + counts["board_600"]
    pipe_samples = counts["pipe_1016"] + counts["pipe_1219"]

    result = {
        "pass_threshold_n": pass_threshold,
        "computed": {
            "board_samples": board_samples,
            "board_P300": counts["board_300"],
            "board_P600": counts["board_600"],
            "pipe_samples": pipe_samples,
            "pipe_1016": counts["pipe_1016"],
            "pipe_1219": counts["pipe_1219"],
            "total_strips": int(total_strips),
            "total_points": int(total_points),
            "mean_force_n": round(mean_force, 2),
            "mean_peak_force_n": round(mean_peak, 2),
            "representative_sample": rep_id,
            "representative_pass_rate_pct": round(rep_pass_rate, 1) if rep_pass_rate is not None else None,
            "dataset_pass_rate_pct": round(dataset_pass_rate, 1),
        },
        "paper_reference": PAPER_REFERENCE,
    }
    return result


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    result = compute()
    out_path = os.path.join(OUT_DIR, "dataset_stats.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    c = result["computed"]
    p = result["paper_reference"]
    print("=" * 64)
    print("剥离力数据集统计 (实算 vs 论文表5-4)")
    print("=" * 64)
    rows = [
        ("板型试样数量", c["board_samples"], p["board_samples"]),
        ("  P300 系列", c["board_P300"], p["board_P300"]),
        ("  P600 系列", c["board_P600"], p["board_P600"]),
        ("管道试样数量", c["pipe_samples"], p["pipe_samples"]),
        ("剥离条带总数", c["total_strips"], p["total_strips"]),
        ("力-位采样点总数", c["total_points"], f"~{p['total_points_approx']:.2e}"),
        ("平均剥离力 (N)", c["mean_force_n"], p["mean_force_n"]),
        ("平均峰值剥离力 (N)", c["mean_peak_force_n"], p["mean_peak_force_n"]),
        ("代表样本合格率 (%)", c["representative_pass_rate_pct"], p["representative_pass_rate_pct"]),
        ("全数据集合格率 (%)", c["dataset_pass_rate_pct"], p["dataset_pass_rate_pct"]),
    ]
    print(f"{'指标':<22}{'实算值':>16}{'论文值':>16}")
    for name, comp, paper in rows:
        print(f"{name:<22}{str(comp):>16}{str(paper):>16}")
    print("=" * 64)
    print(f"已写出: {out_path}")
    return result


if __name__ == "__main__":
    main()
