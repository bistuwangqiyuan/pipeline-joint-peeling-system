const GUEST_USER = { id: 0, username: '游客', role: 'guest', guest: true, has_write_access: false };

const Auth = {
    getToken() {
        return localStorage.getItem(CONFIG.TOKEN_KEY);
    },

    getUser() {
        const data = localStorage.getItem(CONFIG.USER_KEY);
        if (data) {
            try { return JSON.parse(data); } catch (e) { return { ...GUEST_USER }; }
        }
        return { ...GUEST_USER };
    },

    setAuth(token, user) {
        localStorage.setItem(CONFIG.TOKEN_KEY, token);
        localStorage.setItem(CONFIG.USER_KEY, JSON.stringify(user));
    },

    clear() {
        localStorage.removeItem(CONFIG.TOKEN_KEY);
        localStorage.removeItem(CONFIG.USER_KEY);
    },

    /** 已开放游客只读浏览：始终可进入系统 */
    isLoggedIn() {
        return !!this.getToken();
    },

    isGuest() {
        const u = this.getUser();
        return !this.getToken() || (u && u.role === 'guest');
    },

    isAdmin() {
        const user = this.getUser();
        return !!this.getToken() && user && user.role === 'admin';
    },

    /** 是否具备写权限 (管理员或持授权码的授权用户) */
    canWrite() {
        const u = this.getUser();
        return !!this.getToken() && u && (u.role === 'admin' || u.has_write_access === true);
    },

    requireAuth() {
        return true;
    },

    requireAdmin() {
        if (!this.isAdmin()) {
            Utils.showToast('需要管理员权限', 'error');
            return false;
        }
        return true;
    },

    /** 写操作前的统一校验，无权限给出友好提示 */
    requireWrite() {
        if (!this.canWrite()) {
            Utils.showToast('当前为只读身份，请登录授权账号或提交授权码后操作', 'warning');
            return false;
        }
        return true;
    },

    logout() {
        this.clear();
        window.location.href = PAGES.DASHBOARD;
    },

    async login(username, password) {
        const res = await API.post('/auth?action=login', { username, password });
        if (res.token) this.setAuth(res.token, res.user);
        return res;
    },

    async register(data) {
        const res = await API.post('/auth?action=register', data);
        if (res.token) this.setAuth(res.token, res.user);
        return res;
    },

    async fetchMe() {
        try {
            const res = await API.get('/auth?action=me');
            if (res.user) localStorage.setItem(CONFIG.USER_KEY, JSON.stringify(res.user));
            return res.user;
        } catch (e) {
            return null;
        }
    }
};
