from http.server import BaseHTTPRequestHandler
import io
import zipfile
import datetime
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query
from api._lib.auth import get_user_from_request
from api._lib.response import json_response, error_response, options_response, get_query_params
from api._lib.simulator import compute_strip_results, compute_summary


def _fmt_ts(v):
    if not v:
        return '-'
    return v.isoformat(sep=' ', timespec='seconds') if hasattr(v, 'isoformat') else str(v)


def build_report_data(test_id):
    test = query(
        """SELECT t.*, p.name as project_name, p.responsible, p.location, p.pipe_spec as project_spec
           FROM tests t LEFT JOIN projects p ON t.project_id = p.id WHERE t.id = %s""",
        (test_id,), fetchone=True
    )
    if not test:
        return None
    threshold = float(test.get('pass_threshold') or 70)
    results = compute_strip_results(test_id, threshold)
    summary = compute_summary(test_id, threshold)
    company = query("SELECT svalue FROM settings WHERE skey = 'report_company'", fetchone=True)
    return {
        'test': test,
        'results': results,
        'summary': summary,
        'threshold': threshold,
        'company': (company or {}).get('svalue', '管道补口剥离质量检测中心'),
        'generated_at': datetime.datetime.now().isoformat(sep=' ', timespec='seconds'),
    }


def build_docx(data):
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    test = data['test']
    s = data['summary']
    doc = Document()

    title = doc.add_heading('管道补口防腐层剥离试验报告', level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub = doc.add_paragraph(data['company'])
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading('一、试验概况', level=1)
    info = [
        ('项目名称', test.get('project_name', '-')),
        ('试样编号', test.get('sample_no', '-')),
        ('管径规格', test.get('pipe_spec', '-')),
        ('补口位置', test.get('joint_position', '-') or '-'),
        ('操作员', test.get('operator', '-') or '-'),
        ('责任人', test.get('responsible', '-') or '-'),
        ('试验地点', test.get('location', '-') or '-'),
        ('开始时间', _fmt_ts(test.get('started_at'))),
        ('结束时间', _fmt_ts(test.get('ended_at'))),
        ('试验状态', test.get('status', '-')),
    ]
    t1 = doc.add_table(rows=0, cols=2)
    t1.style = 'Light Grid Accent 1'
    for k, v in info:
        row = t1.add_row().cells
        row[0].text = k
        row[1].text = str(v)

    doc.add_heading('二、试验参数与设备', level=1)
    params = [
        ('剥离速度', f"{test.get('peel_speed', '-')} mm/min"),
        ('最大行程', f"{test.get('max_travel', '-')} mm"),
        ('采样频率', f"{test.get('sample_rate', '-')} Hz"),
        ('条带数量', f"{test.get('strip_count', '-')} 条 × {test.get('strip_width', 20)} mm"),
        ('合格阈值', f"{data['threshold']} N"),
        ('力传感器', 'S型拉压力传感器 量程 0–1000 N，精度优于 ±0.1%FS'),
        ('执行机构', '单杆伺服电动缸 + 直线位移传感器，RS-485 Modbus RTU'),
        ('环境温度', f"{test.get('ambient_temp', '-')} °C"),
        ('相对湿度', f"{test.get('humidity', '-')} %"),
    ]
    t2 = doc.add_table(rows=0, cols=2)
    t2.style = 'Light Grid Accent 1'
    for k, v in params:
        row = t2.add_row().cells
        row[0].text = k
        row[1].text = str(v)

    doc.add_heading('三、各条带剥离力统计', level=1)
    t3 = doc.add_table(rows=1, cols=6)
    t3.style = 'Light Grid Accent 1'
    hdr = t3.rows[0].cells
    for i, h in enumerate(['条带', '平均力(N)', '峰值力(N)', '最小力(N)', '标准差(N)', '判定']):
        hdr[i].text = h
    for r in data['results']:
        row = t3.add_row().cells
        row[0].text = str(r['strip_number'])
        row[1].text = f"{r['avg_force']:.2f}"
        row[2].text = f"{r['max_force']:.2f}"
        row[3].text = f"{r['min_force']:.2f}"
        row[4].text = f"{r['std_force']:.2f}"
        row[5].text = '合格' if r['pass_fail'] else '不合格'

    doc.add_heading('四、数据分析', level=1)
    doc.add_paragraph(
        f"本次试验共采集 {s['strip_count']} 条剥离条带。全样本平均剥离力 {s['avg_force']:.2f} N，"
        f"峰值剥离力 {s['max_force']:.2f} N，最小剥离力 {s['min_force']:.2f} N。"
        f"按合格阈值 {data['threshold']:.0f} N 判定，合格条带 {s['pass_count']} 条，"
        f"合格率 {s['pass_rate']:.1f}%。"
    )
    doc.add_paragraph(
        "剥离力沿轴向呈“良好粘接平台—缺陷区下凹”的空间分布特征，"
        "平台段反映防腐层与基管的有效粘接强度，下凹段对应弱粘接、气泡或脱粘缺陷。"
    )

    doc.add_heading('五、合格性判定结论', level=1)
    verdict = '合格' if s['pass_rate'] >= 80 else ('基本合格' if s['pass_rate'] >= 60 else '不合格')
    p = doc.add_paragraph()
    run = p.add_run(f"综合判定：{verdict}（合格率 {s['pass_rate']:.1f}%）")
    run.bold = True
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor(0x1F, 0x6F, 0xEB)

    doc.add_heading('六、备注与签署', level=1)
    doc.add_paragraph(f"备注：{test.get('notes', '') or '无'}")
    doc.add_paragraph(f"报告生成时间：{data['generated_at']}")
    doc.add_paragraph("检测人：________________    审核人：________________    日期：____________")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        try:
            params = get_query_params(self)
            action = params.get('action', 'json')

            if action == 'json':
                test_id = params.get('test_id')
                if not test_id:
                    return error_response(self, '缺少试验ID')
                data = build_report_data(test_id)
                if not data:
                    return error_response(self, '试验不存在', 404)
                json_response(self, data)

            elif action == 'docx':
                test_id = params.get('test_id')
                if not test_id:
                    return error_response(self, '缺少试验ID')
                data = build_report_data(test_id)
                if not data:
                    return error_response(self, '试验不存在', 404)
                try:
                    content = build_docx(data)
                except ImportError:
                    return error_response(self, '服务器缺少 python-docx 依赖', 500)
                fname = f"report_test_{test_id}.docx"
                self.send_response(200)
                self.send_header('Content-Type', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                self.send_header('Content-Disposition', f'attachment; filename={fname}')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(content)

            elif action == 'zip':
                project_id = params.get('project_id')
                where, wp = [], []
                if project_id:
                    where.append("project_id = %s")
                    wp.append(project_id)
                where_sql = " AND ".join(where) if where else "1=1"
                tests = query(f"SELECT id, sample_no FROM tests WHERE {where_sql} ORDER BY id",
                              wp, fetchall=True)
                if not tests:
                    return error_response(self, '没有可导出的试验', 404)
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for t in tests:
                        data = build_report_data(t['id'])
                        if not data:
                            continue
                        try:
                            content = build_docx(data)
                        except ImportError:
                            return error_response(self, '服务器缺少 python-docx 依赖', 500)
                        safe = str(t['sample_no'] or t['id']).replace('/', '_')
                        zf.writestr(f"report_{t['id']}_{safe}.docx", content)
                self.send_response(200)
                self.send_header('Content-Type', 'application/zip')
                self.send_header('Content-Disposition', 'attachment; filename=reports.zip')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(buf.getvalue())
            else:
                error_response(self, f'未知操作: {action}')
        except Exception as e:
            error_response(self, str(e), 500)
