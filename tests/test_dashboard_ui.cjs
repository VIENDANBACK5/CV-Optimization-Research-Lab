// Run with: node --test tests/test_dashboard_ui.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function loadUI() {
  const html = fs.readFileSync(path.join(__dirname, '../bin/_dashboard_ui.py'), 'utf8');
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const elements = new Map();
  const drawing = new Proxy({}, { get: (_, key) => key === 'createRadialGradient' ? () => ({ addColorStop() {} }) : () => {} });
  const element = id => {
    if (!elements.has(id)) elements.set(id, {
      textContent: '', innerHTML: '', value: '', style: {}, hidden: false, classList: { toggle() {}, add() {}, remove() {} },
      clientWidth: 1000, clientHeight: 470, getContext: () => drawing,
    });
    return elements.get(id);
  };
  const calls = [];
  const context = vm.createContext({
    document: { getElementById: element, querySelectorAll: () => [] }, window: { devicePixelRatio: 1 },
    requestAnimationFrame() {}, console,
    fetch: async (url, options) => {
      calls.push({ url, options });
      return { ok: true, json: async () => ({ demo: true, text: 'latest log' }) };
    },
  });
  // Evaluate real UI functions without connecting to a browser/server.
  vm.runInContext(script.slice(0, script.lastIndexOf('\ninitMapInteractions();')), context);
  return { context, element, calls, run: code => vm.runInContext(code, context) };
}

test('escape telemetry text before placing it in HTML attributes', () => {
  const ui = loadUI();
  ui.context.telemetry = `"'><script>`;
  assert.equal(ui.run('esc(telemetry)'), '&quot;&#39;&gt;&lt;script&gt;');
});

test('render nine stages with current gate evidence, without invented percentages', () => {
  const ui = loadUI();
  ui.run(`renderRace({state: {stage: 'baseline'}, gate_ready: false})`);
  const html = ui.element('raceTracks').innerHTML;
  assert.equal((html.match(/class="race-row"/g) || []).length, 9);
  assert.ok(html.includes('6. Tái lập đối chứng'));
  assert.ok(html.includes('Còn điều kiện chưa đạt'));
  assert.ok(!html.includes('65%'));
});

test('completed and extra agents are visible and keyboard-selectable', () => {
  const ui = loadUI();
  ui.run(`renderOrganism({fleet:{seats: Object.fromEntries(Array.from({length:12}, (_, i) => ['agent'+i, {id:'agent'+i,status:'DONE'}]))}})`);
  assert.ok(ui.element('seatLayer').innerHTML.includes('Hoàn tất'));
  assert.ok(ui.element('extraSeats').innerHTML.includes('agent11'));
  assert.ok(ui.element('extraSeats').innerHTML.includes('<button'));
  assert.ok(!ui.element('seatLayer').innerHTML.includes('onclick='));
});

test('leaderboard excludes failed runs and incompatible metrics', () => {
  const ui = loadUI();
  ui.run(`renderLeaderboard([
    {experiment:'valid', metric_value:10, metric_key:'loss',returncode:0,decision:'KEEP'},
    {experiment:'failed_run', metric_value:1,metric_key:'loss',returncode:1},
    {experiment:'other_metric',metric_value:0.9,metric_key:'accuracy',returncode:0}
  ], {target_metric:'loss',direction:'minimize'})`);
  const html = ui.element('leaderboardBox').innerHTML;
  assert.ok(html.includes('valid'));
  assert.ok(!html.includes('failed_run'));
  assert.ok(!html.includes('other_metric'));
});

test('unknown gate readiness never claims all gates passed', () => {
  const ui = loadUI();
  ui.run(`renderDesk({state:{stage:'method'},gate_ready:null,missing_gates:[]})`);
  assert.ok(ui.element('deskBox').innerHTML.includes('Chưa kiểm tra được'));
});

test('advanced stage alone does not verify missing artifacts', () => {
  const ui = loadUI();
  ui.run(`buildMapNodes({state:{stage:'paper_writing'},artifacts:{}})`);
  assert.equal(ui.run(`mapNodes.find(n=>n.label==='method/proposal.md').status`), 'MISSING');
  assert.ok(ui.element('mapList').innerHTML.includes('Chưa có tệp'));
});

test('demo preview and return use GET without mutating actions', async () => {
  const ui = loadUI();
  ui.run(`renderAll = () => {}`);
  await ui.run('toggleDemo()');
  assert.equal(ui.run('demoMode'), true);
  assert.equal(ui.element('demoBanner').hidden, false);
  await ui.run('toggleDemo()');
  assert.equal(ui.run('demoMode'), false);
  assert.ok(ui.calls.every(c => !c.options?.method || c.options.method === 'GET'));
});

test('log errors are visible in the log viewer', async () => {
  const ui = loadUI();
  ui.element('logSelect').value = 'h1';
  ui.context.fetch = async () => ({ ok: false });
  await ui.run('fetchLog()');
  assert.ok(ui.element('logBox').textContent.includes('Không tải được'));
});

test('action failures are visible and successful outer evaluation explains its effect', async () => {
  const ui = loadUI();
  ui.context.fetch = async () => ({ ok: false, json: async () => ({ ok: false, message: 'export failed' }) });
  await ui.run(`triggerAction('report_html')`);
  assert.equal(ui.element('actionStatus').textContent, 'export failed');
  ui.run('refreshSnapshot = async () => {}');
  ui.context.fetch = async () => ({ ok: true, json: async () => ({ ok: true, data: { decision: 'PIVOT' } }) });
  await ui.run(`triggerAction('outer_eval')`);
  assert.ok(ui.element('actionStatus').textContent.includes('Đổi hướng nghiên cứu'));
  assert.ok(ui.element('actionStatus').textContent.includes('chưa chuyển pha'));
});
