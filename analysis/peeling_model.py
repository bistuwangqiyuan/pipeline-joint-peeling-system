"""剥离力空间模型 — 从真实数据拟合，供后端实时模拟使用.

物理观察 (论文 5.7)：管道补口剥离力沿剥离方向呈
  "良好粘接平台 (~96 N) — 缺陷区下凹 (弱粘/气泡/脱粘, 0~30 N)"
的空间分布，幅值直方图呈明显双峰。

本模块：
1. 从代表性真实样本拟合双峰分布参数 (plateau / defect / 缺陷占比)；
2. 提供可复现 (按种子) 的合成剥离曲线生成器，复现上述物理形态，
   供后端模拟在无真实采集硬件时驱动实时大屏与试验数据。
"""
import os
import json
from functools import lru_cache

import numpy as np

from . import dataset as ds

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# 分离平台/缺陷两个总体的阈值 (N)
_BIMODAL_SPLIT_N = 50.0
FORCE_CAP_N = 1000.0  # S 型传感器量程上限


@lru_cache(maxsize=4)
def fit_params(sample_id=None):
    """从真实样本拟合双峰模型参数 (结果缓存)。"""
    sid = sample_id or ds.REPRESENTATIVE_PIPE
    path = ds.find_sample(sid)
    mat = ds.load_matrix(path)
    vals = mat[np.isfinite(mat)]

    high = vals[vals >= _BIMODAL_SPLIT_N]
    low = vals[vals < _BIMODAL_SPLIT_N]

    plateau_mean = float(np.mean(high)) if high.size else 96.0
    plateau_sd = float(np.std(high)) if high.size else 3.0
    defect_mean = float(np.mean(low)) if low.size else 18.0
    defect_sd = float(np.std(low)) if low.size else 8.0
    defect_fraction = float(low.size) / vals.size if vals.size else 0.25

    return {
        "sample_id": sid,
        "plateau_mean": round(plateau_mean, 3),
        "plateau_sd": round(plateau_sd, 3),
        "defect_mean": round(defect_mean, 3),
        "defect_sd": round(defect_sd, 3),
        "defect_fraction": round(defect_fraction, 4),
        "force_cap_n": FORCE_CAP_N,
        "n_strips_ref": int(mat.shape[1]),
        "n_positions_ref": int(mat.shape[0]),
    }


def generate_strip_curve(seed, n_points, params=None, max_travel_mm=None):
    """生成单条带可复现剥离曲线 (force[N], 长度 n_points)。

    形态：默认处于平台力附近，随机插入若干缺陷段 (下凹至缺陷力水平)，
    起剥端有一段上升过渡，叠加测量噪声。
    """
    p = params or fit_params()
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)

    plateau = rng.normal(p["plateau_mean"], p["plateau_sd"] * 0.4)
    force = np.full(n_points, plateau, dtype=float)

    # 起剥上升过渡 (前 ~3% 行程)
    ramp = max(3, int(n_points * 0.03))
    force[:ramp] *= np.linspace(0.05, 1.0, ramp)

    # 缺陷段：数量与 defect_fraction 相关
    target_defect = p["defect_fraction"]
    n_defects = rng.integers(1, 6)
    covered = 0
    for _ in range(n_defects):
        if covered / n_points >= target_defect * 1.2:
            break
        seg_len = int(rng.integers(max(5, n_points // 60), max(8, n_points // 12)))
        start = int(rng.integers(ramp, max(ramp + 1, n_points - seg_len)))
        end = min(n_points, start + seg_len)
        low_level = max(0.0, rng.normal(p["defect_mean"], p["defect_sd"]))
        # 平滑下凹 (余弦窗)
        win = np.hanning(end - start)
        force[start:end] = force[start:end] * (1 - win) + low_level * win
        covered += (end - start)

    # 平台波动 + 测量噪声
    wave = 0.02 * plateau * np.sin(np.linspace(0, rng.uniform(4, 10) * np.pi, n_points))
    noise = rng.normal(0, plateau * 0.01, n_points)
    force = force + wave + noise

    force = np.clip(force, 0.0, p["force_cap_n"])
    return np.round(force, 2)


def generate_test_matrix(test_seed, n_strips, n_points, params=None):
    """生成整个试验的力矩阵 [n_points, n_strips] (可复现)。"""
    p = params or fit_params()
    cols = []
    for s in range(n_strips):
        cols.append(generate_strip_curve(int(test_seed) * 1000 + s, n_points, p))
    return np.column_stack(cols)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    p = fit_params()
    out_path = os.path.join(OUT_DIR, "peeling_model_params.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(p, fh, ensure_ascii=False, indent=2)
    print("拟合模型参数 (来自 %s):" % p["sample_id"])
    print("  平台力 plateau = %.2f ± %.2f N" % (p["plateau_mean"], p["plateau_sd"]))
    print("  缺陷力 defect  = %.2f ± %.2f N" % (p["defect_mean"], p["defect_sd"]))
    print("  缺陷占比       = %.1f%%" % (p["defect_fraction"] * 100))
    print("已写出:", out_path)
    return p


if __name__ == "__main__":
    main()
