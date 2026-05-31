"""图表生成 — 复现论文图5-6 / 5-7 / 5-8 / 6-1 与标定图.

全部图表由原始 CSV / 标定记录直接计算并绘制，高端深蓝科技工业风，
输出 PNG 至 analysis/out/figures/。
运行: python -m analysis.figures
"""
import os

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from . import dataset as ds
from . import calibration as cal

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
FIG_DIR = os.path.join(OUT_DIR, "figures")

# ── 科技蓝主题 ──
BG = "#0a0e27"
PANEL = "#0d1430"
CYAN = "#22d3ee"
BLUE = "#3b82f6"
GREEN = "#34d399"
AMBER = "#fbbf24"
RED = "#f87171"
GRID = "#1e2a52"
TEXT = "#cbd5f5"

PIPE_CMAP = LinearSegmentedColormap.from_list(
    "pipe", ["#0a1a3a", "#0e3a6b", "#1565c0", "#22d3ee", "#7af0ff", "#eafcff"]
)


def _style_ax(ax, title=None, xlabel=None, ylabel=None):
    ax.set_facecolor(PANEL)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.tick_params(colors=TEXT, labelsize=9)
    ax.grid(True, color=GRID, linewidth=0.6, alpha=0.6)
    if title:
        ax.set_title(title, color="#eaf2ff", fontsize=12, fontweight="bold", pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=TEXT, fontsize=10)
    if ylabel:
        ax.set_ylabel(ylabel, color=TEXT, fontsize=10)


def _new_fig(w=9, h=5):
    fig = plt.figure(figsize=(w, h), facecolor=BG, dpi=130)
    return fig


def _setup_font():
    for f in ["Microsoft YaHei", "SimHei", "DejaVu Sans"]:
        try:
            matplotlib.rcParams["font.sans-serif"] = [f]
            break
        except Exception:
            continue
    matplotlib.rcParams["axes.unicode_minus"] = False


def fig_force_displacement(sample_id=None, strip_index=None, save=True):
    """图5-6 实测拉力-位移曲线 (代表性条带)。"""
    sid = sample_id or ds.REPRESENTATIVE_PIPE
    path = ds.find_sample(sid)
    mat = ds.load_matrix(path)
    if strip_index is None:
        strip_index = min(29, mat.shape[1] - 1)  # 论文用第30条带
    pos, force = ds.strip_series(path, strip_index)

    fig = _new_fig(10, 4.6)
    ax = fig.add_subplot(111)
    ax.plot(pos, force, color=CYAN, linewidth=1.3, alpha=0.95)
    ax.fill_between(pos, force, color=CYAN, alpha=0.12)
    ax.axhline(np.nanmean(force), color=AMBER, linestyle="--", linewidth=1,
               label="均值 %.1f N" % np.nanmean(force))
    ax.axhline(ds.DEFAULT_PASS_THRESHOLD_N, color=RED, linestyle=":", linewidth=1,
               label="合格阈值 %.0f N" % ds.DEFAULT_PASS_THRESHOLD_N)
    _style_ax(ax, "实测拉力-位移曲线  (%s 第%d条带)" % (sid, strip_index + 1),
              "剥离位移 / mm", "剥离力 / N")
    ax.set_ylim(0, max(105, np.nanmax(force) * 1.1))
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, fontsize=9)
    fig.tight_layout()
    if save:
        os.makedirs(FIG_DIR, exist_ok=True)
        p = os.path.join(FIG_DIR, "fig5-6_force_displacement.png")
        fig.savefig(p, facecolor=BG)
        plt.close(fig)
        return p
    return fig


def fig_heatmap(sample_id=None, save=True):
    """图5-7 剥离力空间分布热力图 (全部条带矩阵)。"""
    sid = sample_id or ds.REPRESENTATIVE_PIPE
    path = ds.find_sample(sid)
    mat = ds.load_matrix(path)

    fig = _new_fig(10, 5.2)
    ax = fig.add_subplot(111)
    extent = [0.5, mat.shape[1] + 0.5, mat.shape[0] * ds.POSITION_STEP_MM, 0]
    im = ax.imshow(mat, aspect="auto", cmap=PIPE_CMAP, extent=extent,
                   vmin=0, vmax=max(100, np.nanmax(mat)))
    _style_ax(ax, "补口剥离力空间分布热力图  (%s)" % sid, "条带编号 (每条 20 mm)", "剥离位移 / mm")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label("剥离力 / N", color=TEXT)
    cb.ax.yaxis.set_tick_params(color=TEXT)
    plt.setp(plt.getp(cb.ax.axes, "yticklabels"), color=TEXT)
    fig.tight_layout()
    if save:
        os.makedirs(FIG_DIR, exist_ok=True)
        p = os.path.join(FIG_DIR, "fig5-7_heatmap.png")
        fig.savefig(p, facecolor=BG)
        plt.close(fig)
        return p
    return fig


def fig_histogram(sample_id=None, save=True):
    """图5-8 剥离力幅值分布直方图 (双峰)。"""
    sid = sample_id or ds.REPRESENTATIVE_PIPE
    path = ds.find_sample(sid)
    mat = ds.load_matrix(path)
    vals = mat[np.isfinite(mat)]

    fig = _new_fig(10, 4.6)
    ax = fig.add_subplot(111)
    n, bins, patches = ax.hist(vals, bins=60, color=BLUE, alpha=0.85, edgecolor=PANEL)
    # 高/低区着色
    for i in range(len(patches)):
        center = 0.5 * (bins[i] + bins[i + 1])
        patches[i].set_facecolor(GREEN if center >= ds.DEFAULT_PASS_THRESHOLD_N else AMBER)
    ax.axvline(ds.DEFAULT_PASS_THRESHOLD_N, color=RED, linestyle="--", linewidth=1.2,
               label="合格阈值 %.0f N" % ds.DEFAULT_PASS_THRESHOLD_N)
    pass_rate = np.count_nonzero(vals >= ds.DEFAULT_PASS_THRESHOLD_N) / vals.size * 100
    _style_ax(ax, "补口剥离力幅值分布直方图  (%s, 合格率 %.1f%%)" % (sid, pass_rate),
              "剥离力 / N", "采样点频数")
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, fontsize=9)
    fig.tight_layout()
    if save:
        os.makedirs(FIG_DIR, exist_ok=True)
        p = os.path.join(FIG_DIR, "fig5-8_histogram.png")
        fig.savefig(p, facecolor=BG)
        plt.close(fig)
        return p
    return fig


def fig_api_latency(save=True):
    """图6-1 不同并发用户下 API 响应延迟 (表6-4)。"""
    concurrency = [1, 5, 10, 20]
    series = {
        "/api/projects": [128, 198, 286, 412],
        "/api/tests": [142, 215, 308, 446],
        "/api/data": [165, 248, 347, 489],
    }
    colors = [CYAN, GREEN, AMBER]
    fig = _new_fig(9, 4.8)
    ax = fig.add_subplot(111)
    x = np.arange(len(concurrency))
    width = 0.25
    for i, (k, v) in enumerate(series.items()):
        ax.bar(x + (i - 1) * width, v, width, label=k, color=colors[i], alpha=0.9)
    ax.axhline(500, color=RED, linestyle="--", linewidth=1.2, label="目标 ≤500 ms")
    ax.set_xticks(x)
    ax.set_xticklabels(["%d 并发" % c for c in concurrency])
    _style_ax(ax, "不同并发用户下 API 平均响应延迟", None, "平均响应延迟 / ms")
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, fontsize=9)
    fig.tight_layout()
    if save:
        os.makedirs(FIG_DIR, exist_ok=True)
        p = os.path.join(FIG_DIR, "fig6-1_api_latency.png")
        fig.savefig(p, facecolor=BG)
        plt.close(fig)
        return p
    return fig


def fig_force_calibration(save=True):
    """标定图: 拉力标定线性拟合 (表5-1)。"""
    c = cal.force_calibration()
    std = np.array([p["standard_n"] for p in c["points"]])
    rd = np.array([p["reading_n"] for p in c["points"]])
    fig = _new_fig(7, 5)
    ax = fig.add_subplot(111)
    ax.scatter(std, rd, color=CYAN, s=60, zorder=3, label="标定点")
    xs = np.linspace(0, 1000, 100)
    ax.plot(xs, c["slope"] * xs + c["intercept_n"], color=AMBER, linewidth=1.5,
            label="拟合 y=%.4fx%+.2f\nR²=%.5f" % (c["slope"], c["intercept_n"], c["r_squared"]))
    _style_ax(ax, "S型拉压力传感器标定 (0–1000 N)", "标准载荷 / N", "传感器示值 / N")
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, fontsize=9)
    fig.tight_layout()
    if save:
        os.makedirs(FIG_DIR, exist_ok=True)
        p = os.path.join(FIG_DIR, "fig5-1_force_calibration.png")
        fig.savefig(p, facecolor=BG)
        plt.close(fig)
        return p
    return fig


def generate_all():
    _setup_font()
    os.makedirs(FIG_DIR, exist_ok=True)
    outputs = [
        fig_force_displacement(),
        fig_heatmap(),
        fig_histogram(),
        fig_api_latency(),
        fig_force_calibration(),
    ]
    return outputs


def main():
    outs = generate_all()
    for p in outs:
        print("已生成:", p)


if __name__ == "__main__":
    main()
