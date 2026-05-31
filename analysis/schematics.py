"""高端示意图生成 — 用例图/系统架构/ER图/试验流程/机械结构/控制电路.

全部以 matplotlib 程序化绘制 (深蓝科技工业风)，文字标签准确、可复现，
输出 PNG 至 analysis/out/figures/。运行: python -m analysis.schematics
"""
import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Ellipse, Circle, Rectangle, Polygon

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
FIG_DIR = os.path.join(OUT_DIR, "figures")

BG = "#0a0e27"
PANEL = "#101a3d"
PANEL2 = "#13265a"
CYAN = "#22d3ee"
BLUE = "#3b82f6"
GREEN = "#34d399"
AMBER = "#fbbf24"
RED = "#f87171"
PURPLE = "#a78bfa"
GRID = "#24407e"
TEXT = "#dbe6ff"
DIM = "#9fb3e0"


def _setup_font():
    for f in ["Microsoft YaHei", "SimHei", "DejaVu Sans"]:
        try:
            matplotlib.rcParams["font.sans-serif"] = [f]
            break
        except Exception:
            continue
    matplotlib.rcParams["axes.unicode_minus"] = False


def _canvas(w=11, h=7):
    fig = plt.figure(figsize=(w, h), facecolor=BG, dpi=140)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    return fig, ax


def _title(ax, text):
    ax.text(50, 96, text, ha="center", va="center", color="#eaf2ff",
            fontsize=15, fontweight="bold")


def _box(ax, x, y, w, h, text, fc=PANEL, ec=CYAN, tc=TEXT, fs=10, bold=False, round=True):
    style = "round,pad=0.02,rounding_size=1.2" if round else "square,pad=0.02"
    p = FancyBboxPatch((x, y), w, h, boxstyle=style, linewidth=1.4,
                       edgecolor=ec, facecolor=fc, alpha=0.96)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", color=tc,
            fontsize=fs, fontweight="bold" if bold else "normal", wrap=True)
    return (x + w / 2, y + h / 2)


def _arrow(ax, p1, p2, color=DIM, lw=1.6, style="-|>", dashed=False):
    a = FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=14,
                        color=color, linewidth=lw,
                        linestyle="--" if dashed else "-", shrinkA=2, shrinkB=2)
    ax.add_patch(a)


def _band(ax, x, y, w, h, label, color):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=color, edgecolor="none", alpha=0.10))
    ax.text(x + 1.5, y + h - 2.5, label, ha="left", va="center", color=color,
            fontsize=11, fontweight="bold")


def _save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    p = os.path.join(FIG_DIR, name)
    fig.savefig(p, facecolor=BG)
    plt.close(fig)
    return p


# ───────────────────────────── 图4-1 系统总体架构 ─────────────────────────────
def architecture():
    fig, ax = _canvas(11.5, 7.5)
    _title(ax, "图4-1  系统总体架构 (B/S 三层 + 设备层)")

    _band(ax, 3, 74, 94, 16, "表现层 / 浏览器", CYAN)
    pres = ["实时监控大屏", "试验控制", "设备监控", "项目管理", "数据分析", "报告导出"]
    for i, t in enumerate(pres):
        _box(ax, 5 + i * 15.3, 77, 13.5, 8, t, PANEL2, CYAN, fs=9)

    _band(ax, 3, 44, 94, 24, "应用层 / Flask Serverless API (Vercel)", BLUE)
    api = ["鉴权 JWT\n/auth", "项目 /projects", "试验 /tests", "实时 /realtime", "试验操作\n/test_ops",
           "数据 /data", "分析 /analysis", "报告 /report", "设备 /devices", "管理/审计\n/admin"]
    for i in range(5):
        _box(ax, 5 + i * 18.6, 57, 17, 8, api[i], PANEL, BLUE, fs=8.5)
    for i in range(5):
        _box(ax, 5 + i * 18.6, 46.5, 17, 8, api[5 + i], PANEL, BLUE, fs=8.5)

    _band(ax, 3, 24, 56, 16, "数据层 / PostgreSQL · SQLite (6 表)", GREEN)
    db = ["users", "projects", "tests", "data_points", "settings", "audit_log"]
    for i, t in enumerate(db):
        _box(ax, 5 + (i % 3) * 17.5, 26.5 + (1 - i // 3) * 6.0, 16, 5.2, t, PANEL2, GREEN, fs=8.5)

    _band(ax, 62, 24, 35, 16, "设备层 / RS-485 Modbus RTU", AMBER)
    dev = ["伺服电动缸", "S型力传感器\n0–1000N", "直线位置传感器", "急停安全回路"]
    for i, t in enumerate(dev):
        _box(ax, 64 + (i % 2) * 16.5, 26.5 + (1 - i // 2) * 6.0, 15, 5.2, t, PANEL, AMBER, fs=8)

    # 层间连线
    _arrow(ax, (50, 77), (50, 65), CYAN)
    _arrow(ax, (50, 65), (50, 77), CYAN)
    _arrow(ax, (31, 46.5), (31, 40), GREEN)
    _arrow(ax, (78, 46.5), (78, 40), AMBER)
    ax.text(53, 70, "HTTPS / JSON", color=DIM, fontsize=8, ha="left")
    ax.text(33, 43, "SQL", color=DIM, fontsize=8, ha="left")
    ax.text(80, 43, "Modbus", color=DIM, fontsize=8, ha="left")

    ax.text(50, 18, "前端 HTML5 + ECharts + Canvas    ·    后端 Python 3.11 / Flask    ·    无服务器弹性部署",
            ha="center", color=DIM, fontsize=9)
    return _save(fig, "fig4-1_architecture.png")


# ───────────────────────────── 图3-1 用例图 ─────────────────────────────
def usecase():
    fig, ax = _canvas(11, 7.5)
    _title(ax, "图3-1  系统用例图")

    actors = [("游客\n(只读)", 9, 72, CYAN), ("授权用户", 9, 45, GREEN), ("管理员", 9, 18, AMBER)]
    for name, x, y, c in actors:
        ax.add_patch(Circle((x, y + 6), 2.4, edgecolor=c, facecolor="none", lw=1.8))
        ax.plot([x, x], [y + 3.6, y - 1], color=c, lw=1.8)
        ax.plot([x - 3, x + 3], [y + 1.5, y + 1.5], color=c, lw=1.8)
        ax.plot([x, x - 2.6], [y - 1, y - 5], color=c, lw=1.8)
        ax.plot([x, x + 2.6], [y - 1, y - 5], color=c, lw=1.8)
        ax.text(x, y - 8, name, ha="center", color=c, fontsize=10, fontweight="bold")

    cases = [
        ("浏览监控大屏", 38, 84, CYAN), ("查询历史/分析", 38, 73, CYAN),
        ("项目管理", 62, 62, GREEN), ("试验控制/急停", 62, 51, GREEN),
        ("数据采集分析", 38, 51, GREEN), ("报告导出", 62, 40, GREEN),
        ("用户管理", 84, 24, AMBER), ("审计日志", 84, 13, AMBER),
        ("系统设置", 62, 24, GREEN),
    ]
    pos = {}
    for t, x, y, c in cases:
        ax.add_patch(Ellipse((x, y), 20, 8, edgecolor=c, facecolor=PANEL, lw=1.4, alpha=0.96))
        ax.text(x, y, t, ha="center", va="center", color=TEXT, fontsize=9)
        pos[t] = (x - 10, y)

    def link(ax_, ax_pt, case_t, c):
        _arrow(ax_, ax_pt, pos[case_t], c, lw=1.1, style="-")

    guest = (12, 78)
    for t in ["浏览监控大屏", "查询历史/分析"]:
        link(ax, guest, t, CYAN)
    user = (12, 51)
    for t in ["项目管理", "试验控制/急停", "数据采集分析", "报告导出", "系统设置"]:
        link(ax, user, t, GREEN)
    admin = (12, 24)
    for t in ["用户管理", "审计日志"]:
        link(ax, admin, t, AMBER)
    # 管理员继承用户能力 (泛化)
    ax.text(50, 6, "注：管理员继承授权用户全部用例；授权用户继承游客只读用例。",
            ha="center", color=DIM, fontsize=8.5)
    return _save(fig, "fig3-1_usecase.png")


# ───────────────────────────── 图4-5 ER 图 ─────────────────────────────
def er_diagram():
    fig, ax = _canvas(11.5, 7.5)
    _title(ax, "图4-5  数据库实体关系图 (ER)")

    def entity(x, y, name, fields, c):
        h = 8.5 + len(fields) * 3.4
        ax.add_patch(Rectangle((x, y - h), 22, h, facecolor=PANEL, edgecolor=c, lw=1.3))
        ax.add_patch(Rectangle((x, y - 6), 22, 6, facecolor=PANEL2, edgecolor=c, lw=1.3))
        ax.text(x + 11, y - 3, name, ha="center", va="center", color=c, fontsize=11, fontweight="bold")
        for i, f in enumerate(fields):
            ax.text(x + 1.6, y - 9.2 - i * 3.4, f, ha="left", va="center", color=TEXT, fontsize=7.8)
        return {"cx": x + 11, "left": x, "right": x + 22, "top": y, "bot": y - h, "mid": y - h / 2}

    users = entity(6, 90, "users", ["PK id", "username", "password_hash", "role", "auth_code", "status"], CYAN)
    projects = entity(39, 90, "projects", ["PK id", "name", "pipe_spec", "responsible", "FK created_by", "status"], GREEN)
    tests = entity(72, 90, "tests", ["PK id", "FK project_id", "sample_no", "peel_speed", "pass_threshold", "status"], BLUE)
    dpoints = entity(72, 48, "data_points", ["PK id", "FK test_id", "strip_number", "position_mm", "force_n", "ts"], AMBER)
    settings = entity(6, 42, "settings", ["PK id", "skey", "svalue", "sgroup"], PURPLE)
    audit = entity(39, 44, "audit_log", ["PK id", "FK user_id", "action", "resource_type", "ip_address", "created_at"], RED)

    _arrow(ax, (users["right"], users["mid"]), (projects["left"], projects["mid"]), DIM, style="-|>")
    ax.text(32, projects["mid"] + 2.5, "1:N", color=DIM, fontsize=8)
    _arrow(ax, (projects["right"], projects["mid"]), (tests["left"], tests["mid"]), DIM, style="-|>")
    ax.text(65, tests["mid"] + 2.5, "1:N", color=DIM, fontsize=8)
    _arrow(ax, (tests["cx"], tests["bot"]), (dpoints["cx"], dpoints["top"]), DIM, style="-|>")
    ax.text(tests["cx"] + 1.5, (tests["bot"] + dpoints["top"]) / 2, "1:N", color=DIM, fontsize=8)
    _arrow(ax, (users["cx"], users["bot"]), (audit["cx"] - 4, audit["top"]), DIM, style="-|>", dashed=True)
    ax.text(20, (users["bot"] + audit["top"]) / 2 + 2, "记录操作", color=DIM, fontsize=7.5)
    return _save(fig, "fig4-5_er.png")


# ───────────────────────────── 图5-1 试验流程图 ─────────────────────────────
def experiment_flow():
    fig, ax = _canvas(8.5, 9.5)
    _title(ax, "图5-1  补口剥离试验流程")

    def term(x, y, t, c=CYAN):
        ax.add_patch(FancyBboxPatch((x, y), 34, 6, boxstyle="round,pad=0.1,rounding_size=3",
                                    edgecolor=c, facecolor=PANEL2, lw=1.5))
        ax.text(x + 17, y + 3, t, ha="center", va="center", color=TEXT, fontsize=10, fontweight="bold")
        return (x + 17, y), (x + 17, y + 6)

    def proc(x, y, t, c=BLUE):
        ax.add_patch(FancyBboxPatch((x, y), 34, 6, boxstyle="round,pad=0.02,rounding_size=0.8",
                                    edgecolor=c, facecolor=PANEL, lw=1.4))
        ax.text(x + 17, y + 3, t, ha="center", va="center", color=TEXT, fontsize=9.5)
        return (x + 17, y), (x + 17, y + 6)

    def dec(x, y, t, c=AMBER):
        ax.add_patch(Polygon([(x + 17, y + 8), (x + 34, y + 4), (x + 17, y), (x, y + 4)],
                             closed=True, edgecolor=c, facecolor=PANEL, lw=1.4))
        ax.text(x + 17, y + 4, t, ha="center", va="center", color=TEXT, fontsize=9)
        return (x + 17, y), (x + 17, y + 8), (x + 34, y + 4), (x, y + 4)

    cx = 33
    b, t = term(cx, 87, "开始")
    steps = ["登录 / 选择项目", "配置试验参数\n(速度·行程·阈值)", "设备自检 · 回零", "启动剥离 (伺服推进)",
             "实时采集力-位移\n200ms 滚动刷新"]
    prev_bottom = b
    ys = [80, 70, 60, 50, 40]
    for s, y in zip(steps, ys):
        top, btm = proc(cx, y, s)
        _arrow(ax, prev_bottom, (top[0], top[1] + 6), CYAN)
        prev_bottom = top
    # 判定菱形
    d = dec(cx, 28, "力超限/通信异常?")
    _arrow(ax, prev_bottom, (d[1][0], d[1][1]), CYAN)
    # 是 -> 急停
    _box(ax, 76, 29, 20, 6, "触发急停\n停机+审计", PANEL, RED, tc=RED, fs=9)
    _arrow(ax, d[2], (76, 32), RED)
    ax.text(70, 34, "是", color=RED, fontsize=9)
    # 否 -> 完成判定
    top, btm = proc(cx, 17, "全行程完成\n统计与合格判定", GREEN)
    _arrow(ax, (d[0][0], d[0][1]), (top[0], top[1] + 6), GREEN)
    ax.text(cx + 19, 24, "否", color=GREEN, fontsize=9)
    b2, _ = term(cx, 6, "生成报告 / 结束", GREEN)
    _arrow(ax, top, (b2[0], b2[1] + 6), GREEN)
    # 急停回流到结束
    _arrow(ax, (86, 29), (b2[0] + 17, b2[1] + 3), RED, dashed=True)
    return _save(fig, "fig5-1_experiment_flow.png")


# ───────────────────────────── 图4-2 机械结构 ─────────────────────────────
def mechanical():
    fig, ax = _canvas(11, 7)
    _title(ax, "图4-2  剥离机械结构示意")

    # 机架底座
    ax.add_patch(Rectangle((8, 12), 84, 6, facecolor=PANEL2, edgecolor=GRID, lw=1.5))
    ax.text(50, 9, "机架 / 底座", ha="center", color=DIM, fontsize=9)
    # 立柱
    ax.add_patch(Rectangle((12, 18), 5, 54, facecolor=PANEL, edgecolor=CYAN, lw=1.3))
    # 伺服电动缸 (横梁顶部)
    ax.add_patch(Rectangle((17, 64), 50, 8, facecolor=PANEL, edgecolor=BLUE, lw=1.6))
    ax.text(42, 68, "单杆伺服电动缸 (滚珠丝杠)", ha="center", color=TEXT, fontsize=9.5, fontweight="bold")
    # 推杆
    ax.add_patch(Rectangle((40, 52), 4, 12, facecolor=PANEL2, edgecolor=BLUE, lw=1.3))
    # S型力传感器
    ax.add_patch(FancyBboxPatch((36, 44), 12, 8, boxstyle="round,pad=0.1,rounding_size=1",
                                edgecolor=AMBER, facecolor=PANEL, lw=1.6))
    ax.text(42, 48, "S型\n0–1000N", ha="center", va="center", color=AMBER, fontsize=8.5, fontweight="bold")
    # 夹具
    ax.add_patch(Polygon([(38, 44), (46, 44), (44, 38), (40, 38)], closed=True,
                         edgecolor=CYAN, facecolor=PANEL2, lw=1.4))
    ax.text(55, 41, "夹具夹持防腐层条带", ha="left", color=TEXT, fontsize=9)
    # 防腐层条带被剥起
    ax.add_patch(Polygon([(42, 38), (42, 30), (66, 26)], closed=False, edgecolor=GREEN, lw=2))
    ax.plot([42, 42], [30, 30], color=GREEN, lw=2)
    # 管道试样 (横躺圆柱)
    ax.add_patch(FancyBboxPatch((30, 20), 56, 10, boxstyle="round,pad=0.1,rounding_size=4",
                                edgecolor=CYAN, facecolor=PANEL2, lw=1.6))
    ax.text(58, 25, "管道试样 (Φ1016 / Φ1219 补口防腐层)", ha="center", color=TEXT, fontsize=9.5)
    # 直线导轨 / 位置传感器
    ax.add_patch(Rectangle((17, 56), 50, 2.5, facecolor=PURPLE, edgecolor="none", alpha=0.6))
    ax.text(70, 57, "直线导轨 + 位置传感器", ha="left", color=PURPLE, fontsize=9)
    # 剥离方向箭头 (向上, 置于左侧空白处避免遮挡)
    _arrow(ax, (24, 34), (24, 54), RED, lw=2.4)
    ax.text(20, 44, "剥离方向", color=RED, fontsize=9, fontweight="bold", rotation=90)
    return _save(fig, "fig4-2_mechanical.png")


# ───────────────────────────── 图4-3 控制电路框图 ─────────────────────────────
def circuit():
    fig, ax = _canvas(11.5, 7)
    _title(ax, "图4-3  测控系统电气框图")

    pc = _box(ax, 6, 60, 22, 12, "上位机 / 服务器\n(Web 应用)", PANEL2, CYAN, fs=9.5, bold=True)
    ctrl = _box(ax, 39, 60, 22, 12, "运动控制器\n/ 伺服驱动器", PANEL, BLUE, fs=9.5, bold=True)
    motor = _box(ax, 72, 60, 22, 12, "伺服电机\n+ 电动缸", PANEL, GREEN, fs=9.5, bold=True)

    sft = _box(ax, 39, 38, 22, 9, "S型力传感器\n0–1000N", PANEL, AMBER, fs=9)
    amp = _box(ax, 39, 24, 22, 8, "信号调理\n放大 + ADC", PANEL, AMBER, fs=9)
    enc = _box(ax, 72, 38, 22, 9, "直线位置传感器\n/ 编码器", PANEL, PURPLE, fs=9)
    estop = _box(ax, 6, 30, 22, 12, "急停安全回路\n(硬件互锁)", PANEL, RED, tc=RED, fs=9.5, bold=True)
    power = _box(ax, 6, 14, 22, 8, "24V / 220V\n电源模块", PANEL2, DIM, fs=9)

    _arrow(ax, (28, 66), (39, 66), CYAN)
    ax.text(30, 68, "RS-485\nModbus", color=DIM, fontsize=7.5)
    _arrow(ax, (61, 66), (72, 66), BLUE)
    ax.text(64, 68, "脉冲/总线", color=DIM, fontsize=7.5)
    _arrow(ax, (83, 60), (50, 47), GREEN, dashed=True)
    ax.text(66, 52, "力反馈", color=DIM, fontsize=7.5)
    _arrow(ax, (50, 47), (50, 47.5), AMBER)
    _arrow(ax, (50, 38), (50, 32), AMBER)
    _arrow(ax, (50, 24), (50, 60), AMBER, dashed=True)
    ax.text(52, 20, "力信号回采", color=DIM, fontsize=7.5)
    _arrow(ax, (83, 60), (83, 47), PURPLE)
    ax.text(85, 53, "位置", color=DIM, fontsize=7.5)
    _arrow(ax, (17, 42), (17, 60), RED)
    ax.text(18.5, 51, "停机互锁", color=RED, fontsize=7.5)
    _arrow(ax, (17, 22), (17, 30), DIM)
    return _save(fig, "fig4-3_circuit.png")


def generate_all():
    _setup_font()
    os.makedirs(FIG_DIR, exist_ok=True)
    return [architecture(), usecase(), er_diagram(), experiment_flow(), mechanical(), circuit()]


def main():
    for p in generate_all():
        print("已生成:", p)


if __name__ == "__main__":
    main()
