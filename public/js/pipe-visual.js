/**
 * 补口直线剥离示意图.
 * 横向为剥离推进方向 (位移 mm)，纵向排布各条带，剥离前沿随进度推进并发光，
 * 已剥离区按当前剥离力着色 (平台=青蓝，缺陷=橙红)。
 */
const PeelVisual = {
    canvas: null, ctx: null, stripCount: 30,
    forces: [], progress: 0, threshold: 70, glowPhase: 0, animFrame: null,

    init(canvasId, stripCount = 30, threshold = 70) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) return;
        this.ctx = this.canvas.getContext('2d');
        this.stripCount = stripCount;
        this.threshold = threshold;
        this.forces = new Array(stripCount).fill(0);
        this.resize();
        window.addEventListener('resize', () => this.resize());
        this.animate();
    },

    resize() {
        if (!this.canvas) return;
        const c = this.canvas.parentElement;
        this.canvas.width = c.clientWidth || 360;
        this.canvas.height = Math.max(240, c.clientHeight || 260);
        this.draw();
    },

    updateData(latest, progress, stripCount) {
        this.progress = progress || 0;
        if (stripCount && stripCount !== this.stripCount) {
            this.stripCount = stripCount;
            this.forces = new Array(stripCount).fill(0);
        }
        if (latest && latest.length) {
            latest.forEach(d => {
                const idx = d.strip_number - 1;
                if (idx >= 0 && idx < this.stripCount) this.forces[idx] = parseFloat(d.force_n);
            });
        }
    },

    _colorFor(f) {
        if (f <= 0) return 'rgba(74,82,128,0.25)';
        if (f < this.threshold * 0.4) return 'rgba(255,51,102,0.85)';
        if (f < this.threshold) return 'rgba(255,170,0,0.85)';
        const t = Math.min(1, (f - this.threshold) / (100 - this.threshold));
        return `rgba(${Math.round(0 + 0 * t)}, ${Math.round(150 + 62 * t)}, ${Math.round(220 + 35 * t)}, 0.9)`;
    },

    draw() {
        if (!this.ctx) return;
        const ctx = this.ctx, w = this.canvas.width, h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const padL = 38, padR = 16, padT = 16, padB = 26;
        const bandW = w - padL - padR, bandH = h - padT - padB;
        const rows = this.stripCount;
        const rowH = bandH / rows;
        const frontX = padL + bandW * Math.min(1, this.progress / 100);

        // 背板
        ctx.fillStyle = '#0a1028';
        ctx.fillRect(padL, padT, bandW, bandH);

        // 各条带
        for (let i = 0; i < rows; i++) {
            const y = padT + i * rowH;
            // 未剥离区 (基体涂层底色)
            ctx.fillStyle = 'rgba(30,42,82,0.55)';
            ctx.fillRect(padL, y + 0.5, bandW, rowH - 1);
            // 已剥离区
            const f = this.forces[i];
            ctx.fillStyle = this._colorFor(f);
            ctx.fillRect(padL, y + 0.5, frontX - padL, rowH - 1);
        }

        // 网格线
        ctx.strokeStyle = 'rgba(26,34,85,0.6)';
        ctx.lineWidth = 0.5;
        for (let i = 0; i <= rows; i++) {
            const y = padT + i * rowH;
            ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(padL + bandW, y); ctx.stroke();
        }

        // 剥离前沿发光线
        if (this.progress > 0 && this.progress < 100) {
            const glow = 0.5 + 0.5 * Math.sin(this.glowPhase);
            ctx.save();
            ctx.shadowColor = `rgba(0,212,255,${glow})`;
            ctx.shadowBlur = 16;
            ctx.strokeStyle = '#22d3ee';
            ctx.lineWidth = 2.5;
            ctx.beginPath(); ctx.moveTo(frontX, padT); ctx.lineTo(frontX, padT + bandH); ctx.stroke();
            ctx.restore();
        }

        // 边框
        ctx.strokeStyle = '#1a2255';
        ctx.lineWidth = 1;
        ctx.strokeRect(padL, padT, bandW, bandH);

        // 轴标注
        ctx.fillStyle = '#8892b0';
        ctx.font = '10px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('剥离推进方向 →', padL + bandW / 2, h - 8);
        ctx.save();
        ctx.translate(12, padT + bandH / 2); ctx.rotate(-Math.PI / 2);
        ctx.fillText('条带 1 .. ' + rows, 0, 0);
        ctx.restore();

        // 进度文本
        ctx.fillStyle = '#e0e8ff';
        ctx.font = 'bold 12px JetBrains Mono, monospace';
        ctx.textAlign = 'right';
        ctx.fillText(`${this.progress.toFixed(1)}%`, padL + bandW - 4, padT + 14);
    },

    animate() {
        this.glowPhase += 0.08;
        this.draw();
        this.animFrame = requestAnimationFrame(() => this.animate());
    },

    destroy() { if (this.animFrame) cancelAnimationFrame(this.animFrame); }
};

// 兼容旧引用
const PipeVisual = PeelVisual;
