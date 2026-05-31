"""为演示/截图填充示例数据。

通过 HTTP API 以管理员身份创建一个项目 + 多个试验，启动并推进仿真，
使大屏/分析/报告页面有真实可视化数据。

用法: python tests/seed_demo.py [--base http://127.0.0.1:8000] [--polls 60]
"""
import argparse
import json
import time
import urllib.request
import urllib.error

BASE = 'http://127.0.0.1:8000'


def req(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.getcode(), json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def main():
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=BASE)
    ap.add_argument('--polls', type=int, default=60)
    args = ap.parse_args()
    BASE = args.base

    req('GET', '/api/init_db')
    _, lr = req('POST', '/api/auth?action=login', {'username': 'admin', 'password': 'admin'})
    token = lr['token']
    print('登录成功')

    _, pr = req('POST', '/api/projects', {
        'name': '西气东输三线 φ1016 补口剥离检测', 'pipe_spec': 'Φ1016', 'sample_type': 'pipe',
        'responsible': '张工', 'location': '中卫压气站', 'status': 'in_progress',
        'description': '3PE 补口防腐层 200℃ 热熔胶剥离力抽检',
    }, token=token)
    pid = pr['project']['id']
    print('项目已建:', pid)

    samples = [
        ('P1016R-02F', 12, 70), ('P1016R-05F', 15, 70), ('P1016R-08F', 10, 75),
    ]
    test_ids = []
    for sn, spd, th in samples:
        _, tr = req('POST', '/api/tests', {
            'project_id': pid, 'sample_no': sn, 'operator': '李技术员', 'pipe_spec': 'Φ1016',
            'joint_position': '12点钟方向', 'peel_speed': spd, 'max_travel': 2800,
            'pass_threshold': th, 'strip_count': 30, 'ambient_temp': 23.5, 'humidity': 55,
        }, token=token)
        tid = tr['test']['id']
        test_ids.append(tid)
        req('POST', '/api/test_ops', {'test_id': tid, 'action': 'start'}, token=token)
        print('试验已启动:', sn, tid)

    # 推进仿真至完成 (每次轮询推进 5 点, 共 240 点)
    for tid in test_ids:
        for _ in range(args.polls):
            _, b = req('GET', f'/api/realtime_poll?test_id={tid}')
            if not b.get('is_running'):
                break
            time.sleep(0.01)
        req('POST', '/api/test_ops', {'test_id': tid, 'action': 'stop'}, token=token)
        print('试验完成:', tid)

    print('演示数据填充完成。')


if __name__ == '__main__':
    main()
