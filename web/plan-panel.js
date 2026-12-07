// 约束短路径方案面板：加载内置验收套件（两个相距一格、斜阶梯外边+小孔的
// 墨岛），展示 S1 最优交付路径、下载实际 SVG、场景放宽结论与陷阱证据。
const root = document.getElementById('plan-panel');

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function badge(ok, yes = '合格', no = '不可交稿') {
  const b = el('span', 'plan-badge ' + (ok ? 'ok' : 'bad'), ok ? yes : no);
  return b;
}

function downloadArtifact(artifact) {
  const bytes = Uint8Array.from(atob(artifact.data), c => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: artifact.mime }));
  const a = document.createElement('a');
  a.href = url;
  a.download = artifact.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function pointsText(list) {
  return (list || []).map(p => `(${p[0]},${p[1]})`).join(' ');
}

function renderPlan(ar) {
  const plan = ar.plan;
  const head = el('div', 'plan-head');
  head.append(el('h3', null, '验收交付方案 S1（提交 /api/plan 的同一请求）'));
  head.append(badge(plan.ok, '最优路径合格', '方案不可行'));
  root.append(head);

  const metrics = el('div', 'plan-metrics');
  for (const [k, v] of [
    ['总翻转像素', plan.totalFlips],
    ['成品顶点总数', plan.totalPoints],
    ['与原图同色格', `${plan.sameColor}/${plan.originalColor}`],
  ]) {
    const m = el('div', 'plan-metric');
    m.append(el('strong', null, String(v)), el('span', null, k));
    metrics.append(m);
  }
  root.append(metrics);

  const table = el('table', 'plan-table');
  table.innerHTML = '<thead><tr><th>墨岛</th><th>顶点(上限)</th><th>翻转</th><th>漏墨(黑→白)</th><th>外溢(白→黑)</th><th>删除点（按原序槽位）</th></tr></thead>';
  const tb = el('tbody');
  for (const isl of plan.islands) {
    const tr = el('tr');
    tr.append(
      el('td', null, `#${isl.id} ${isl.label || ''}`),
      el('td', null, `${isl.finalPoints}（${isl.maxVertices}）`),
      el('td', null, String(isl.flips)),
      el('td', null, String(isl.blackLost)),
      el('td', null, String(isl.whiteGained)),
      el('td', 'plan-dels', pointsText((isl.deleted || []).map(d => d.point))),
    );
    tb.append(tr);
  }
  table.append(tb);
  root.append(table);

  const svgWrap = el('div', 'plan-svg-wrap');
  svgWrap.innerHTML = plan.svg || '';
  root.append(svgWrap);

  const actions = el('div', 'plan-actions');
  for (const art of plan.artifacts || []) {
    const btn = el('button', 'plan-btn', `下载 ${art.name}`);
    btn.type = 'button';
    btn.addEventListener('click', () => downloadArtifact(art));
    actions.append(btn);
  }
  root.append(actions);
}

function renderScenarios(ar) {
  root.append(el('h3', null, '限制组与“只去一个上限”放宽结论'));
  const table = el('table', 'plan-table');
  table.innerHTML = '<thead><tr><th>限制组</th><th>结论</th><th>总翻转</th><th>总顶点</th><th>诊断</th></tr></thead>';
  const tb = el('tbody');
  for (const s of ar.scenarios) {
    const tr = el('tr');
    tr.append(el('td', null, s.name), el('td', null), el('td', null, String(s.totalFlips ?? '—')),
      el('td', null, String(s.totalPoints ?? '—')), el('td', 'plan-diagnostic', s.diagnostic || ''));
    tr.children[1].append(badge(s.feasible));
    tb.append(tr);
  }
  table.append(tb);
  root.append(table);
}

function renderTraps(ar) {
  root.append(el('h3', null, '“单点合格、组合越界 / 关闭小孔”陷阱证据'));
  for (const t of ar.traps) {
    const card = el('details', 'plan-trap');
    card.open = true;
    card.append(el('summary', null, `${t.name}　组合合格=${t.comboOk ? '是' : '否'}（组合翻转 ${t.comboFlips}，顶点 ${t.comboPoints}）`));
    const table = el('table', 'plan-table');
    table.innerHTML = '<thead><tr><th>单点删点</th><th>单点翻转</th><th>单点顶点</th><th>单独合格</th><th>原因</th></tr></thead>';
    const tb = el('tbody');
    for (const p of t.points) {
      const tr = el('tr');
      tr.append(el('td', null, pointsText([p.deletion.point])),
        el('td', null, String(p.flips)), el('td', null, String(p.finalPoints)),
        el('td', null, p.soloOk ? '是' : '否'),
        el('td', 'plan-diagnostic', (p.reasons || []).join('；')));
      tb.append(tr);
    }
    table.append(tb);
    const combo = el('p', 'plan-combo', `组合原因：${(t.comboReasons || []).join('；') || '（无硬约束原因；被预算上限拒绝）'}`);
    card.append(table, combo);
    root.append(card);
  }
}

function renderAssertions(ar) {
  const det = el('details', 'plan-assertions');
  det.append(el('summary', null, `确定性验收断言（${ar.assertions.length} 条，全部通过=${ar.ok}）`));
  const pre = el('pre', 'plan-assert-pre', ar.assertions.join('\n'));
  det.append(pre);
  root.append(det);
}

async function bootPlanPanel() {
  if (!root) return;
  root.append(el('p', 'plan-loading', '正在运行约束短路径验收套件…'));
  try {
    const res = await fetch('/api/plan-acceptance');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const ar = await res.json();
    root.replaceChildren();
    renderPlan(ar);
    renderScenarios(ar);
    renderTraps(ar);
    renderAssertions(ar);
  } catch (e) {
    root.replaceChildren();
    root.append(el('p', 'plan-error', `方案面板加载失败：${e.message}（可运行 ./build/workbench -check 查看同一套件）`));
  }
}

bootPlanPanel();
