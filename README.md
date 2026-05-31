# 管道补口自动剥离系统 V2

Pipeline Joint-Coating Automatic Peeling System

面向管道补口（防腐补口层）**直线位移剥离**试验的 Web 测控与数据管理平台：单杆伺服电动缸驱动、S 型拉压力传感器（**0–1000 N**）、剥离速度 **1–100 mm/min**，全部数据由可复现的 Python 模型从真实试验 CSV 计算得出。

## 文档

- [软件使用说明（用户手册）](docs/软件使用说明.md) — 角色权限、逐页操作指南（含截图）、典型流程与 FAQ
- [技术开发说明](docs/技术开发说明.md) — 架构、技术栈、数据库设计、API 规范、模拟器/分析管线、部署与二次开发

## 技术栈

- **前端**: HTML5 / CSS3 / JavaScript + ECharts + Canvas（深蓝发光工业大屏风格，响应式）
- **API**: Python 3.11+ / Flask 风格 Serverless Functions（Vercel）
- **数据库**: Neon PostgreSQL（生产） / SQLite（本地演示，零依赖）
- **鉴权**: JWT + bcrypt（PBKDF2-SHA256 回退）
- **数据/图表复现**: numpy / scipy / matplotlib（离线）
- **报告**: python-docx（.docx）+ ZIP 批量打包
- **部署**: Vercel Serverless

## 功能模块（论文 8 大模块）

1. **实时监控大屏** — KPI、≤30 条剥离力-位移滚动曲线、通道力对比、状态饼图、力幅值直方图、实时报警、设备状态、断网自动重连
2. **试验控制面板** — 参数下发（速度/最大行程/采样频率/最大允许力），开始/暂停/停止/**急停**状态机，空格急停
3. **设备监控** — 伺服电动缸、S 型拉压力传感器（0–1000 N）、直线位置传感器、急停安全回路（RS-485 / Modbus RTU）
4. **项目管理** — 列表/详情两级，CRUD，筛选排序，统计（试验数/平均·最大·最小力/合格率）
5. **数据分析** — 趋势/对比/合格分布/直方图与累积分布，图表联动钻取，**内置真实数据集复现**（图 5-6 曲线 / 5-7 热力图 / 5-8 双峰直方图），CSV 导出
6. **试验报告** — 六章节结构化报告，打印 / CSV / **导出 Word(.docx)** / 批量 ZIP
7. **用户与权限** — 登录 / 注册 / 授权码申请 / 个人资料 / 管理员用户管理
8. **系统设置与审计** — 分组参数配置，审计日志多维检索与 CSV 导出

## 访问与角色模型

| 角色 | 权限 |
|------|------|
| **游客 (guest)** | 默认未登录身份，**只读浏览**全部页面与数据 |
| **普通用户 (user)** | 登录后凭**授权码**获得写入权限（创建项目/试验、控制试验等） |
| **管理员 (admin)** | 全部权限，含用户管理与审计 |

> 写操作经 `@require_write`、敏感操作经 `@require_admin` 校验 JWT + 角色，失败返回 401/403，并写入审计日志。

## 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| admin  | admin  | 管理员 |
| admin1 | admin1 | 管理员 |
| admin2 | admin2 | 管理员 |
| user1  | user1  | 普通用户 |
| test1  | test1  | 测试用户 |

授权码：`test12`（普通用户在个人资料页提交后获得写入权限）

## 本地运行

```bash
pip install -r requirements.txt -r requirements-dev.txt   # 含分析/测试依赖

python dev_server.py            # 启动本地服务 (默认 http://127.0.0.1:8000，SQLite 演示库)
```

首次启动会自动初始化 SQLite 演示库并预置上述账号。浏览器访问 `http://127.0.0.1:8000`。

可选填充演示数据（项目/试验/采样点，便于查看图表与导出报告）：

```bash
python tests/seed_demo.py
```

## 可复现数据与图表

所有论文数值/图表均由 Python 直接从原始 CSV（`数据-拉力值1mm纵轴20mm横轴条带/`）计算，可复现：

```bash
python -m analysis.run_all        # 一键：统计(表5-4)+标定(表5-1/2/3)+模型拟合+图表(5-6/5-7/5-8/6-1)
python -m analysis.web_export     # 导出前端/接口用数据集 → analysis/out/web/dataset_web.json
python -m analysis.schematics     # 生成架构/用例/ER/流程/机械/电路示意图
```

单步运行（等价拆分）：

```bash
python -m analysis.stats          # 表 5-4 数据集统计 → analysis/out/dataset_stats.json
python -m analysis.calibration    # 表 5-1/5-2/5-3 标定 → analysis/out/calibration.json
python -m analysis.peeling_model  # 剥离力空间模型参数 → analysis/out/peeling_model_params.json
python -m analysis.figures        # 图 5-6/5-7/5-8/6-1 等 → analysis/out/figures/*.png
```

> 数据集实测值与论文标称值存在差异时，以脚本**实算值**为准并在输出 JSON / 注释中对账说明。

生成软著申请 Word 文档（含截图与上述全部图表）：

```bash
python generate_docx.py           # → 软著申请书-管道补口自动剥离系统.docx
```

## 测试（论文 15 条功能用例，目标 100%）

```bash
python tests/run_tests.py         # TC-01~TC-15 功能用例 + 性能冒烟
python tests/test_data_repro.py   # 数据/图表可复现断言
```

`run_tests.py` 自动拉起 `dev_server.py` 子进程、初始化库、执行 HTTP 断言并输出通过率报告。

## 部署到 Vercel

1. 推送代码至 GitHub
2. 在 Vercel 中导入项目
3. 设置环境变量：
   - `DATABASE_URL` — Neon PostgreSQL 连接字符串
   - `JWT_SECRET` — JWT 签名密钥
   - 可选 `GUEST_USER_ID`（默认 `1`）— 游客只读身份关联的用户 ID
4. 部署完成后访问 `/api/init_db` 初始化数据库

## 目录结构

```
api/              Serverless 接口 (auth/projects/tests/data/test_ops/realtime_poll/
                  devices/admin/settings/analysis/report/dataset 等) 与 _lib/
public/           前端页面、css/、js/、assets/
analysis/         可复现数据分析与图表/示意图生成 (dataset/stats/calibration/
                  figures/peeling_model/schematics)，输出至 analysis/out/
tests/            run_tests.py / test_data_repro.py / seed_demo.py
dev_server.py     本地路由 + 静态文件服务 (SQLite 演示模式)
generate_docx.py  软著申请书生成
```
