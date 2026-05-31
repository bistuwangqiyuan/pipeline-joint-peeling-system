"""一键运行全部可复现分析: 统计 + 标定 + 模型 + 图表.

运行: python -m analysis.run_all
输出: analysis/out/ (JSON) 与 analysis/out/figures/ (PNG)
"""
from . import stats, calibration, peeling_model, figures


def main():
    print("\n[1/4] 数据集统计 (表5-4) ...")
    stats.main()
    print("\n[2/4] 标定与计量溯源 (表5-1/5-2/5-3) ...")
    calibration.main()
    print("\n[3/4] 剥离力模型拟合 ...")
    peeling_model.main()
    print("\n[4/4] 图表生成 (图5-6/5-7/5-8/6-1 + 标定图) ...")
    figures.main()
    print("\n全部分析完成，结果位于 analysis/out/")


if __name__ == "__main__":
    main()
