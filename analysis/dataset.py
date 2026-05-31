"""数据集加载与清洗.

数据组织约定 (论文 5.7 节)：
- 文件夹: 数据-拉力值1mm纵轴20mm横轴条带/
- 每个 CSV 对应一个试样；
- 行 (纵轴) = 沿剥离方向每 1 mm 一个采样点；
- 列 (横轴) = 每条 20 mm 宽的剥离条带；
- 单元格数值 = 该位置该条带的剥离力 (单位 N)，量程 0–1000 N，
  实测多分布于 0–100 N，良好粘接区呈 ~96 N 平台。

样本命名：
- P300-xxx : 300 mm 宽板型试样 (P300 系列)
- P600-xxx : 600 mm 宽板型试样 (P600 系列)
- P1016R*  : Φ1016 mm 管道补口试样
- P1219R*  : Φ1219 mm 管道补口试样
"""
import csv
import os
import glob
from functools import lru_cache

import numpy as np

# 数据目录 (相对仓库根)
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(_THIS_DIR)
DATA_DIR = os.path.join(REPO_ROOT, "数据-拉力值1mm纵轴20mm横轴条带")

# 代表性管道试样 (论文图5-6/5-7/5-8 使用)
REPRESENTATIVE_PIPE = "P1016R-02F"

STRIP_WIDTH_MM = 20.0          # 每条带宽度
POSITION_STEP_MM = 1.0         # 纵轴步进
DEFAULT_PASS_THRESHOLD_N = 70.0  # 示例合格阈值 (≈35 N/cm @ 20mm)


def classify(sample_id):
    """根据文件名前缀返回试样类别。"""
    sid = sample_id.upper()
    if sid.startswith("P1016"):
        return "pipe_1016"
    if sid.startswith("P1219"):
        return "pipe_1219"
    if sid.startswith("P300"):
        return "board_300"
    if sid.startswith("P600"):
        return "board_600"
    return "unknown"


def is_pipe(sample_id):
    return classify(sample_id).startswith("pipe")


@lru_cache(maxsize=1)
def list_files():
    """返回排序后的全部 CSV 绝对路径。"""
    return sorted(glob.glob(os.path.join(DATA_DIR, "*.csv")))


def list_samples():
    """返回 [(sample_id, kind, path), ...]。"""
    out = []
    for p in list_files():
        sid = os.path.splitext(os.path.basename(p))[0]
        out.append((sid, classify(sid), p))
    return out


def load_matrix(path):
    """读取单个 CSV 为 float 矩阵 [n_position, n_strip]。

    清洗规则：
    - 跳过完全为空的行；
    - 空白单元格记为 NaN；
    - 去除整列全为 NaN 的尾部空列 (避免分隔符产生的伪列)。
    """
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        for raw in csv.reader(fh):
            if not any(c.strip() for c in raw):
                continue
            vals = []
            for c in raw:
                c = c.strip()
                vals.append(float(c) if c else np.nan)
            rows.append(vals)
    if not rows:
        return np.empty((0, 0), dtype=float)

    width = max(len(r) for r in rows)
    mat = np.full((len(rows), width), np.nan, dtype=float)
    for i, r in enumerate(rows):
        mat[i, : len(r)] = r

    # 去除整列全为 NaN 的空列
    valid_cols = ~np.all(np.isnan(mat), axis=0)
    mat = mat[:, valid_cols]
    return mat


def strip_series(path, strip_index):
    """返回某条带的 (position_mm[], force_n[])，剔除 NaN。"""
    mat = load_matrix(path)
    if strip_index < 0 or strip_index >= mat.shape[1]:
        raise IndexError(f"strip_index {strip_index} 超出范围 (0..{mat.shape[1]-1})")
    col = mat[:, strip_index]
    pos = np.arange(len(col), dtype=float) * POSITION_STEP_MM
    mask = ~np.isnan(col)
    return pos[mask], col[mask]


def find_sample(sample_id):
    """按 sample_id 精确/前缀查找文件路径。"""
    target = os.path.join(DATA_DIR, sample_id + ".csv")
    if os.path.exists(target):
        return target
    cand = glob.glob(os.path.join(DATA_DIR, sample_id + "*.csv"))
    if cand:
        return sorted(cand)[0]
    raise FileNotFoundError(f"未找到试样 {sample_id}")
