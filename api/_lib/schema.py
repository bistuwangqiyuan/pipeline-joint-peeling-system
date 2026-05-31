"""数据库模式定义 (论文 4.4 节, 6 张关系表).

表: users / projects / tests / data_points / settings / audit_log
以 PostgreSQL 方言书写; SQLite 模式由 db._translate_pg_to_sqlite 转换。
集中维护以保证 Neon (生产) 与 SQLite (演示) 两种引擎结构一致。
"""

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) UNIQUE NOT NULL,
    password_hash VARCHAR(128) NOT NULL,
    role VARCHAR(16) NOT NULL DEFAULT 'user',
    phone VARCHAR(20),
    auth_code VARCHAR(64),
    status SMALLINT NOT NULL DEFAULT 1,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    pipe_spec VARCHAR(64) NOT NULL DEFAULT 'Φ1016',
    sample_type VARCHAR(32) NOT NULL DEFAULT 'pipe',
    responsible VARCHAR(100),
    location VARCHAR(200),
    status VARCHAR(20) NOT NULL DEFAULT 'created',
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tests (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    sample_no VARCHAR(64) NOT NULL,
    operator VARCHAR(100),
    pipe_spec VARCHAR(64),
    joint_position VARCHAR(100),
    peel_speed DECIMAL(8,3) NOT NULL DEFAULT 10,
    max_travel DECIMAL(10,2) NOT NULL DEFAULT 2800,
    sample_rate DECIMAL(8,2) NOT NULL DEFAULT 10,
    max_force DECIMAL(10,2) NOT NULL DEFAULT 1000,
    pass_threshold DECIMAL(10,2) NOT NULL DEFAULT 70,
    strip_count INTEGER NOT NULL DEFAULT 30,
    strip_width DECIMAL(8,2) NOT NULL DEFAULT 20,
    ambient_temp DECIMAL(6,2),
    humidity DECIMAL(6,2),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    current_position DECIMAL(10,2) NOT NULL DEFAULT 0,
    sim_running BOOLEAN NOT NULL DEFAULT FALSE,
    sim_seed INTEGER,
    abort_reason VARCHAR(200),
    notes TEXT,
    started_at TIMESTAMP WITH TIME ZONE,
    ended_at TIMESTAMP WITH TIME ZONE,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS data_points (
    id BIGSERIAL PRIMARY KEY,
    test_id INTEGER REFERENCES tests(id) ON DELETE CASCADE,
    strip_number INTEGER NOT NULL,
    position_mm DECIMAL(10,2) NOT NULL,
    force_n DECIMAL(10,2) NOT NULL,
    speed DECIMAL(8,3),
    ts TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    id SERIAL PRIMARY KEY,
    skey VARCHAR(100) UNIQUE NOT NULL,
    svalue TEXT,
    sgroup VARCHAR(50) NOT NULL DEFAULT 'basic',
    description TEXT,
    updated_by INTEGER REFERENCES users(id),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER,
    username VARCHAR(64),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50),
    resource_id INTEGER,
    details TEXT,
    ip_address VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_data_points_test ON data_points(test_id);
CREATE INDEX IF NOT EXISTS idx_data_points_test_strip ON data_points(test_id, strip_number);
CREATE INDEX IF NOT EXISTS idx_data_points_test_ts ON data_points(test_id, ts);
CREATE INDEX IF NOT EXISTS idx_tests_project ON tests(project_id);
CREATE INDEX IF NOT EXISTS idx_tests_status ON tests(status);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at);
"""


# 预置账号 (username, password_plain, role, phone, auth_code)
DEFAULT_USERS = [
    ("admin", "admin", "admin", None, None),
    ("admin1", "admin1", "admin", None, None),
    ("admin2", "admin2", "admin", None, None),
    ("user1", "user1", "user", None, "test12"),
    ("test1", "test1", "user", None, None),
]


# 系统设置 (key, value, group, description)
DEFAULT_SETTINGS = [
    # 基础参数
    ("default_peel_speed", "10", "basic", "默认剥离速度(mm/min)"),
    ("default_max_travel", "2800", "basic", "默认最大行程(mm)"),
    ("default_sample_rate", "10", "basic", "默认采样频率(Hz)"),
    ("default_strip_width", "20", "basic", "条带宽度(mm)"),
    ("default_strip_count", "30", "basic", "默认条带数量"),
    ("force_full_scale", "1000", "basic", "S型传感器量程(N)"),
    # 报警阈值
    ("pass_threshold", "70", "alarm", "合格阈值(N)"),
    ("force_alarm_high", "950", "alarm", "拉力上限报警(N)"),
    ("comm_timeout_ms", "500", "alarm", "通信超时(ms)"),
    ("polling_interval", "200", "alarm", "实时轮询间隔(ms)"),
    # 报告模板
    ("report_company", "国家石油天然气管网集团有限公司", "report", "报告抬头单位"),
    ("report_template", "standard", "report", "报告模板"),
    # 备份策略
    ("backup_period_days", "7", "backup", "数据备份周期(天)"),
    ("data_retention_days", "365", "backup", "数据保留期(天)"),
]


# 演示项目 (name, description, pipe_spec, sample_type, responsible, location, status)
DEMO_PROJECTS = [
    ("国家管网西气东输补口检测", "Φ1016 mm 长输管道补口防腐层自动剥离质量验证示范项目",
     "Φ1016", "pipe", "张工", "新疆维吾尔自治区", "in_progress"),
    ("漠大线补口质量抽检", "Φ1219 mm 管道补口热收缩带剥离强度抽检",
     "Φ1219", "pipe", "李工", "黑龙江省", "created"),
]
