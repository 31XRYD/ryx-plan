// RYX日月星计划 - 主应用逻辑

let dailyData = [];
let charts = {};

// 工具函数
function fmt(num, decimals = 2) {
    if (num === null || num === undefined || isNaN(num)) return '--';
    return Number(num).toLocaleString('zh-CN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

function pctClass(val) {
    if (!val) return '';
    return val > 0 ? 'up' : val < 0 ? 'down' : '';
}

function pctSign(val) {
    if (!val) return '--';
    return val > 0 ? '+' + fmt(val) : fmt(val);
}

function dateStr(d) {
    if (!d) return '--';
    return d;
}

// 加载数据
async function loadData() {
    try {
        const r = await fetch('data/daily.json');
        dailyData = await r.json();
        document.querySelector('.update-time').textContent = `数据更新至 ${dailyData[dailyData.length - 1]?.date || '未知'}`;
        return dailyData;
    } catch (e) {
        console.error('数据加载失败:', e);
        document.querySelector('.update-time').textContent = '数据加载失败';
        return [];
    }
}

// Tab切换
function switchTab(tab) {
    document.querySelectorAll('.tab-btn').forEach(b => {
        b.className = 'tab-btn';
    });
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));

    const btn = document.querySelector(`[data-tab="${tab}"]`);
    btn.classList.add(`active-${tab}`);

    const view = document.getElementById(`view-${tab}`);
    view.classList.add('active');

    // 销毁旧图表
    Object.values(charts).forEach(c => c.destroy && c.destroy());
    charts = {};

    // 渲染视图
    if (tab === 'sun') renderSun();
    else if (tab === 'moon') renderMoon();
    else if (tab === 'star') renderStar();
}

// ===== 日视图 =====
function renderSun() {
    const latest = dailyData[dailyData.length - 1];
    if (!latest) { document.getElementById('view-sun').innerHTML = '<div class="empty-state">暂无数据</div>'; return; }

    // 摘要
    const summaryEl = document.getElementById('sun-summary');
    summaryEl.textContent = latest.summary || '数据获取中';

    // 指数卡片
    const grid = document.getElementById('sun-indices');
    grid.innerHTML = latest.indices.map(idx => `
        <div class="card index-card">
            <div class="index-name">${idx.name}</div>
            <div class="index-price ${pctClass(idx.change_pct)}">${fmt(idx.close)}</div>
            <div class="index-change ${pctClass(idx.change_pct)}">${pctSign(idx.change_pct)}%</div>
        </div>
    `).join('');

    // 统计
    document.getElementById('stat-turnover').textContent = fmt(latest.turnover_yi) + '亿';
    document.getElementById('stat-turnover').className = 'stat-value' + (latest.turnover_yi > 15000 ? ' up' : '');

    const northVal = latest.north?.north_net_inflow_yi;
    document.getElementById('stat-north').textContent = northVal !== undefined ? fmt(northVal) + '亿' : '--';
    document.getElementById('stat-north').className = 'stat-value ' + pctClass(northVal);

    const marginVal = latest.margin?.rzye_yi;
    document.getElementById('stat-margin').textContent = marginVal ? fmt(marginVal) + '亿' : '--';

    // 指数走势图
    renderIndexTrend();

    // 行业排名
    renderIndustryList();
}

function renderIndexTrend() {
    const ctx = document.getElementById('chart-index-trend');
    const recent = dailyData.slice(-30);
    if (recent.length < 2) return;

    const labels = recent.map(d => d.date.slice(5));
    const indexNames = ['上证指数', '深证成指', '创业板指', '科创50'];
    const colors = ['#e74c3c', '#5b8def', '#f39c12', '#2ecc71'];

    charts.indexTrend = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: indexNames.map((name, i) => ({
                label: name,
                data: recent.map(d => {
                    const idx = d.indices.find(x => x.name === name);
                    return idx ? idx.close : null;
                }),
                borderColor: colors[i],
                backgroundColor: 'transparent',
                borderWidth: 1.5,
                pointRadius: 0,
                tension: 0.3,
            })),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#a09890', font: { size: 11 } } },
            },
            scales: {
                x: { ticks: { color: '#6b6560', font: { size: 10 }, maxTicksLimit: 10 }, grid: { color: 'rgba(255,255,255,0.03)' } },
                y: { ticks: { color: '#6b6560', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.05)' } },
            },
            interaction: { intersect: false, mode: 'index' },
        },
    });
}

function renderIndustryList() {
    const list = document.getElementById('industry-list');
    const latest = dailyData[dailyData.length - 1];
    if (!latest.industry || latest.industry.length === 0) {
        list.innerHTML = '<div class="empty-state">暂无行业数据</div>';
        return;
    }

    const maxPct = Math.max(...latest.industry.map(i => Math.abs(i.change_pct)), 1);
    list.innerHTML = latest.industry.map((item, idx) => {
        const cls = pctClass(item.change_pct);
        const barW = Math.abs(item.change_pct) / maxPct * 100;
        const barColor = item.change_pct > 0 ? 'var(--red)' : 'var(--green)';
        return `
            <div class="industry-item">
                <span class="industry-rank ${idx < 3 ? 'top3' : ''}">${idx + 1}</span>
                <span class="industry-name">${item.name}</span>
                <div class="industry-bar-wrap">
                    <div class="industry-bar" style="width:${barW}%;background:${barColor}"></div>
                </div>
                <span class="industry-pct ${cls}">${pctSign(item.change_pct)}%</span>
            </div>
        `;
    }).join('');
}

// ===== 月视图 =====
function renderMoon() {
    renderWeeklyTrend();
    renderIndustryHeatmap();
}

function renderWeeklyTrend() {
    const ctx = document.getElementById('chart-weekly-trend');
    const recent = dailyData.slice(-60);
    if (recent.length < 5) return;

    // 计算周度数据
    const weeks = [];
    let weekData = [];
    recent.forEach((d, i) => {
        weekData.push(d);
        // 简单按5个交易日一周分组
        if (weekData.length === 5 || i === recent.length - 1) {
            const avgTurnover = weekData.reduce((s, d) => s + (d.turnover_yi || 0), 0) / weekData.length;
            const shClose = weekData[weekData.length - 1].indices.find(x => x.name === '上证指数')?.close || 0;
            const shOpen = weekData[0].indices.find(x => x.name === '上证指数')?.open || 0;
            weeks.push({
                label: weekData[0].date.slice(5),
                turnover: avgTurnover,
                shChange: shOpen > 0 ? ((shClose - shOpen) / shOpen * 100) : 0,
            });
            weekData = [];
        }
    });

    charts.weeklyTrend = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: weeks.map(w => w.label),
            datasets: [
                {
                    label: '周均成交额(亿)',
                    data: weeks.map(w => w.turnover),
                    backgroundColor: 'rgba(201, 169, 110, 0.4)',
                    borderColor: '#c9a96e',
                    borderWidth: 1,
                    borderRadius: 4,
                    yAxisID: 'y',
                },
                {
                    label: '上证周涨跌(%)',
                    data: weeks.map(w => w.shChange),
                    type: 'line',
                    borderColor: '#e74c3c',
                    backgroundColor: 'transparent',
                    borderWidth: 2,
                    pointRadius: 3,
                    tension: 0.3,
                    yAxisID: 'y1',
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { labels: { color: '#a09890', font: { size: 11 } } } },
            scales: {
                x: { ticks: { color: '#6b6560', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.03)' } },
                y: { position: 'left', ticks: { color: '#6b6560', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.05)' }, title: { display: true, text: '成交额(亿)', color: '#6b6560' } },
                y1: { position: 'right', ticks: { color: '#e74c3c', font: { size: 10 }, callback: v => v + '%' }, grid: { display: false }, title: { display: true, text: '涨跌幅(%)', color: '#e74c3c' } },
            },
        },
    });
}

function renderIndustryHeatmap() {
    const container = document.getElementById('industry-heatmap');
    const latest = dailyData[dailyData.length - 1];
    if (!latest.industry || latest.industry.length === 0) {
        container.innerHTML = '<div class="empty-state">暂无行业数据</div>';
        return;
    }

    // 计算颜色
    const maxAbs = Math.max(...latest.industry.map(i => Math.abs(i.change_pct)), 1);
    container.innerHTML = latest.industry.map(item => {
        const ratio = Math.abs(item.change_pct) / maxAbs;
        let bg;
        if (item.change_pct > 0) {
            const intensity = Math.round(30 + ratio * 60);
            bg = `rgba(231, 76, 60, ${intensity / 100})`;
        } else if (item.change_pct < 0) {
            const intensity = Math.round(30 + ratio * 60);
            bg = `rgba(46, 204, 113, ${intensity / 100})`;
        } else {
            bg = 'rgba(255,255,255,0.05)';
        }
        return `
            <div class="heatmap-cell" style="background:${bg}">
                <div class="hm-name">${item.name}</div>
                <div class="hm-pct ${pctClass(item.change_pct)}">${pctSign(item.change_pct)}%</div>
            </div>
        `;
    }).join('');
}

// ===== 星视图 =====
function renderStar() {
    if (dailyData.length < 10) {
        document.getElementById('view-star').innerHTML = '<div class="empty-state">数据不足，需要更多交易日数据</div>';
        return;
    }

    // 季度总结
    const recent = dailyData.slice(-60);
    const first = recent[0];
    const last = recent[recent.length - 1];

    const quarterStats = {};
    recent.forEach(d => {
        const month = d.date.slice(5, 7);
        if (!quarterStats[month]) quarterStats[month] = { days: 0, up: 0, down: 0 };
        quarterStats[month].days++;
        const sh = d.indices.find(i => i.name === '上证指数');
        if (sh) {
            if (sh.change_pct > 0) quarterStats[month].up++;
            else if (sh.change_pct < 0) quarterStats[month].down++;
        }
    });

    const months = Object.keys(quarterStats).sort();
    let quarterText = `<div class="star-card"><div class="star-title">近${recent.length}日市场概览</div><div class="star-text">`;
    quarterText += `<b>期间：</b>${first.date} ~ ${last.date}<br>`;

    // 各指数期间涨跌
    recent[0].indices.forEach((idx, i) => {
        const closeFirst = idx.close;
        const closeLast = last.indices[i]?.close;
        if (closeFirst && closeLast) {
            const chg = ((closeLast - closeFirst) / closeFirst * 100).toFixed(2);
            const cls = pctClass(parseFloat(chg));
            quarterText += `<b>${idx.name}：</b><span class="${cls}">${closeFirst} → ${fmt(closeLast)}（${pctSign(parseFloat(chg))}%）</span><br>`;
        }
    });

    quarterText += '<br><b>月度统计：</b><br>';
    months.forEach(m => {
        const s = quarterStats[m];
        quarterText += `${m}月：${s.days}交易日，涨${s.up}跌${s.down}`;
    });

    quarterText += '</div></div>';
    document.getElementById('star-overview').innerHTML = quarterText;

    // 长期走势图
    renderLongTermChart();
}

function renderLongTermChart() {
    const ctx = document.getElementById('chart-longterm');
    const recent = dailyData.slice(-60);
    if (recent.length < 5) return;

    const labels = recent.map(d => d.date.slice(5));
    const indexNames = ['上证指数', '深证成指', '创业板指', '科创50'];
    const colors = ['#e74c3c', '#5b8def', '#f39c12', '#2ecc71'];

    // 计算累计涨跌幅
    charts.longterm = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: indexNames.map((name, i) => {
                const basePrice = recent[0].indices.find(x => x.name === name)?.close || 1;
                return {
                    label: name,
                    data: recent.map(d => {
                        const idx = d.indices.find(x => x.name === name);
                        return idx ? ((idx.close - basePrice) / basePrice * 100) : 0;
                    }),
                    borderColor: colors[i],
                    backgroundColor: 'transparent',
                    borderWidth: 2,
                    pointRadius: 0,
                    tension: 0.3,
                };
            }),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#a09890', font: { size: 11 } } },
                tooltip: {
                    callbacks: {
                        label: ctx => `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(2)}%`
                    }
                },
            },
            scales: {
                x: { ticks: { color: '#6b6560', font: { size: 10 }, maxTicksLimit: 10 }, grid: { color: 'rgba(255,255,255,0.03)' } },
                y: { ticks: { color: '#6b6560', font: { size: 10 }, callback: v => v + '%' }, grid: { color: 'rgba(255,255,255,0.05)' } },
            },
            interaction: { intersect: false, mode: 'index' },
        },
    });
}

// 初始化
async function init() {
    await loadData();
    switchTab('sun');
}

document.addEventListener('DOMContentLoaded', init);
