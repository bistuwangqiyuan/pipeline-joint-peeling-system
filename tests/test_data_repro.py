"""数据可复现性测试。

验证:
1. analysis 离线产物 (统计/标定/模型参数/前端复现 JSON) 已生成且数值合理。
2. 实时模拟器的剥离曲线在相同随机种子下完全可复现，不同种子下有差异。
3. 力值约束 (0–1000 N) 与双峰 (平台/缺陷) 形态成立。

用法: python tests/test_data_repro.py  (退出码 0=通过)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print(f'  [FAIL] {msg}')
    else:
        print(f'  [ok]   {msg}')


def test_offline_artifacts():
    print('\n[1] 离线分析产物')
    out = os.path.join(ROOT, 'analysis', 'out')
    for name in ('dataset_stats.json', 'calibration.json', 'peeling_model_params.json'):
        check(os.path.exists(os.path.join(out, name)), f'{name} 存在')
    web = os.path.join(out, 'web', 'dataset_web.json')
    check(os.path.exists(web), 'web/dataset_web.json 存在')

    with open(os.path.join(out, 'peeling_model_params.json'), encoding='utf-8') as fh:
        mp = json.load(fh)
    plateau = mp.get('plateau_mean') or mp.get('PLATEAU_MEAN')
    defect = mp.get('defect_mean') or mp.get('DEFECT_MEAN')
    check(plateau and plateau > 50, f'平台力均值合理 ({plateau})')
    check(defect and defect < plateau, f'缺陷力 < 平台力 ({defect} < {plateau})')


def test_simulator_reproducible():
    print('\n[2] 模拟器可复现性')
    from api._lib import simulator as sim

    c1 = sim._strip_curve(12345, 7, 240)
    c2 = sim._strip_curve(12345, 7, 240)
    check(c1 == c2, '相同种子+条带 → 曲线完全一致')

    c3 = sim._strip_curve(999, 7, 240)
    check(c1 != c3, '不同种子 → 曲线不同')

    allv = [v for sn in range(1, 31) for v in sim._strip_curve(2026, sn, 240)]
    check(all(0.0 <= v <= 1000.0 for v in allv), '所有力值落在 0–1000 N 区间')
    hi = sum(1 for v in allv if v > 60)
    lo = sum(1 for v in allv if v < 45)
    check(hi > 0 and lo > 0, f'存在平台段与缺陷段双峰 (高={hi}, 低={lo})')


def test_summary_stable():
    print('\n[3] 统计聚合稳定性')
    from api._lib import simulator as sim
    # 直接基于曲线计算条带均值，验证可复现统计逻辑
    means_a = [round(sum(sim._strip_curve(555, sn, 240)) / 240, 4) for sn in range(1, 11)]
    means_b = [round(sum(sim._strip_curve(555, sn, 240)) / 240, 4) for sn in range(1, 11)]
    check(means_a == means_b, '条带均值在相同种子下稳定可复现')


def main():
    print('=' * 56)
    print(' 数据可复现性测试')
    print('=' * 56)
    test_offline_artifacts()
    test_simulator_reproducible()
    test_summary_stable()
    print('\n' + '=' * 56)
    if FAILS:
        print(f' 失败 {len(FAILS)} 项')
        sys.exit(1)
    print(' 数据可复现性全部通过 ✓')
    sys.exit(0)


if __name__ == '__main__':
    main()
