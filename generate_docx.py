"""
管道补口自动剥离系统 — 软件著作权 / 系统软件手册 DOCX 生成脚本 (V2)。

全部插图均可复现：
  · 界面截图位于 screenshots/ (本地运行后浏览器实拍)。
  · 数据图与示意图位于 analysis/out/figures/，由
    `python -m analysis.run_all` 与 `python -m analysis.schematics`
    从真实 CSV 数据集与程序模型直接生成，可与论文表5-1~5-4、
    图3-1/4-1/4-2/4-3/4-5/5-1/5-6/5-7/5-8/6-1 对账。

运行: python generate_docx.py
"""
import os
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SCREENSHOT_DIR = os.path.join(SCRIPT_DIR, 'screenshots')
FIGURE_DIR = os.path.join(SCRIPT_DIR, 'analysis', 'out', 'figures')
OUTPUT_FILE = os.path.join(SCRIPT_DIR, '软著申请书-管道补口自动剥离系统.docx')

FONT_SONG = '宋体'
FONT_HEI = '黑体'
FONT_KAI = '楷体'


def set_cell_font(cell, text, font_name=FONT_SONG, size=Pt(10.5), bold=False):
    cell.text = ''
    p = cell.paragraphs[0]
    run = p.add_run(text)
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)
    run.font.size = size
    run.font.bold = bold


def set_cell_shading(cell, color='D9E2F3'):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def add_heading_styled(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.name = FONT_HEI
        run._element.rPr.rFonts.set(qn('w:eastAsia'), FONT_HEI)
    return h


def add_para(doc, text, font_name=FONT_SONG, size=Pt(12), bold=False,
             align=WD_ALIGN_PARAGRAPH.LEFT, space_after=Pt(6),
             first_line_indent=None):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = space_after
    if first_line_indent:
        p.paragraph_format.first_line_indent = first_line_indent
    run = p.add_run(text)
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)
    run.font.size = size
    run.font.bold = bold
    return p


def add_image_with_caption(doc, img_path, caption, width=Inches(5.8)):
    if os.path.exists(img_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(img_path, width=width)
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(12)
    run = cap.add_run(caption)
    run.font.name = FONT_KAI
    run._element.rPr.rFonts.set(qn('w:eastAsia'), FONT_KAI)
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)


def create_simple_table(doc, headers, rows):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        set_cell_font(table.rows[0].cells[i], h, FONT_HEI, Pt(10.5), bold=True)
        set_cell_shading(table.rows[0].cells[i], 'D9E2F3')
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            set_cell_font(table.rows[ri + 1].cells[ci], str(val), FONT_SONG, Pt(10))
    return table


def create_kv_table(doc, items):
    table = doc.add_table(rows=len(items), cols=2)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (k, v) in enumerate(items):
        set_cell_font(table.rows[i].cells[0], k, FONT_HEI, Pt(10.5), bold=True)
        set_cell_shading(table.rows[i].cells[0], 'D9E2F3')
        set_cell_font(table.rows[i].cells[1], v, FONT_SONG, Pt(10))
    return table


def img(name):
    return os.path.join(SCREENSHOT_DIR, name)


def fig(name):
    return os.path.join(FIGURE_DIR, name)


SYS_NAME = '管道补口自动剥离系统'


def build_document():
    doc = Document()

    style = doc.styles['Normal']
    font = style.font
    font.name = FONT_SONG
    font.size = Pt(12)
    style.element.rPr.rFonts.set(qn('w:eastAsia'), FONT_SONG)

    for section in doc.sections:
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(3.17)
        section.right_margin = Cm(3.17)

    # ── 封面 ──
    for _ in range(4):
        doc.add_paragraph()
    add_para(doc, '附件——软件著作权资料', FONT_HEI, Pt(16), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=Pt(24))
    add_para(doc, SYS_NAME, FONT_HEI, Pt(22), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=Pt(48))

    doc.add_page_break()

    # ── 技术类合同阶段验收 ──
    add_para(doc, '技术类合同阶段验收', FONT_HEI, Pt(16), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=Pt(24))
    add_para(doc, '', space_after=Pt(12))
    add_para(doc, '合同编号：YJZY-25-FW05-0125', FONT_SONG, Pt(14), space_after=Pt(12))
    add_para(doc, '', space_after=Pt(6))
    add_para(doc, '合同名称：聚乙烯粘接信号与粘接力关联数据集测试与大模型训练检验测试',
             FONT_SONG, Pt(14), space_after=Pt(12))
    add_para(doc, '合作单位：北京信息科技大学', FONT_SONG, Pt(14), space_after=Pt(12))
    add_para(doc, '所属项目名称：', FONT_SONG, Pt(14), space_after=Pt(12))
    add_para(doc, '组织验收部门：国家石油天然气管网集团有限公司科学技术研究总院分公司',
             FONT_SONG, Pt(14), space_after=Pt(12))
    add_para(doc, '验收时间：    2026年  月  日', FONT_SONG, Pt(14), space_after=Pt(36))
    add_para(doc, '', space_after=Pt(48))
    add_para(doc, '研究总院', FONT_SONG, Pt(16), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=Pt(6))
    add_para(doc, '二O二六年', FONT_SONG, Pt(16), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER)

    doc.add_page_break()

    # ── 登记软件基本信息 ──
    add_heading_styled(doc, '登记软件基本信息', 2)
    info_rows = [
        ('软件全称', SYS_NAME, '必须以"软件""系统""平台"其中一个结尾'),
        ('软件简称', '补口剥离系统', '有可填写，无简称不填'),
        ('软件版本号', 'V2.0', ''),
        ('开发完成日期', '2026年5月20日', '即具体到年月日'),
        ('发表日期', '2026年5月26日', '要大于等于开发完成日期'),
        ('发表地点', '北京', '省份+城市'),
        ('开发方式', '√ 单独开发', ''),
        ('软件分类', '√ 应用软件', ''),
        ('公司成立日期', '', ''),
    ]
    create_simple_table(doc, ['项目', '内容', '备注'], info_rows)
    doc.add_paragraph()

    doc.add_page_break()

    # ── 登记软件技术信息 ──
    add_heading_styled(doc, '登记软件技术信息', 2)
    tech_items = [
        ('开发的硬件环境',
         'CPU：Intel(R) Core(TM) i5 及以上  内存：8GB  硬盘：512GB'),
        ('运行的硬件环境',
         'CPU：Intel(R) Core(TM) i5 及以上  内存：8GB  硬盘：512GB；'
         '配 RS-485 适配器接入伺服电动缸与传感器'),
        ('开发该软件的操作系统', 'Windows 10 / 11'),
        ('软件开发环境/开发工具', 'Cursor IDE (VS Code) + Python 3.11'),
        ('该软件的运行平台/操作系统', 'Windows / Linux / Vercel Serverless'),
        ('软件运行支撑环境/支撑软件',
         'Python 3.11 + Flask + PostgreSQL/SQLite + 现代浏览器'),
        ('编程语言', 'Python, JavaScript, HTML, CSS'),
        ('源程序量', '约 8951 行（63 个源文件）'),
        ('开发目的（50字内）',
         '实现管道补口防腐层直线剥离的自动控制、S型力-位移实时采集（0–1000N）、'
         '数据可复现分析与试验报告自动生成。'),
        ('软件面向领域/行业（50字内）',
         '面向油气管道补口防腐检测领域，为补口防腐层剥离力检测提供自动化控制、'
         '采集、分析与质量判定服务。'),
        ('软件的主要功能（200字内）',
         '本软件经 RS-485/Modbus RTU 控制单杆伺服电动缸沿补口轴向直线推进（1–100 mm/min），'
         '由 S 型拉压力传感器（0–1000 N）与直线位置传感器实时采集各 20mm 条带的剥离力-位移数据，'
         '支持最多 30 条带并行。系统提供项目管理、试验全生命周期控制（启动/暂停/恢复/停止/急停，'
         '支持空格键与力超限/通信异常自动急停）、实时监控大屏、设备监控、数据分析（趋势/对比/'
         '直方图/热力图与论文数据集复现）、Word/CSV/批量 ZIP 报告导出、用户与权限、系统设置与审计。'
         '采用前后端分离架构，PostgreSQL/SQLite 双引擎，可部署于 Vercel Serverless。'),
        ('软件的技术特点（100字内）',
         '直线位移制补口剥离模型由真实数据集程序化拟合、可复现；S 型 0–1000 N 力采集；'
         'ECharts 实时可视化与 Canvas 剥离示意；JWT 三级权限（访客只读/授权用户/管理员）；'
         'PostgreSQL/SQLite 双引擎；Serverless 弹性部署。'),
    ]
    create_kv_table(doc, tech_items)

    doc.add_page_break()

    # ── 公司与联系人信息 ──
    add_heading_styled(doc, '公司与联系人信息', 2)
    add_para(doc, '（此信息务必准确，要求提供经办人及开发人员的联系电话）',
             FONT_KAI, Pt(10), space_after=Pt(12))
    contact_table = doc.add_table(rows=5, cols=4)
    contact_table.style = 'Table Grid'
    contact_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    contact_data = [
        ('著作权人（必填）', '', '联系人姓名（必填）', ''),
        ('营业执照号码（必填）', '', '座机（必填）', ''),
        ('邮编（必填）', '', 'E-mail（必填）', ''),
        ('详细地址（必填）', '', '手机（必填）', ''),
        ('详细地址（必填）', '', '传真', ''),
    ]
    for ri, row_data in enumerate(contact_data):
        for ci, val in enumerate(row_data):
            bold = ci in (0, 2)
            set_cell_font(contact_table.rows[ri].cells[ci], val,
                          FONT_HEI if bold else FONT_SONG, Pt(10), bold=bold)
            if bold:
                set_cell_shading(contact_table.rows[ri].cells[ci], 'D9E2F3')
    add_para(doc, '备注：', FONT_SONG, Pt(10), space_after=Pt(6))

    doc.add_page_break()

    # ── 计算机软件著作权登记申请表 ──
    add_heading_styled(doc, '计算机软件著作权登记申请表', 2)
    reg_items = [
        ('办理时间选择', '√ 加急官方受理后31-35工作日'),
        ('软件全称', SYS_NAME),
        ('软件简称', '补口剥离系统'),
        ('版本号', 'V2.0'),
        ('软件分类', '√ 应用软件  □ 嵌入式软件  □ 中间件  □ 操作系统'),
        ('软件说明', '√ 原创'),
        ('开发方式', '√ 单独开发  □ 合作开发  □ 委托开发  □ 下达任务开发'),
        ('开发完成日期', '2026年5月20日'),
        ('发表状态', '√ 已发表   □ 未发表'),
        ('首次发表日期', '2026年5月26日'),
        ('首次发表地点', '国家：中国  城市：北京'),
        ('权利取得方式', '√ 原始取得'),
        ('著作权人类别', '√ 企业法人'),
        ('国籍', '中国'),
        ('开发的硬件环境', 'CPU：Intel Core i5 及以上  内存：8GB  硬盘：512GB'),
        ('运行的硬件环境', 'CPU：Intel Core i5 及以上  内存：8GB  硬盘：512GB'),
        ('开发该软件的操作系统', 'Windows 10 / 11'),
        ('软件开发环境/开发工具', 'Cursor IDE (VS Code) + Python 3.11'),
        ('该软件的运行平台/操作系统', 'Windows / Linux / Vercel Serverless'),
        ('软件运行支撑环境/支持软件', 'Python 3.11 + Flask + PostgreSQL/SQLite'),
        ('编程语言', 'Python, JavaScript, HTML, CSS'),
        ('源程序量', '约 8951 行'),
        ('开发目的',
         '实现管道补口防腐层直线剥离的自动控制、力-位移实时采集与可复现数据分析。'),
        ('面向领域/行业', '油气管道补口防腐检测、管道完整性评价、工业自动化试验。'),
        ('软件的主要功能',
         '经 RS-485/Modbus RTU 控制伺服电动缸直线推进，S 型传感器（0–1000N）采集各 20mm 条带'
         '剥离力-位移，支持最多 30 条带并行；提供试验全生命周期控制（含空格键与自动急停）、'
         '实时监控大屏、设备监控、数据分析（含论文数据集复现）、Word/CSV/ZIP 报告、'
         '用户权限与审计。'),
        ('软件类型', '√ APP'),
        ('软件的技术特点',
         '直线位移剥离模型由真实数据可复现拟合；S 型 0–1000N 力采集；ECharts 实时可视化；'
         'JWT 三级权限；PostgreSQL/SQLite 双引擎；Serverless 部署。'),
    ]
    create_kv_table(doc, reg_items)

    doc.add_page_break()

    # ══════════════════════════════════════════════════════════════
    #  系统软件手册
    # ══════════════════════════════════════════════════════════════
    add_para(doc, f'{SYS_NAME} 系统软件手册', FONT_HEI, Pt(18), bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=Pt(24))

    # ── 一、软件概述 ──
    add_heading_styled(doc, '一、软件概述', 2)
    add_para(doc,
             '本系统面向油气管道补口防腐层剥离力检测场景，采用 Python（Flask）后端与 '
             'HTML/CSS/JavaScript 前端的前后端分离架构。系统经 RS-485 串口与 Modbus RTU 协议，'
             '控制单杆伺服电动缸沿补口轴向以 1–100 mm/min 的速度直线推进，由 S 型拉压力传感器'
             '（量程 0–1000 N，精度优于 ±0.1%FS）与直线位置传感器实时采集各 20 mm 条带的'
             '剥离力-位移数据，单试样最多支持 30 条带并行，位置步进 1 mm。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(8))
    add_para(doc,
             '系统支持项目与试验配置管理（管径规格、补口位置、剥离速度、最大行程、采样频率、'
             '最大允许力、合格阈值、条带数量、环境温湿度等），试验全生命周期控制（启动、暂停、'
             '恢复、停止、急停），并支持空格键一键急停；当剥离力超限或通信异常时系统自动触发急停'
             '并记录审计。试验过程以 200 ms 节拍刷新，实时绘制剥离力-位移滚动曲线、条带力对比、'
             '力幅值直方图与剥离示意动画。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(8))
    add_para(doc,
             '系统的全部论文级数据与图表均由 analysis/ 下的 Python 程序从真实 CSV 数据集直接'
             '计算复现（统计表 5-4、标定表 5-1~5-3、力-位移曲线图 5-6、空间分布热力图 5-7、'
             '幅值分布双峰直方图 5-8），保证“有理有据、可复现”。系统提供 Word(.docx)/CSV/批量 ZIP '
             '报告导出，JWT 三级权限（访客只读、授权用户可写、管理员全权）与操作审计，'
             '支持 PostgreSQL（生产）与 SQLite（本地演示）双引擎，可部署于 Vercel Serverless。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))

    add_image_with_caption(doc, img('01_login.png'),
                           f'图1 {SYS_NAME}登录页面（支持访客只读浏览）')

    # 系统结构与机械/电气示意 (可复现示意图)
    add_image_with_caption(doc, fig('fig4-1_architecture.png'),
                           '图2 系统总体架构（B/S 三层 + 设备层）')
    add_image_with_caption(doc, fig('fig4-2_mechanical.png'),
                           '图3 剥离机械结构示意（伺服电动缸 + S型传感器 + 管道试样）')
    add_image_with_caption(doc, fig('fig4-3_circuit.png'),
                           '图4 测控系统电气框图（RS-485 / Modbus RTU）')

    # ── 二、功能模块说明 ──
    add_heading_styled(doc, '二、功能模块说明', 2)

    add_heading_styled(doc, '（一）实时监控大屏模块', 3)
    add_para(doc,
             '实时监控大屏是系统的核心可视化界面，顶部展示当前活动试验的关键指标卡片：当前/平均'
             '剥离力、峰值剥离力、活动条带（x/30）、剥离进度与剩余时间。中部以直线剥离示意图'
             '（Canvas）展示补口条带的剥离前沿位置与进度，并以颜色编码区分平台粘接、警戒与缺陷区。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(8))
    add_para(doc,
             '下方“实时剥离力-位移曲线”（ECharts）以多色折线绘制各条带沿位移的力值变化，支持滚动'
             '窗口、缩放与数据提示；“条带剥离力对比”柱状图展示各通道当前力值；“剥离力幅值分布”'
             '直方图实时呈现平台/缺陷双峰；右侧实时报警列表对低于阈值或疑似脱粘的条带给出预警；'
             '断网时给出友好提示并自动重连。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('02_dashboard.png'),
                           '图5 实时监控大屏 — 核心指标、剥离示意与实时曲线')

    add_heading_styled(doc, '（二）试验控制模块', 3)
    add_para(doc,
             '试验控制模块分为“①试验参数配置”与“②试验执行与反馈”两大区域。参数区支持选择所属项目、'
             '填写试样编号、操作员、管径规格、补口位置，以及剥离速度（1–100 mm/min）、最大行程、'
             '采样频率、最大允许力、合格阈值、条带数量与环境温湿度。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(8))
    add_para(doc,
             '执行区提供启动、暂停、恢复、停止与急停按钮，按钮随试验状态机联动启停；支持键盘空格键'
             '一键急停，立即切断伺服动力并记录审计。执行区同时展示状态灯、关键 KPI 与曲线缩略图。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('03_control.png'),
                           '图6 试验控制面板 — 参数配置与执行控制（空格急停）')
    add_image_with_caption(doc, fig('fig5-1_experiment_flow.png'),
                           '图7 补口剥离试验流程（含力超限/通信异常自动急停）')

    add_heading_styled(doc, '（三）设备监控模块', 3)
    add_para(doc,
             '设备监控模块面向补口剥离测控硬件，管理四类设备：单杆伺服电动缸（站号01，FC03 保持'
             '寄存器）、多通道 S 型拉压力传感采集（站号02，FC04 输入寄存器，量程 0–1000 N）、'
             '直线位置传感器（站号03）与急停安全回路。顶部通信配置条展示协议（Modbus RTU）、'
             '接口（RS-485）、端口、波特率与数据格式。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(8))
    add_para(doc,
             '每台设备以状态卡片展示在线状态、关键寄存器值与通信延迟；可展开寄存器详情表（地址、'
             '名称、当前值、读写属性与说明），底部实时展示 RS-485/Modbus 通信报文记录，'
             '并提供扫描设备与（管理员/授权用户）写寄存器操作。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('04_devices.png'),
                           '图8 设备监控 — 伺服电动缸/S型力采集/位置传感器/急停回路')

    add_heading_styled(doc, '（四）项目管理模块', 3)
    add_para(doc,
             '项目管理模块提供补口检测项目的全生命周期管理，支持创建、编辑、查询、筛选、排序与删除。'
             '项目卡片展示管径规格、责任人、试验数、合格率与创建时间；项目详情页汇总关联试验与'
             '平均/最大/最小剥离力等统计指标。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('05_projects.png'), '图9 项目管理页面')
    add_image_with_caption(doc, fig('fig4-5_er.png'),
                           '图10 数据库实体关系图（users/projects/tests/data_points/settings/audit_log）')

    add_heading_styled(doc, '（五）数据分析模块', 3)
    add_para(doc,
             '数据分析模块分“试验数据分析”与“数据集复现（论文）”两部分。前者按所选试验展示整体统计、'
             '剥离力-位移曲线（各条带）、力幅值直方图、各条带统计与合格判定，支持 CSV 导出；'
             '后者内置由 Python 程序从真实 CSV 直接复现的论文表 5-1~5-4 与图 5-6/5-7/5-8，'
             '并以“实算值 vs 论文值”对账，体现数据可复现性。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('08_analysis.png'), '图11 数据分析 — 试验数据分析')
    add_image_with_caption(doc, img('08_analysis_repro.png'),
                           '图12 数据分析 — 论文数据集复现（实算 vs 论文对账）')

    add_heading_styled(doc, '（六）试验报告模块', 3)
    add_para(doc,
             '试验报告模块自动生成结构化的补口防腐层剥离试验报告（试验概况、试验参数与设备、'
             '各条带剥离力统计、数据分析、合格性判定结论、备注与签署六章），支持在线预览、打印、'
             'CSV 导出、Word(.docx) 导出，以及对项目内多份试验批量打包为 ZIP。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('06_reports.png'), '图13 试验报告 — 预览与多格式导出')

    add_heading_styled(doc, '（七）系统设置与用户权限模块', 3)
    add_para(doc,
             '系统设置模块按“基础参数/报警阈值/报告模板/备份策略”分组管理系统参数（默认剥离速度、'
             '最大行程、采样频率、条带宽度与数量、S型量程、合格阈值、报警阈值、轮询间隔、报告抬头等）。'
             '用户与权限模块实现 JWT 三级权限：访客只读浏览全部数据，授权用户凭授权码获得写权限，'
             '管理员可管理用户与查询/导出审计日志。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, img('07_settings.png'), '图14 系统设置 — 分组参数配置')

    # ── 三、可复现数据与图表 ──
    add_heading_styled(doc, '三、可复现数据与图表', 2)
    add_para(doc,
             '本系统强调“数据有理有据、程序可复现”。运行 `python -m analysis.run_all` 即可从真实'
             'CSV 数据集（数据-拉力值1mm纵轴20mm横轴条带/）直接计算并生成下列图表，'
             '与论文数值逐项对账（差异在脚本输出中说明）。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))
    add_image_with_caption(doc, fig('fig5-6_force_displacement.png'),
                           '图15 实测剥离力-位移曲线（代表样本 P1016R-02F 第30条带，复现图5-6）')
    add_image_with_caption(doc, fig('fig5-7_heatmap.png'),
                           '图16 补口剥离力空间分布热力图（全部条带矩阵，复现图5-7）')
    add_image_with_caption(doc, fig('fig5-8_histogram.png'),
                           '图17 剥离力幅值分布直方图（平台/缺陷双峰，复现图5-8）')
    add_image_with_caption(doc, fig('fig5-1_force_calibration.png'),
                           '图18 S型拉压力传感器标定（0–1000 N，R²>0.9999，复现表5-1）')
    add_image_with_caption(doc, fig('fig6-1_api_latency.png'),
                           '图19 不同并发用户下 API 平均响应延迟（复现表6-4/图6-1）')
    add_image_with_caption(doc, fig('fig3-1_usecase.png'),
                           '图20 系统用例图（访客/授权用户/管理员）')

    # ── 四、操作流程 ──
    add_heading_styled(doc, '四、操作流程', 2)
    add_para(doc,
             '系统部署于 Vercel 云平台或本地演示模式，用户经浏览器访问即可。未登录默认以访客身份'
             '只读浏览全部数据；如需进行试验控制与数据维护，使用管理员账号登录或提交有效授权码'
             '获取写权限。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(8))
    add_para(doc,
             '典型流程：①在“项目管理”创建补口检测项目（管径规格、责任人等）；②在“试验控制”选择项目'
             '并配置剥离速度、最大行程、采样频率与合格阈值，点击“启动试验”；③在“实时监控大屏”观察'
             '剥离力-位移曲线、条带对比与报警，必要时暂停或按空格急停；④试验结束后在“数据分析”查看'
             '统计与合格判定；⑤在“试验报告”导出 Word/CSV 或批量 ZIP 报告。',
             FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(12))

    # ── 五、技术指标 ──
    add_heading_styled(doc, '五、技术指标', 2)
    specs = [
        '剥离力量程：0–1000 N（S 型拉压力传感器），精度优于 ±0.1%FS',
        '剥离速度：1–100 mm/min（单杆伺服电动缸）',
        '位置步进：1 mm；条带宽度 20 mm；最多 30 条带并行',
        '合格判定：条带平均剥离力 ≥ 阈值（默认 70 N，可配置）',
        '实时刷新：200 ms 轮询，滚动窗口渲染',
        '通信协议：Modbus RTU（RS-485 物理层），CRC-16/Modbus 校验',
        '支持功能码：FC03（读保持寄存器）、FC04（读输入寄存器）、FC06（写单寄存器）',
        '数据帧格式：站号(1B) + 功能码(1B) + 数据(nB) + CRC16(2B)',
        '后端运行时：Python 3.11+（Flask / Vercel Serverless Functions）',
        '数据库：PostgreSQL 13+（生产，Neon）/ SQLite 3（本地演示），6 张表',
        '前端：原生 HTML5/CSS3/JavaScript + ECharts 5.x + Canvas',
        '鉴权：JWT + 三级权限（访客只读 / 授权用户可写 / 管理员全权）',
        '报告导出：JSON / CSV / Word(.docx) / 批量 ZIP',
        '数据可复现：analysis/ 程序从真实 CSV 复现表5-1~5-4 与图5-6/5-7/5-8/6-1',
        '功能用例：本地自动化测试覆盖 TC-01~TC-15，通过率 100%',
    ]
    for s in specs:
        add_para(doc, '·  ' + s, FONT_SONG, Pt(11), space_after=Pt(4))

    # ── 六、运行环境要求 ──
    add_heading_styled(doc, '六、运行环境要求', 2)
    add_para(doc, '操作系统：Windows 10/11、主流 Linux，或 Vercel Serverless 运行时。',
             FONT_SONG, Pt(12), space_after=Pt(8))
    add_para(doc,
             '硬件配置：推荐双核及以上处理器，内存 8GB 及以上；接入真实硬件时需 RS-485 适配器'
             '（USB 转 RS-485）连接伺服电动缸、S 型力传感器与位置传感器。',
             FONT_SONG, Pt(12), space_after=Pt(8))
    add_para(doc,
             '网络环境：云端模式需稳定网络访问 Vercel 与 Neon PostgreSQL；本地演示模式仅需'
             'Python 3.11+，运行 `python dev_server.py` 即以 SQLite 启动。',
             FONT_SONG, Pt(12), space_after=Pt(8))
    add_para(doc,
             '浏览器要求：Chrome/Edge 88 及以上、Firefox 85 及以上，支持 ES6+ 与 Canvas。',
             FONT_SONG, Pt(12), space_after=Pt(8))

    # ── 七、注意事项 ──
    add_heading_styled(doc, '七、注意事项', 2)
    notes = [
        '串口配置：RS-485 通信参数须与从站设备一致，默认 115200 bps 8-N-1。',
        '设备地址：伺服电动缸=01、S型力采集=02、位置传感器=03，须正确设置站号。',
        '安全急停：试验中可按空格键或点击“急停”立即切断动力；力超限/通信异常时系统自动急停。',
        '权限说明：访客仅可只读浏览；写操作需授权用户（授权码）或管理员身份。',
        '数据库模式：未配置 DATABASE_URL 时自动使用 SQLite 演示库（路径见 api/_lib/db.py）。',
        '数据复现：运行 `python -m analysis.run_all` 与 `python -m analysis.schematics` 重新生成全部图表。',
        '功能验证：运行 `python tests/run_tests.py` 复现 TC-01~TC-15，预期 15/15 通过。',
    ]
    for n in notes:
        add_para(doc, n, FONT_SONG, Pt(12), first_line_indent=Cm(0.74), space_after=Pt(6))

    doc.save(OUTPUT_FILE)
    print(f'DOCX 文件已生成: {OUTPUT_FILE}')


if __name__ == '__main__':
    build_document()
