"""管道补口自动剥离系统 — 本地功能用例自动化测试 (TC-01 ~ TC-15)。

复现论文表6-2 的 15 条功能用例，目标通过率 100%。测试自包含：自动以
SQLite 演示模式启动 dev_server.py 子进程，跑完全部用例后关闭并打印报告。

用法:
    python tests/run_tests.py [--port 8765] [--keep]
退出码: 全部通过=0，否则=1。
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
import io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

BASE = None  # http://127.0.0.1:<port>
RESULTS = []


# ──────────────────────────── HTTP 工具 ────────────────────────────
def _req(method, path, body=None, token=None, raw=False, timeout=30):
    url = BASE + path
    data = None
    headers = {'Content-Type': 'application/json'}
    if body is not None:
        data = json.dumps(body).encode('utf-8')
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read()
            status = resp.getcode()
    except urllib.error.HTTPError as e:
        content = e.read()
        status = e.code
    if raw:
        return status, content
    try:
        return status, json.loads(content.decode('utf-8'))
    except Exception:
        return status, {'_raw': content[:200].decode('utf-8', 'replace')}


def GET(path, token=None, raw=False):
    return _req('GET', path, None, token, raw)


def POST(path, body=None, token=None):
    return _req('POST', path, body, token)


def PUT(path, body=None, token=None):
    return _req('PUT', path, body, token)


def DELETE(path, token=None):
    return _req('DELETE', path, None, token)


# ──────────────────────────── 断言框架 ────────────────────────────
class Ctx:
    """跨用例共享的运行态 (token / id 等)。"""
    admin_token = None
    user_token = None
    project_id = None
    test_id = None
    rt_test_id = None


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def case(code, title, fn):
    t0 = time.time()
    try:
        fn()
        ok, detail = True, ''
    except Exception as e:
        ok, detail = False, str(e)
    dt = (time.time() - t0) * 1000
    RESULTS.append((code, title, ok, round(dt, 1), detail))
    flag = 'PASS' if ok else 'FAIL'
    line = f'[{flag}] {code} {title}  ({dt:.0f}ms)'
    if detail:
        line += f'  -> {detail}'
    print(line)


# ──────────────────────────── 用例实现 ────────────────────────────
def tc01_login_ok():
    st, b = POST('/api/auth?action=login', {'username': 'admin', 'password': 'admin'})
    check(st == 200, f'状态码应为200, 实际{st}')
    check(b.get('token'), '应返回 token')
    check(b['user']['role'] == 'admin', '管理员角色应为 admin')
    check(b['user']['has_write_access'] is True, '管理员应有写权限')
    Ctx.admin_token = b['token']


def tc02_login_bad():
    st, b = POST('/api/auth?action=login', {'username': 'admin', 'password': 'wrong-pw'})
    check(st == 401, f'错误密码应返回401, 实际{st}')
    check('error' in b, '应返回错误信息')


def tc03_register():
    uname = 'tcuser_' + str(int(time.time() * 1000) % 1_000_000)
    st, b = POST('/api/auth?action=register',
                 {'username': uname, 'password': 'pass123', 'auth_code': 'test12'})
    check(st == 201, f'注册应返回201, 实际{st}')
    check(b.get('token'), '注册应返回 token')
    check(b['user']['has_write_access'] is True, '持授权码注册应获得写权限')
    Ctx.user_token = b['token']
    # 重复注册应失败
    st2, b2 = POST('/api/auth?action=register', {'username': uname, 'password': 'pass123'})
    check(st2 != 201, '重复用户名不应注册成功')


def tc04_project_crud():
    st, b = POST('/api/projects', {
        'name': 'TC自动化测试项目', 'pipe_spec': 'Φ1016', 'sample_type': 'pipe',
        'responsible': '测试员', 'location': '实验室', 'description': '自动化用例创建',
    }, token=Ctx.admin_token)
    check(st == 201, f'创建项目应返回201, 实际{st}')
    pid = b['project']['id']
    Ctx.project_id = pid
    # 详情
    st, b = GET(f'/api/projects?id={pid}', token=Ctx.admin_token)
    check(st == 200 and b['project']['id'] == pid, '应能查询项目详情')
    check('stats' in b, '项目详情应含统计')
    # 更新
    st, b = PUT(f'/api/projects?id={pid}', {'location': '现场作业区'}, token=Ctx.admin_token)
    check(st == 200 and b['project']['location'] == '现场作业区', '项目更新应生效')
    # 列表
    st, b = GET('/api/projects', token=Ctx.admin_token)
    check(st == 200 and b['total'] >= 1, '项目列表应至少含1条')


def tc05_test_start():
    st, b = POST('/api/tests', {
        'project_id': Ctx.project_id, 'sample_no': 'P1016R-TC01', 'operator': '测试员',
        'pipe_spec': 'Φ1016', 'peel_speed': 10, 'max_travel': 2800, 'pass_threshold': 70,
        'strip_count': 30,
    }, token=Ctx.admin_token)
    check(st == 201, f'创建试验应返回201, 实际{st}')
    Ctx.test_id = b['test']['id']
    st, b = POST('/api/test_ops', {'test_id': Ctx.test_id, 'action': 'start'}, token=Ctx.admin_token)
    check(st == 200 and b['status'] == 'running', '试验应进入 running')
    # 速度越界应被拒
    st, b = POST('/api/tests', {'project_id': Ctx.project_id, 'sample_no': 'X', 'peel_speed': 500},
                 token=Ctx.admin_token)
    check(st != 201, '剥离速度超 100mm/min 应被拒绝')


def tc06_emergency_stop():
    # 单独建一个试验用于急停
    st, b = POST('/api/tests', {'project_id': Ctx.project_id, 'sample_no': 'P1016R-ESTOP',
                                'peel_speed': 20}, token=Ctx.admin_token)
    tid = b['test']['id']
    POST('/api/test_ops', {'test_id': tid, 'action': 'start'}, token=Ctx.admin_token)
    st, b = POST('/api/test_ops', {'test_id': tid, 'action': 'emergency', 'reason': '力值超限'},
                 token=Ctx.admin_token)
    check(st == 200 and b['status'] == 'aborted', '急停后状态应为 aborted')
    st, b = GET(f'/api/tests?id={tid}', token=Ctx.admin_token)
    check(b['test']['status'] == 'aborted', '试验记录应为 aborted')
    check(b['test'].get('abort_reason'), '应记录急停原因')


def tc07_realtime_poll():
    # 新建并启动一个试验，反复轮询大屏接口推进仿真
    st, b = POST('/api/tests', {'project_id': Ctx.project_id, 'sample_no': 'P1016R-RT',
                                'peel_speed': 15, 'pass_threshold': 70}, token=Ctx.admin_token)
    tid = b['test']['id']
    Ctx.rt_test_id = tid
    POST('/api/test_ops', {'test_id': tid, 'action': 'start'}, token=Ctx.admin_token)
    last_pos = -1
    series_len = 0
    for _ in range(12):
        st, b = GET(f'/api/realtime_poll?test_id={tid}', token=Ctx.admin_token)
        check(st == 200, f'大屏轮询应返回200, 实际{st}')
        check('series' in b and 'stats' in b, '大屏应返回 series 与 stats')
        check(b['position_mm'] >= last_pos, '位移应单调推进')
        last_pos = b['position_mm']
        series_len = len(b['series'])
    check(last_pos > 0, '多次轮询后位移应大于0')
    check(series_len > 0, '应生成条带曲线数据')
    check(b['stats']['strip_count'] == 30, '应为30条带')


def tc08_history_query():
    st, b = GET(f'/api/data?action=history&test_id={Ctx.rt_test_id}&per_page=2000',
                token=Ctx.admin_token)
    check(st == 200, f'历史查询应返回200, 实际{st}')
    check(b['total'] > 0, '历史数据应大于0条')
    check(len(b['data']) > 0 and 'force_n' in b['data'][0], '数据应含 force_n 字段')


def tc09_analysis_linkage():
    st, b = GET(f'/api/data?action=analysis&test_id={Ctx.rt_test_id}', token=Ctx.admin_token)
    check(st == 200, f'试验分析应返回200, 实际{st}')
    check(b['overall_stats']['count'] > 0, '应有整体统计')
    check(len(b['force_distribution']) > 0, '应有力幅值直方图')
    check(len(b['force_vs_position']) > 0, '应有力-位移曲线')
    # 跨试验聚合 (联动钻取数据源)
    st, o = GET('/api/analysis?action=overview', token=Ctx.admin_token)
    check(st == 200 and o['tests'] >= 1, '分析总览应可用')
    st, c = GET('/api/analysis?action=compare', token=Ctx.admin_token)
    check(st == 200 and 'compare' in c, '规格对比应可用')


def tc10_single_report():
    st, b = GET(f'/api/report?action=json&test_id={Ctx.rt_test_id}', token=Ctx.admin_token)
    check(st == 200, f'报告JSON应返回200, 实际{st}')
    check('summary' in b and 'results' in b, '报告应含 summary 与 results')
    # DOCX 导出 (二进制, ZIP/OOXML 头为 PK\x03\x04)
    st, content = GET(f'/api/report?action=docx&test_id={Ctx.rt_test_id}',
                      token=Ctx.admin_token, raw=True)
    check(st == 200, f'DOCX导出应返回200, 实际{st}')
    check(content[:2] == b'PK', 'DOCX 应为有效 OOXML(PK) 文件')
    check(len(content) > 2000, 'DOCX 文件应有实质内容')


def tc11_batch_zip():
    st, content = GET(f'/api/report?action=zip&project_id={Ctx.project_id}',
                      token=Ctx.admin_token, raw=True)
    check(st == 200, f'批量ZIP应返回200, 实际{st}')
    check(content[:2] == b'PK', 'ZIP 文件头应为 PK')
    zf = zipfile.ZipFile(io.BytesIO(content))
    names = zf.namelist()
    check(len(names) >= 1, 'ZIP 内应至少含一份报告')
    check(all(n.endswith('.docx') for n in names), 'ZIP 内应全部为 docx 报告')


def tc12_settings_change():
    st, b = PUT('/api/settings', {'settings': {'pass_threshold': '75'}}, token=Ctx.admin_token)
    check(st == 200, f'设置更新应返回200, 实际{st}')
    st, b = GET('/api/settings', token=Ctx.admin_token)
    check(b['settings_map'].get('pass_threshold') == '75', '设置应已持久化为75')
    # 还原默认
    PUT('/api/settings', {'settings': {'pass_threshold': '70'}}, token=Ctx.admin_token)


def tc13_audit_query():
    st, b = GET('/api/admin?action=audit&per_page=50', token=Ctx.admin_token)
    check(st == 200, f'审计查询应返回200, 实际{st}')
    check(b['total'] > 0, '审计日志应有记录 (登录/创建等)')
    actions = {r['action'] for r in b['logs']}
    check('login' in actions or 'create' in actions, '应记录登录或创建操作')
    # 游客查询审计应被拒
    st, b = GET('/api/admin?action=audit')
    check(st == 403, f'游客查询审计应返回403, 实际{st}')


def tc14_guest_readonly():
    # 游客可读
    st, b = GET('/api/projects')
    check(st == 200, f'游客读取项目应返回200, 实际{st}')
    # 游客写入应被拒
    st, b = POST('/api/projects', {'name': '游客非法创建'})
    check(st == 403, f'游客创建项目应返回403, 实际{st}')
    # 游客急停应被拒
    st, b = POST('/api/test_ops', {'test_id': Ctx.test_id, 'action': 'emergency'})
    check(st == 403, f'游客急停应返回403, 实际{st}')


def tc15_dataset_repro():
    st, b = GET('/api/dataset?action=all')
    check(st == 200, f'数据集复现接口应返回200, 实际{st}')
    for key in ('stats', 'calibration', 'model_params', 'curve', 'histogram'):
        check(key in b, f'数据集应含 {key}')
    # 标定线性度复现 (R² 接近 1)
    cal = b['calibration']
    check('force' in cal, '应含拉力标定')
    # 模型参数与论文一致性 (平台/缺陷双峰)
    mp = b['model_params']
    check(mp.get('plateau_mean', 0) > 50, '平台力应在合理量级')
    check(mp.get('defect_mean', 999) < mp.get('plateau_mean', 0), '缺陷力应低于平台力')


def perf_smoke():
    """性能冒烟: 记录核心只读接口耗时 (与论文表6-4 量级对照)。"""
    print('\n— 性能冒烟 (本地 SQLite, 仅供量级参考) —')
    for label, path in [
        ('projects 列表', '/api/projects'),
        ('tests 列表', '/api/tests'),
        ('analysis 总览', '/api/analysis?action=overview'),
        ('history 查询', f'/api/data?action=history&test_id={Ctx.rt_test_id}&per_page=500'),
    ]:
        t0 = time.time()
        st, _ = GET(path, token=Ctx.admin_token)
        dt = (time.time() - t0) * 1000
        print(f'  {label:14s} {dt:7.1f} ms  (HTTP {st})')


# ──────────────────────────── 服务器生命周期 ────────────────────────────
def start_server(port, db_path):
    env = dict(os.environ)
    env['SQLITE_PATH'] = db_path
    env['PYTHONIOENCODING'] = 'utf-8'
    env.pop('DATABASE_URL', None)  # 强制 SQLite 演示模式
    proc = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, 'dev_server.py'), '--port', str(port)],
        cwd=ROOT, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    # 等待就绪
    for _ in range(60):
        try:
            st, _ = GET('/api/init_db')
            if st == 200:
                return proc
        except Exception:
            pass
        time.sleep(0.5)
    proc.terminate()
    raise RuntimeError('dev_server 未能在超时时间内就绪')


def main():
    global BASE
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--keep', action='store_true', help='保留测试数据库')
    args = parser.parse_args()
    BASE = f'http://127.0.0.1:{args.port}'

    db_path = os.path.join(ROOT, 'tests', '.test_peeling.db')
    for ext in ('', '-wal', '-shm'):
        p = db_path + ext
        if os.path.exists(p):
            os.remove(p)

    print('启动演示服务器 (SQLite)...')
    proc = start_server(args.port, db_path)
    print(f'服务器就绪: {BASE}\n')
    print('=' * 64)
    print(' 管道补口自动剥离系统 — 功能用例测试 TC-01 ~ TC-15')
    print('=' * 64)

    try:
        case('TC-01', '用户登录成功', tc01_login_ok)
        case('TC-02', '错误密码登录被拒(401)', tc02_login_bad)
        case('TC-03', '用户注册(授权码写权限)', tc03_register)
        case('TC-04', '项目增删改查 CRUD', tc04_project_crud)
        case('TC-05', '试验创建与启动', tc05_test_start)
        case('TC-06', '紧急停止(急停)', tc06_emergency_stop)
        case('TC-07', '实时监控大屏刷新', tc07_realtime_poll)
        case('TC-08', '历史数据查询', tc08_history_query)
        case('TC-09', '数据分析与图表联动', tc09_analysis_linkage)
        case('TC-10', '单份试验报告(JSON+Word)', tc10_single_report)
        case('TC-11', '批量报告打包(ZIP)', tc11_batch_zip)
        case('TC-12', '系统设置变更', tc12_settings_change)
        case('TC-13', '审计日志查询(管理员)', tc13_audit_query)
        case('TC-14', '游客只读权限控制', tc14_guest_readonly)
        case('TC-15', '论文数据集可复现', tc15_dataset_repro)
        perf_smoke()
    finally:
        if not args.keep:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()

    passed = sum(1 for r in RESULTS if r[2])
    total = len(RESULTS)
    print('\n' + '=' * 64)
    print(f' 结果: {passed}/{total} 通过  ({passed / total * 100:.0f}%)')
    print('=' * 64)
    if passed != total:
        for code, title, ok, dt, detail in RESULTS:
            if not ok:
                print(f'  ✗ {code} {title}: {detail}')
        sys.exit(1)
    print(' 全部功能用例通过 ✓')
    sys.exit(0)


if __name__ == '__main__':
    main()
