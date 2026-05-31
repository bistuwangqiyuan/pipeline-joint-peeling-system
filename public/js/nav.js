const Nav = {
    init() {
        this.renderSidebar();
        this.highlightCurrent();
        this.bindEvents();
    },

    renderSidebar() {
        const sidebar = document.getElementById('sidebar');
        if (!sidebar) return;

        const user = Auth.getUser();
        const isAdmin = Auth.isAdmin();
        const isGuest = Auth.isGuest();
        const canWrite = Auth.canWrite();
        const initial = user && user.username ? user.username.charAt(0).toUpperCase() : '游';
        const roleLabel = ROLE_LABELS[user.role] || user.role || '访客';
        const writeBadge = canWrite
            ? '<span class="write-pill ok">可写</span>'
            : '<span class="write-pill ro">只读</span>';

        sidebar.innerHTML = `
            <div class="sidebar-brand">
                <img src="/assets/logomini.png" alt="国家管网" class="brand-logo-icon">
                <div>
                    <div class="brand-text">管道补口自动剥离系统</div>
                    <div class="brand-sub">PipeChina · 智能检测装备</div>
                </div>
            </div>
            <nav class="sidebar-nav">
                <div class="nav-section">监控中心</div>
                <a href="/dashboard.html" class="nav-item" data-page="dashboard"><span class="nav-icon">📊</span><span>实时监控大屏</span></a>
                <a href="/control.html" class="nav-item" data-page="control"><span class="nav-icon">🎛</span><span>试验控制</span></a>
                <a href="/devices.html" class="nav-item" data-page="devices"><span class="nav-icon">🔌</span><span>设备监控</span></a>
                <div class="nav-section">数据管理</div>
                <a href="/projects.html" class="nav-item" data-page="projects"><span class="nav-icon">📁</span><span>项目管理</span></a>
                <a href="/analysis.html" class="nav-item" data-page="analysis"><span class="nav-icon">📈</span><span>数据分析</span></a>
                <a href="/reports.html" class="nav-item" data-page="reports"><span class="nav-icon">📋</span><span>试验报告</span></a>
                ${isAdmin ? `
                <div class="nav-section">系统管理</div>
                <a href="/users.html" class="nav-item" data-page="users"><span class="nav-icon">👥</span><span>用户管理</span></a>
                ` : ''}
                <div class="nav-section">系统</div>
                <a href="/settings.html" class="nav-item" data-page="settings"><span class="nav-icon">⚙</span><span>系统设置</span></a>
                <a href="/about.html" class="nav-item" data-page="about"><span class="nav-icon">ℹ</span><span>关于系统</span></a>
                <a href="/help.html" class="nav-item" data-page="help"><span class="nav-icon">❔</span><span>帮助文档</span></a>
            </nav>
            <div class="sidebar-pipeline-strip">
                <img src="/assets/pipe.jpg" alt="">
            </div>
            <div class="sidebar-footer">
                <div class="user-info" id="navUserInfo">
                    <div class="user-avatar">${initial}</div>
                    <div style="flex:1;min-width:0;">
                        <div class="user-name">${Utils.escapeHtml(user.username || '游客')} ${writeBadge}</div>
                        <div class="user-role">${roleLabel}</div>
                    </div>
                </div>
                <div class="sidebar-auth-actions">
                    ${isGuest
                        ? '<a href="/index.html" class="btn btn-sm btn-primary" style="width:100%">登录 / 注册</a>'
                        : '<a href="/profile.html" class="btn btn-sm btn-ghost">个人中心</a><button class="btn btn-sm btn-ghost" onclick="Auth.logout()">退出</button>'}
                </div>
            </div>
        `;
    },

    highlightCurrent() {
        const path = window.location.pathname;
        document.querySelectorAll('.nav-item').forEach(item => {
            const href = item.getAttribute('href');
            if (href && path.includes(href.replace('.html', '')) && href !== '/') {
                item.classList.add('active');
            }
        });
    },

    bindEvents() {
        const menuBtn = document.getElementById('menu-toggle');
        const sidebar = document.getElementById('sidebar');
        if (menuBtn && sidebar) {
            menuBtn.addEventListener('click', () => sidebar.classList.toggle('open'));
        }
        document.addEventListener('click', (e) => {
            if (window.innerWidth <= 768 && sidebar && sidebar.classList.contains('open')) {
                if (!sidebar.contains(e.target) && e.target.id !== 'menu-toggle') {
                    sidebar.classList.remove('open');
                }
            }
        });
    }
};
