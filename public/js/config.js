const CONFIG = {
    API_BASE: '/api',
    POLLING_INTERVAL: 800,        // 实时大屏轮询节拍 (ms)
    STRIP_COUNT: 30,              // 默认条带数量
    STRIP_WIDTH: 20,              // 条带宽度 (mm)
    FORCE_FULL_SCALE: 1000,       // S型传感器量程 (N)
    PASS_THRESHOLD: 70,           // 默认合格阈值 (N)
    SPEED_MIN: 1,                 // 剥离速度下限 (mm/min)
    SPEED_MAX: 100,               // 剥离速度上限 (mm/min)
    DEFAULT_MAX_TRAVEL: 2800,     // 默认最大行程 (mm)
    TOKEN_KEY: 'peeling_token',
    USER_KEY: 'peeling_user',
};

const PAGES = {
    LOGIN: '/index.html',
    REGISTER: '/register.html',
    DASHBOARD: '/dashboard.html',
    CONTROL: '/control.html',
    DEVICES: '/devices.html',
    PROJECTS: '/projects.html',
    ANALYSIS: '/analysis.html',
    REPORTS: '/reports.html',
    USERS: '/users.html',
    SETTINGS: '/settings.html',
    PROFILE: '/profile.html',
    ABOUT: '/about.html',
    HELP: '/help.html',
};

const STATUS_LABELS = {
    created: '已创建',
    pending: '待执行',
    running: '运行中',
    paused: '已暂停',
    completed: '已完成',
    aborted: '已中止',
    in_progress: '进行中',
};

const ROLE_LABELS = {
    admin: '管理员',
    user: '授权用户',
    guest: '访客(只读)',
    test: '测试用户',
};

const PIPE_SPECS = ['Φ1016', 'Φ1219', 'Φ711', 'Φ508', '300×300板型', '300×600板型'];
