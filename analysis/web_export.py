"""导出供前端 /api/dataset 使用的精简 JSON (无需在运行时依赖原始 CSV / numpy)。

生成 analysis/out/web/ 下：
- dataset_web.json : 统计 + 标定 + 模型参数 + 代表样本曲线/热力图/直方图 + 样本清单
运行: python -m analysis.web_export
"""
import json
import os

import numpy as np

from . import dataset as ds
from . import stats as stats_mod
from . import calibration as cal
from . import peeling_model as pm

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
WEB_DIR = os.path.join(OUT_DIR, "web")


def _curve(sample_id, strip_index, max_points=400):
    path = ds.find_sample(sample_id)
    mat = ds.load_matrix(path)
    si = min(strip_index, mat.shape[1] - 1)
    pos, force = ds.strip_series(path, si)
    if len(pos) > max_points:
        step = len(pos) // max_points + 1
        pos, force = pos[::step], force[::step]
    return {
        "sample_id": sample_id,
        "strip_index": si + 1,
        "position": [round(float(x), 1) for x in pos],
        "force": [round(float(x), 2) for x in force],
        "mean": round(float(np.mean(force)), 2),
        "peak": round(float(np.max(force)), 2),
    }


def _heatmap(sample_id, max_rows=140, max_cols=90):
    path = ds.find_sample(sample_id)
    mat = ds.load_matrix(path)
    rows, cols = mat.shape
    rstep = max(1, rows // max_rows)
    cstep = max(1, cols // max_cols)
    sub = mat[::rstep, ::cstep]
    sub = np.nan_to_num(sub, nan=0.0)
    return {
        "sample_id": sample_id,
        "n_position": rows,
        "n_strip": cols,
        "row_step_mm": rstep * ds.POSITION_STEP_MM,
        "matrix": [[round(float(v), 1) for v in r] for r in sub],
    }


def _histogram(sample_id, bins=60):
    path = ds.find_sample(sample_id)
    mat = ds.load_matrix(path)
    vals = mat[np.isfinite(mat)]
    counts, edges = np.histogram(vals, bins=bins, range=(0, max(100.0, float(np.max(vals)))))
    pass_rate = float(np.count_nonzero(vals >= ds.DEFAULT_PASS_THRESHOLD_N)) / vals.size * 100
    return {
        "sample_id": sample_id,
        "bins": [{"x": round(float(0.5 * (edges[i] + edges[i + 1])), 1),
                  "count": int(counts[i])} for i in range(len(counts))],
        "pass_threshold": ds.DEFAULT_PASS_THRESHOLD_N,
        "pass_rate": round(pass_rate, 1),
    }


def build():
    os.makedirs(WEB_DIR, exist_ok=True)
    rep = ds.REPRESENTATIVE_PIPE
    # 样本清单 (限量, 供前端下拉)
    samples = []
    for sid, kind, _ in ds.list_samples():
        samples.append({"id": sid, "kind": kind})
    kinds_count = {}
    for s in samples:
        kinds_count[s["kind"]] = kinds_count.get(s["kind"], 0) + 1
    sample_choices = [s for s in samples if ds.is_pipe(s["id"])][:8]
    sample_choices += [s for s in samples if s["kind"] == "board_300"][:4]
    sample_choices += [s for s in samples if s["kind"] == "board_600"][:4]

    data = {
        "stats": stats_mod.compute(),
        "calibration": cal.compute(),
        "model_params": pm.fit_params(),
        "representative": rep,
        "curve": _curve(rep, 29),
        "heatmap": _heatmap(rep),
        "histogram": _histogram(rep),
        "sample_choices": sample_choices,
        "kinds_count": kinds_count,
        "total_samples": len(samples),
    }
    out_path = os.path.join(WEB_DIR, "dataset_web.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    return out_path


def main():
    p = build()
    size_kb = os.path.getsize(p) / 1024
    print(f"已导出前端数据集 JSON: {p} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
