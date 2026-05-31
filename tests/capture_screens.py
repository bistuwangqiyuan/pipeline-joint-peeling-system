"""系统主要功能测试截图 (Playwright + 本地 Edge)。

以 admin 登录、1440x900 桌面视口 (高清 @2x)，对全部主要功能页面逐一截图，
统一保存到项目根目录的「软件截图」文件夹。

前置: 本地 dev_server 已在 http://127.0.0.1:8000 运行 (python dev_server.py)，
      并已填充演示数据 (python tests/seed_demo.py)。

用法: python tests/capture_screens.py [--base http://127.0.0.1:8000]
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

BASE = 'http://127.0.0.1:8000'
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO_ROOT, '软件截图')

VIEWPORT = {'width': 1440, 'height': 900}
SCALE = 2


def api(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.getcode(), json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def prepare_running_test():
    """登录 admin，新建并启动一个试验、推进若干步，返回 (token, test_id)，保持运行中。"""
    _, lr = api('POST', '/api/auth?action=login', {'username': 'admin', 'password': 'admin'})
    token = lr.get('token')
    _, pl = api('GET', '/api/projects', token=token)
    projects = pl.get('projects', [])
    pid = projects[0]['id'] if projects else None
    if pid is None:
        _, pr = api('POST', '/api/projects', {
            'name': '实时监控演示项目', 'pipe_spec': 'Φ1016', 'sample_type': 'pipe',
            'responsible': '张工', 'location': '中卫压气站', 'status': 'in_progress',
        }, token=token)
        pid = pr['project']['id']

    _, tr = api('POST', '/api/tests', {
        'project_id': pid, 'sample_no': 'P1016R-LIVE', 'operator': '李技术员', 'pipe_spec': 'Φ1016',
        'joint_position': '12点钟方向', 'peel_speed': 12, 'max_travel': 2800,
        'pass_threshold': 70, 'strip_count': 30, 'ambient_temp': 23.5, 'humidity': 55,
    }, token=token)
    tid = tr['test']['id']
    api('POST', '/api/test_ops', {'test_id': tid, 'action': 'start'}, token=token)
    # 推进仿真，生成可视化曲线，但保持运行中 (不跑满)
    for _ in range(14):
        _, b = api('GET', f'/api/realtime_poll?test_id={tid}', token=token)
        if not b.get('is_running'):
            break
        time.sleep(0.02)
    return token, tid


def shot(page, name, wait_ms=1400):
    page.wait_for_timeout(wait_ms)
    path = os.path.join(OUT_DIR, name)
    page.screenshot(path=path, full_page=False)
    size = os.path.getsize(path)
    print(f'  [ok] {name}  ({size} bytes)')


def goto(page, url, wait_ms=1200):
    page.goto(BASE + url, wait_until='networkidle', timeout=30000)
    page.wait_for_timeout(wait_ms)


def main():
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=BASE)
    args = ap.parse_args()
    BASE = args.base

    os.makedirs(OUT_DIR, exist_ok=True)
    print('准备运行中的试验数据 ...')
    token, live_tid = prepare_running_test()
    print(f'  运行中试验 id={live_tid}')

    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=SCALE,
                                  locale='zh-CN')
        page = ctx.new_page()

        print('截图中 ...')
        # 1. 登录页 (登出态)
        goto(page, '/index.html')
        shot(page, '01-登录页面.png')

        # 2. 注册页 (登出态)
        goto(page, '/register.html')
        shot(page, '02-用户注册.png')

        # 执行登录 (admin)，令牌写入 localStorage
        page.goto(BASE + '/index.html', wait_until='networkidle')
        page.fill('#username', 'admin')
        page.fill('#password', 'admin')
        page.click('#loginBtn')
        page.wait_for_url('**/dashboard.html', timeout=15000)
        page.wait_for_timeout(1000)

        # 3. 实时监控大屏 (运行中 + 实时曲线)
        goto(page, '/dashboard.html', wait_ms=600)
        shot(page, '03-实时监控大屏.png', wait_ms=3200)

        # 4. 试验控制面板
        goto(page, '/control.html')
        shot(page, '04-试验控制面板.png')

        # 5. 设备监控
        goto(page, '/devices.html')
        shot(page, '05-设备监控.png', wait_ms=1800)

        # 6. 项目管理 (列表)
        goto(page, '/projects.html')
        shot(page, '06-项目管理.png')

        # 7. 项目详情 (点开第一条)
        try:
            card = page.query_selector('.info-card')
            if card:
                card.click()
                page.wait_for_timeout(1500)
                detail = page.query_selector('#detail')
                if detail:
                    detail.scroll_into_view_if_needed()
                    page.wait_for_timeout(400)
            shot(page, '07-项目详情.png')
        except Exception as e:
            print('  [warn] 项目详情:', e)

        # 8. 数据分析 (试验数据分析)
        goto(page, '/analysis.html')
        shot(page, '08-数据分析.png', wait_ms=2200)

        # 9. 数据集复现 (切换到复现 tab)
        try:
            page.click('.tab-btn[data-tab="repro"]')
            page.wait_for_selector('#reproContent', state='visible', timeout=15000)
            page.wait_for_timeout(2600)
            page.evaluate("window.scrollTo(0,0)")
            shot(page, '09-数据集复现.png', wait_ms=400)
        except Exception as e:
            print('  [warn] 数据集复现:', e)

        # 10. 试验报告 (选中一条已完成试验，渲染报告预览)
        goto(page, '/reports.html', wait_ms=1500)
        try:
            items = page.query_selector_all('#testList .pick-item')
            target = None
            for it in items:
                if '已完成' in (it.inner_text() or ''):
                    target = it
                    break
            (target or (items[0] if items else None)) and (target or items[0]).click()
            page.wait_for_timeout(1800)
        except Exception as e:
            print('  [warn] 报告预览:', e)
        shot(page, '10-试验报告.png', wait_ms=600)

        # 11. 用户与权限管理
        goto(page, '/users.html')
        shot(page, '11-用户权限管理.png')

        # 12. 审计日志 (users 页的 audit tab)
        try:
            page.click('.tab-btn[data-tab="audit"]')
            page.wait_for_timeout(1500)
            shot(page, '12-审计日志.png', wait_ms=400)
        except Exception as e:
            print('  [warn] 审计日志:', e)

        # 13. 系统设置
        goto(page, '/settings.html')
        shot(page, '13-系统设置.png')

        # 14. 个人资料
        goto(page, '/profile.html')
        shot(page, '14-个人资料.png')

        # 15. 关于系统
        goto(page, '/about.html')
        shot(page, '15-关于系统.png')

        # 16. 帮助中心
        goto(page, '/help.html')
        shot(page, '16-帮助中心.png')

        # 17. 404 页面
        goto(page, '/404.html')
        shot(page, '17-404页面.png')

        ctx.close()
        browser.close()

    # 收尾: 停止运行中的演示试验
    try:
        api('POST', '/api/test_ops', {'test_id': live_tid, 'action': 'stop'}, token=token)
    except Exception:
        pass

    files = sorted(os.listdir(OUT_DIR))
    print(f'\n完成: {len([f for f in files if f.endswith(".png")])} 张截图 → {OUT_DIR}')


if __name__ == '__main__':
    main()
