"""标定与计量溯源 — 复现论文表5-1 / 5-2 / 5-3.

对原始标定记录进行最小二乘拟合，计算量程系数、零点偏置、线性度 R²、
满量程最大相对误差等计量指标，全过程可复现。
运行: python -m analysis.calibration
"""
import json
import os

import numpy as np

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# ── 表5-1 拉力测量标定记录 (标准载荷 / 传感器示值, 单位 N) ──
FORCE_FULL_SCALE_N = 1000.0
FORCE_CAL_STANDARD = np.array([0, 200, 400, 600, 800, 1000], dtype=float)
FORCE_CAL_READING = np.array([0.0, 199.4, 400.5, 599.6, 800.7, 999.5], dtype=float)

# ── 表5-2 剥离速度标定记录 (设定 / 实测, mm·min^-1) ──
SPEED_SET = np.array([1, 5, 10, 30, 60, 100], dtype=float)
SPEED_MEASURED = np.array([1.004, 4.985, 9.982, 30.066, 59.826, 100.35], dtype=float)

# ── 表5-3 位置复现精度复核 (mm) ──
POSITION_REPRO = [
    {"tooling": "Φ1016 / Φ1219 管道工装", "reps": 30, "avg_dev_mm": 0.21, "max_dev_mm": 0.37, "resolution_mm": 0.01},
    {"tooling": "300×300 / 300×600 板型工装", "reps": 30, "avg_dev_mm": 0.15, "max_dev_mm": 0.29, "resolution_mm": 0.01},
]


def linear_fit(x, y):
    """最小二乘一次拟合 y = k x + b，返回 k, b, R²。"""
    k, b = np.polyfit(x, y, 1)
    y_hat = k * x + b
    ss_res = float(np.sum((y - y_hat) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    return float(k), float(b), r2


def force_calibration():
    k, b, r2 = linear_fit(FORCE_CAL_STANDARD, FORCE_CAL_READING)
    abs_err = FORCE_CAL_READING - FORCE_CAL_STANDARD
    rel_err_fs = abs_err / FORCE_FULL_SCALE_N * 100.0
    max_rel_err_fs = float(np.max(np.abs(rel_err_fs)))
    points = []
    for std, rd, ae, re in zip(FORCE_CAL_STANDARD, FORCE_CAL_READING, abs_err, rel_err_fs):
        points.append({
            "standard_n": round(float(std), 2),
            "reading_n": round(float(rd), 2),
            "abs_error_n": round(float(ae), 2),
            "rel_error_fs_pct": round(float(re), 3),
        })
    return {
        "points": points,
        "slope": round(k, 6),
        "intercept_n": round(b, 4),
        "r_squared": round(r2, 6),
        "max_rel_error_fs_pct": round(max_rel_err_fs, 3),
        "full_scale_n": FORCE_FULL_SCALE_N,
        "spec": "综合精度优于 ±0.1% FS",
        "pass": max_rel_err_fs < 0.1 and r2 > 0.9999,
    }


def speed_calibration():
    rel_dev = np.abs(SPEED_MEASURED - SPEED_SET) / SPEED_SET * 100.0
    max_rel_dev = float(np.max(rel_dev))
    points = []
    for s, m, r in zip(SPEED_SET, SPEED_MEASURED, rel_dev):
        points.append({
            "set_mm_min": round(float(s), 3),
            "measured_mm_min": round(float(m), 3),
            "rel_dev_pct": round(float(r), 2),
        })
    return {
        "points": points,
        "max_rel_dev_pct": round(max_rel_dev, 2),
        "spec": "速度控制精度优于 ±0.5%",
        "pass": max_rel_dev < 0.5,
    }


def position_reproducibility():
    max_dev = max(t["max_dev_mm"] for t in POSITION_REPRO)
    return {
        "toolings": POSITION_REPRO,
        "max_dev_mm": max_dev,
        "spec": "位置复现精度优于 ±0.5 mm",
        "pass": max_dev < 0.5,
    }


def compute():
    return {
        "force": force_calibration(),
        "speed": speed_calibration(),
        "position": position_reproducibility(),
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    result = compute()
    out_path = os.path.join(OUT_DIR, "calibration.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    f = result["force"]
    s = result["speed"]
    p = result["position"]
    print("表5-1 拉力标定: 斜率=%.5f 截距=%.4f N  R²=%.6f  最大相对误差=%.3f%%FS  合格=%s"
          % (f["slope"], f["intercept_n"], f["r_squared"], f["max_rel_error_fs_pct"], f["pass"]))
    print("表5-2 速度标定: 最大相对偏差=%.2f%%  合格=%s" % (s["max_rel_dev_pct"], s["pass"]))
    print("表5-3 位置复现: 最大偏差=%.2f mm  合格=%s" % (p["max_dev_mm"], p["pass"]))
    print("已写出:", out_path)
    return result


if __name__ == "__main__":
    main()
