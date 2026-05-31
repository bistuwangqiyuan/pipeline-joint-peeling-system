"""直线位移剥离过程模拟器 (论文 5.3 / 5.4)。

在无真实采集硬件接入时，按论文剥离力空间模型驱动实时大屏与试验数据：
沿剥离方向 (位移 mm) 推进，30 条带并行采集，力值呈
"良好粘接平台 — 缺陷区下凹" 形态，幅值分布双峰。

模型参数由 analysis/peeling_model.py 从真实样本 P1016R-02F 离线拟合得到
(见 analysis/out/peeling_model_params.json)，此处固化为常量，使运行时
不依赖原始数据集与 numpy，便于 Serverless 部署，且全过程按种子可复现。
"""
import math
import random
import datetime
from functools import lru_cache

from .db import get_connection, USE_SQLITE

if not USE_SQLITE:
    import psycopg2.extras


# ── 拟合自真实数据 (P1016R-02F) 的剥离力模型参数 ──
PLATEAU_MEAN = 90.27     # 良好粘接平台力 (N)
PLATEAU_SD = 11.28
DEFECT_MEAN = 25.35      # 缺陷区力 (N)
DEFECT_SD = 9.61
DEFECT_FRACTION = 0.22   # 缺陷占比
FORCE_CAP_N = 1000.0     # S 型传感器量程上限

DEFAULT_SAMPLES = 240    # 单条带全行程采样点数
POINTS_PER_POLL = 5      # 每次轮询推进的采样点数
DEFAULT_STRIP_COUNT = 30


def new_seed():
    return random.randint(1, 2_000_000_000)


@lru_cache(maxsize=256)
def _strip_curve(seed, strip_number, n_samples):
    """生成单条带可复现剥离曲线 (返回 tuple)。"""
    rng = random.Random((int(seed) * 100003 + int(strip_number)) & 0x7FFFFFFF)
    plateau = rng.gauss(PLATEAU_MEAN, PLATEAU_SD * 0.4)
    force = [plateau] * n_samples

    # 起剥上升过渡 (前 ~3%)
    ramp = max(2, int(n_samples * 0.03))
    for i in range(ramp):
        force[i] *= 0.05 + 0.95 * (i / ramp)

    # 缺陷段
    n_defects = rng.randint(1, 5)
    covered = 0
    for _ in range(n_defects):
        if covered / n_samples >= DEFECT_FRACTION * 1.2:
            break
        seg = rng.randint(max(3, n_samples // 60), max(5, n_samples // 12))
        start = rng.randint(ramp, max(ramp + 1, n_samples - seg))
        end = min(n_samples, start + seg)
        low = max(0.0, rng.gauss(DEFECT_MEAN, DEFECT_SD))
        length = end - start
        for j in range(start, end):
            # 余弦窗平滑下凹
            w = 0.5 - 0.5 * math.cos(2 * math.pi * (j - start) / max(1, length - 1))
            force[j] = force[j] * (1 - w) + low * w
        covered += length

    # 平台波动 + 测量噪声
    freq = rng.uniform(4, 10)
    for i in range(n_samples):
        wave = 0.02 * plateau * math.sin(freq * math.pi * i / n_samples)
        noise = rng.gauss(0, plateau * 0.01)
        force[i] = min(FORCE_CAP_N, max(0.0, force[i] + wave + noise))
    return tuple(round(f, 2) for f in force)


def strip_force(seed, strip_number, idx, n_samples):
    curve = _strip_curve(seed, strip_number, n_samples)
    idx = max(0, min(n_samples - 1, idx))
    return curve[idx]


def advance(test_id, strip_count, seed, start_idx, n_samples, step_mm,
            speed, points=POINTS_PER_POLL):
    """推进若干采样点，写入 data_points，返回 (new_idx, inserted_rows)。"""
    now = datetime.datetime.utcnow()
    rows = []
    idx = start_idx
    end_idx = min(n_samples, start_idx + points)
    while idx < end_idx:
        position = round(idx * step_mm, 2)
        for sn in range(1, strip_count + 1):
            f = strip_force(seed, sn, idx, n_samples)
            rows.append((test_id, sn, position, f, round(speed, 3), now))
        idx += 1

    if rows:
        conn = get_connection()
        try:
            if USE_SQLITE:
                cur = conn.cursor()
                cur.executemany(
                    """INSERT INTO data_points
                       (test_id, strip_number, position_mm, force_n, speed, ts)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    rows
                )
                conn.commit()
            else:
                with conn.cursor() as cur:
                    psycopg2.extras.execute_values(
                        cur,
                        """INSERT INTO data_points
                           (test_id, strip_number, position_mm, force_n, speed, ts)
                           VALUES %s""",
                        rows
                    )
                    conn.commit()
        finally:
            conn.close()
    return idx, rows


def _stat(values):
    n = len(values)
    if n == 0:
        return 0.0, 0.0, 0.0, 0.0
    mean = sum(values) / n
    mx = max(values)
    mn = min(values)
    if n > 1:
        std = math.sqrt(sum((x - mean) ** 2 for x in values) / (n - 1))
    else:
        std = 0.0
    return mean, mx, mn, std


def compute_strip_results(test_id, pass_threshold=70.0):
    """从 data_points 按条带聚合统计 (avg/max/min/std + 合格判定)。"""
    conn = get_connection()
    try:
        cur = conn.cursor()
        if USE_SQLITE:
            cur.execute(
                "SELECT strip_number, force_n FROM data_points WHERE test_id = ? ORDER BY strip_number, position_mm",
                (test_id,)
            )
            recs = cur.fetchall()
            rows = [(r['strip_number'], r['force_n']) for r in recs]
        else:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c2:
                c2.execute(
                    "SELECT strip_number, force_n FROM data_points WHERE test_id = %s ORDER BY strip_number, position_mm",
                    (test_id,)
                )
                rows = [(r['strip_number'], float(r['force_n'])) for r in c2.fetchall()]
    finally:
        conn.close()

    by_strip = {}
    for sn, f in rows:
        by_strip.setdefault(int(sn), []).append(float(f))

    results = []
    for sn in sorted(by_strip):
        mean, mx, mn, std = _stat(by_strip[sn])
        results.append({
            'strip_number': sn,
            'avg_force': round(mean, 2),
            'max_force': round(mx, 2),
            'min_force': round(mn, 2),
            'std_force': round(std, 2),
            'pass_fail': mean >= pass_threshold,
        })
    return results


def compute_summary(test_id, pass_threshold=70.0):
    """整试验总体统计。"""
    results = compute_strip_results(test_id, pass_threshold)
    if not results:
        return {
            'strip_count': 0, 'avg_force': 0, 'max_force': 0, 'min_force': 0,
            'pass_count': 0, 'pass_rate': 0,
        }
    avgs = [r['avg_force'] for r in results]
    pass_count = sum(1 for r in results if r['pass_fail'])
    return {
        'strip_count': len(results),
        'avg_force': round(sum(avgs) / len(avgs), 2),
        'max_force': round(max(r['max_force'] for r in results), 2),
        'min_force': round(min(r['min_force'] for r in results), 2),
        'pass_count': pass_count,
        'pass_rate': round(pass_count / len(results) * 100, 1),
    }
