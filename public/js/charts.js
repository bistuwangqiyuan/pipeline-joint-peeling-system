const CHART_THEME = {
    color: ['#00d4ff', '#0066ff', '#00ff88', '#ffaa00', '#ff3366',
            '#7c3aed', '#06b6d4', '#10b981', '#f59e0b', '#ef4444',
            '#8b5cf6', '#14b8a6', '#84cc16', '#f97316', '#ec4899',
            '#3b82f6', '#22c55e', '#eab308', '#e11d48', '#6366f1',
            '#0ea5e9', '#34d399', '#fbbf24', '#f43f5e', '#a78bfa',
            '#2dd4bf', '#a3e635', '#fb923c', '#f472b6', '#818cf8'],
    backgroundColor: 'transparent',
    textStyle: { color: '#8892b0', fontFamily: 'Inter, sans-serif' },
    title: { textStyle: { color: '#e0e8ff', fontSize: 14, fontWeight: 600 }, subtextStyle: { color: '#8892b0' } },
    legend: { textStyle: { color: '#8892b0', fontSize: 11 }, pageTextStyle: { color: '#8892b0' },
              pageIconColor: '#00d4ff', pageIconInactiveColor: '#4a5280' },
    tooltip: { backgroundColor: 'rgba(13, 19, 49, 0.95)', borderColor: '#1a2255',
               textStyle: { color: '#e0e8ff', fontSize: 12 },
               extraCssText: 'box-shadow: 0 4px 20px rgba(0,0,0,0.5); border-radius: 8px;' },
    xAxis: { axisLine: { lineStyle: { color: '#1a2255' } }, axisTick: { lineStyle: { color: '#1a2255' } },
             axisLabel: { color: '#8892b0', fontSize: 11 }, splitLine: { lineStyle: { color: 'rgba(26,34,85,0.5)', type: 'dashed' } } },
    yAxis: { axisLine: { lineStyle: { color: '#1a2255' } }, axisTick: { lineStyle: { color: '#1a2255' } },
             axisLabel: { color: '#8892b0', fontSize: 11 }, splitLine: { lineStyle: { color: 'rgba(26,34,85,0.5)', type: 'dashed' } } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '15%', containLabel: true }
};

const Charts = {
    instances: {},

    init(id, option) {
        const dom = document.getElementById(id);
        if (!dom) return null;
        if (this.instances[id]) this.instances[id].dispose();
        const chart = echarts.init(dom, null, { renderer: 'canvas' });
        const baseOpt = {
            backgroundColor: 'transparent', textStyle: CHART_THEME.textStyle,
            tooltip: CHART_THEME.tooltip, grid: CHART_THEME.grid,
            animation: true, animationDuration: 400, animationEasing: 'cubicOut'
        };
        chart.setOption({ ...baseOpt, ...option });
        this.instances[id] = chart;
        window.addEventListener('resize', () => chart.resize());
        return chart;
    },

    update(id, option, notMerge = false) {
        const chart = this.instances[id];
        if (chart) chart.setOption(option, { notMerge });
    },

    get(id) { return this.instances[id]; },

    dispose(id) {
        const chart = this.instances[id];
        if (chart) { chart.dispose(); delete this.instances[id]; }
    },

    resizeAll() { Object.values(this.instances).forEach(c => c.resize()); },

    // 实时剥离力曲线 (x=位移 mm, y=力 N) —— 最多 30 条带
    realtimeForceChart(id, stripCount = 30) {
        const series = [];
        for (let i = 0; i < stripCount; i++) {
            series.push({ name: `条带${i + 1}`, type: 'line', smooth: true, symbol: 'none',
                lineStyle: { width: 1.3 }, data: [], animationDuration: 200, sampling: 'lttb' });
        }
        return this.init(id, {
            color: CHART_THEME.color,
            legend: { show: false },
            xAxis: { type: 'value', ...CHART_THEME.xAxis, name: '剥离位移 / mm',
                     nameTextStyle: { color: '#8892b0' }, min: 0 },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '剥离力 / N',
                     nameTextStyle: { color: '#8892b0' }, min: 0 },
            series,
            dataZoom: [{ type: 'inside', xAxisIndex: 0 }, { type: 'slider', height: 14, bottom: 4,
                        borderColor: '#1a2255', fillerColor: 'rgba(0,212,255,0.12)',
                        handleStyle: { color: '#00d4ff' }, textStyle: { color: '#8892b0' } }]
        });
    },

    forceBarChart(id, labels, values, threshold) {
        return this.init(id, {
            color: CHART_THEME.color,
            tooltip: { ...CHART_THEME.tooltip, trigger: 'axis' },
            xAxis: { type: 'category', data: labels, ...CHART_THEME.xAxis,
                     axisLabel: { ...CHART_THEME.xAxis.axisLabel, rotate: 45 } },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '力 / N' },
            series: [{
                type: 'bar',
                data: values.map((v, i) => ({
                    value: v,
                    itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: (threshold && v < threshold) ? '#ff3366' : CHART_THEME.color[i % CHART_THEME.color.length] },
                        { offset: 1, color: 'rgba(0,0,0,0.3)' }]) }
                })),
                barWidth: '60%',
                markLine: threshold ? { silent: true, symbol: 'none',
                    lineStyle: { color: '#ff3366', type: 'dashed' },
                    data: [{ yAxis: threshold, label: { formatter: `阈值 ${threshold}N`, color: '#ff3366' } }] } : undefined
            }]
        });
    },

    // 双峰幅值直方图
    histogramChart(id, bins, threshold) {
        const data = bins.map(b => ({
            value: b.count,
            x: b.x != null ? b.x : (b.range_min + b.range_max) / 2,
            itemStyle: { color: (b.x != null ? b.x : (b.range_min + b.range_max) / 2) >= threshold ? '#00ff88' : '#ffaa00' }
        }));
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip, trigger: 'axis',
                formatter: p => `剥离力 ≈ ${p[0].data.x.toFixed(0)} N<br/>频数: ${p[0].data.value}` },
            xAxis: { type: 'category', data: data.map(d => d.x.toFixed(0)), ...CHART_THEME.xAxis,
                     name: '剥离力 / N' },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '频数' },
            series: [{
                type: 'bar', data, barWidth: '90%',
                markLine: threshold ? { silent: true, symbol: 'none',
                    lineStyle: { color: '#ff3366', type: 'dashed', width: 1.5 },
                    data: [{ xAxis: data.findIndex(d => d.x >= threshold),
                             label: { formatter: `合格阈值 ${threshold}N`, color: '#ff3366' } }] } : undefined
            }]
        });
    },

    passfailPieChart(id, pass, fail, labels = ['合格', '不合格']) {
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip, trigger: 'item', formatter: '{b}: {c} ({d}%)' },
            legend: { bottom: 0, ...CHART_THEME.legend },
            series: [{
                type: 'pie', radius: ['45%', '72%'], center: ['50%', '46%'], avoidLabelOverlap: true,
                itemStyle: { borderRadius: 6, borderColor: '#0d1331', borderWidth: 2 },
                label: { color: '#e0e8ff', fontSize: 12 },
                data: [
                    { value: pass, name: labels[0], itemStyle: { color: '#00ff88' } },
                    { value: fail, name: labels[1], itemStyle: { color: '#ff3366' } }
                ]
            }]
        });
    },

    // 多条带 力-位移 曲线 (分析页)
    forceVsPositionChart(id, seriesData, threshold) {
        const series = seriesData.map(s => ({
            name: `条带${s.strip_number}`, type: 'line', smooth: true, symbol: 'none',
            lineStyle: { width: 1.2 }, sampling: 'lttb', data: s.points
        }));
        if (threshold) {
            series.push({ name: '阈值', type: 'line', markLine: { silent: true, symbol: 'none',
                lineStyle: { color: '#ff3366', type: 'dashed' },
                data: [{ yAxis: threshold }] }, data: [] });
        }
        return this.init(id, {
            color: CHART_THEME.color,
            tooltip: { ...CHART_THEME.tooltip, trigger: 'axis' },
            legend: { type: 'scroll', bottom: 0, ...CHART_THEME.legend },
            xAxis: { type: 'value', ...CHART_THEME.xAxis, name: '剥离位移 / mm', min: 0 },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '剥离力 / N', min: 0 },
            series,
            dataZoom: [{ type: 'inside' }, { type: 'slider', height: 16, bottom: 26 }]
        });
    },

    // 单条带曲线 (图5-6 复现)
    singleCurveChart(id, position, force, mean, threshold) {
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip, trigger: 'axis' },
            xAxis: { type: 'value', ...CHART_THEME.xAxis, name: '剥离位移 / mm', min: 0 },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '剥离力 / N', min: 0 },
            series: [{
                type: 'line', smooth: true, symbol: 'none', sampling: 'lttb',
                data: position.map((p, i) => [p, force[i]]),
                lineStyle: { width: 1.4, color: '#00d4ff' },
                areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: 'rgba(0,212,255,0.25)' }, { offset: 1, color: 'rgba(0,212,255,0)' }]) },
                markLine: { silent: true, symbol: 'none', data: [
                    mean != null ? { yAxis: mean, lineStyle: { color: '#ffaa00', type: 'dashed' },
                        label: { formatter: `均值 ${mean}N`, color: '#ffaa00' } } : null,
                    threshold != null ? { yAxis: threshold, lineStyle: { color: '#ff3366', type: 'dotted' },
                        label: { formatter: `阈值 ${threshold}N`, color: '#ff3366' } } : null
                ].filter(Boolean) }
            }]
        });
    },

    // 剥离力空间分布热力图 (图5-7 复现)
    heatmapChart(id, matrix, rowStepMm, maxVal = 100) {
        const data = [];
        const nRows = matrix.length;
        const nCols = matrix[0] ? matrix[0].length : 0;
        for (let r = 0; r < nRows; r++) {
            for (let c = 0; c < nCols; c++) {
                data.push([c, r, matrix[r][c]]);
            }
        }
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip,
                formatter: p => `条带 ${p.data[0] + 1}<br/>位移 ≈ ${(p.data[1] * rowStepMm).toFixed(0)} mm<br/>力: ${p.data[2]} N` },
            grid: { left: 50, right: 20, top: 20, bottom: 50 },
            xAxis: { type: 'category', data: Array.from({ length: nCols }, (_, i) => i + 1),
                     name: '条带', ...CHART_THEME.xAxis, splitLine: { show: false } },
            yAxis: { type: 'category', data: Array.from({ length: nRows }, (_, i) => Math.round(i * rowStepMm)),
                     name: '位移/mm', inverse: true, ...CHART_THEME.yAxis, splitLine: { show: false },
                     axisLabel: { ...CHART_THEME.yAxis.axisLabel, interval: Math.floor(nRows / 8) } },
            visualMap: { min: 0, max: maxVal, calculable: true, orient: 'horizontal', left: 'center', bottom: 0,
                inRange: { color: ['#0a1a3a', '#0e3a6b', '#1565c0', '#22d3ee', '#7af0ff', '#eafcff'] },
                textStyle: { color: '#8892b0' } },
            series: [{ type: 'heatmap', data, progressive: 2000, emphasis: { itemStyle: { borderColor: '#fff', borderWidth: 1 } } }]
        });
    },

    // 标定线性拟合散点 (图5-1 复现)
    calibrationChart(id, points, slope, intercept, r2) {
        const scatter = points.map(p => [p.standard_n, p.reading_n]);
        const fit = [[0, intercept], [1000, slope * 1000 + intercept]];
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip, trigger: 'item' },
            xAxis: { type: 'value', ...CHART_THEME.xAxis, name: '标准载荷 / N', min: 0, max: 1000 },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '传感器示值 / N', min: 0 },
            series: [
                { type: 'scatter', data: scatter, symbolSize: 11, itemStyle: { color: '#00d4ff' }, name: '标定点' },
                { type: 'line', data: fit, symbol: 'none', lineStyle: { color: '#ffaa00', width: 1.5 },
                  name: `拟合 R²=${r2}` }
            ],
            legend: { bottom: 0, ...CHART_THEME.legend }
        });
    },

    trendChart(id, labels, avgValues, maxValues) {
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip, trigger: 'axis' },
            legend: { data: ['平均力', '峰值力'], bottom: 0, ...CHART_THEME.legend },
            xAxis: { type: 'category', data: labels, ...CHART_THEME.xAxis,
                     axisLabel: { ...CHART_THEME.xAxis.axisLabel, rotate: 30 } },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '力 / N' },
            series: [
                { name: '平均力', type: 'line', smooth: true, data: avgValues,
                  itemStyle: { color: '#00d4ff' }, areaStyle: { color: 'rgba(0,212,255,0.12)' } },
                { name: '峰值力', type: 'line', smooth: true, data: maxValues, itemStyle: { color: '#ffaa00' } }
            ]
        });
    },

    compareChart(id, labels, values) {
        return this.init(id, {
            tooltip: { ...CHART_THEME.tooltip, trigger: 'axis' },
            xAxis: { type: 'category', data: labels, ...CHART_THEME.xAxis },
            yAxis: { type: 'value', ...CHART_THEME.yAxis, name: '平均剥离力 / N' },
            series: [{ type: 'bar', data: values.map((v, i) => ({ value: v,
                itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: CHART_THEME.color[i % CHART_THEME.color.length] },
                    { offset: 1, color: 'rgba(0,0,0,0.3)' }]), borderRadius: [4, 4, 0, 0] } })), barWidth: '45%' }]
        });
    }
};
