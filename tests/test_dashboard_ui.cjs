// Run with: node --test tests/test_dashboard_ui.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function loadUI() {
  const html = fs.readFileSync(path.join(__dirname, '../bin/_dashboard_ui.py'), 'utf8');
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const knownIds = new Set([...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]));
  const elements = new Map();
  const drawing = new Proxy({}, { get: (_, key) => key === 'createRadialGradient' ? () => ({ addColorStop() {} }) : () => {} });
  const element = id => {
    if (!knownIds.has(id)) throw new Error('Missing HTML element: ' + id);
    if (!elements.has(id)) elements.set(id, {
      textContent: '', innerHTML: '', value: '', style: {}, hidden: false, classList: { toggle() {}, add() {}, remove() {} },
      clientWidth: 1000, clientHeight: 470, getContext: () => drawing,
      showModal() { this.open = true; }, close() { this.open = false; },
    });
    return elements.get(id);
  };
  const calls = [];
  const context = vm.createContext({
    document: { getElementById: element, querySelectorAll: () => [] }, window: { devicePixelRatio: 1 },
    requestAnimationFrame() {}, console,
    URLSearchParams, setTimeout, clearTimeout,
    fetch: async (url, options) => {
      calls.push({ url, options });
      return { ok: true, json: async () => ({ demo: true, text: 'latest log' }) };
    },
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../bin/_dashboard_ops.js'), 'utf8'), context);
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

test('full render binds every visible panel without missing DOM targets', async () => {
  const ui = loadUI();
  ui.context.fetch = async () => ({ok:true,json:async () => ({items:[],total:0,offset:0,cursor:0})});
  ui.run(`renderAll({state:{stage:'intake'},fleet:{seats:{},instance_list:[]},events:[],trajectory:[],trajectory_total:0,missing_gates:['research_state.json: set topic or seed_paper'],gate_ready:false,gpu:{devices:[]},connections:[]})`);
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(ui.element('nextAction').innerHTML.includes('bị chặn'));
  assert.ok(ui.element('instancesBox').innerHTML.includes('Chưa có instance'));
  assert.ok(ui.element('historyCount').textContent.includes('0 bản ghi'));
  assert.ok(ui.element('artifactCount').textContent.includes('0 tệp'));
});

test('instance viewer distinguishes alive processes from stale or activity-only hooks', () => {
  const ui = loadUI();
  ui.run(`renderInstances({fleet:{instance_list:[
    {agent:'method-theorist',source:'claude',session_id:'a',instance_id:'1',status:'RUNNING',health:'alive'},
    {agent:'method-theorist',source:'claude',session_id:'b',instance_id:'2',status:'RUNNING',health:'stale'},
    {agent:'antigravity',source:'antigravity',session_id:'c',instance_id:'3',status:'RUNNING',health:'activity'}
  ]}})`);
  assert.ok(ui.element('instanceCounts').textContent.includes('3 phiên · 3 instance · 1 có heartbeat'));
  assert.ok(ui.element('instancesBox').innerHTML.includes('Mất heartbeat'));
  assert.ok(ui.element('instancesBox').innerHTML.includes('Có hoạt động gần đây'));
});

test('history next page carries an anchor so new events do not shift old pages', async () => {
  const ui = loadUI();
  const calls = [];
  ui.context.fetch = async url => { calls.push(url); return {ok:true,json:async()=>({items:[],total:120,offset:0,cursor:120})}; };
  await ui.run('loadHistory()');
  ui.run('historyOffset = 25');
  await ui.run('loadHistory()');
  assert.ok(calls[1].includes('offset=25'));
  assert.ok(calls[1].includes('until=120'));
});

test('evidence opens inside dialog as text and media frames are sandboxed', async () => {
  const ui = loadUI();
  ui.context.fetch = async () => ({ok:true,json:async()=>({size:40,text:'<script>unsafe()</script>',has_more:false,next_offset:40})});
  await ui.run(`openEvidence('method/proposal.md')`);
  assert.equal(ui.element('evidenceDialog').open, true);
  assert.equal(ui.element('evidenceText').textContent, '<script>unsafe()</script>');
  ui.context.fetch = async () => ({ok:true,json:async()=>({size:40,media_type:'text/html; charset=utf-8'})});
  await ui.run(`openEvidence('to_human/report.html')`);
  assert.ok(ui.element('evidenceMedia').innerHTML.includes('<iframe sandbox'));
});

test('run details show direction-aware baseline comparison and archived evidence links', async () => {
  const ui = loadUI();
  ui.context.fetch = async () => ({ok:true,json:async()=>({experiment:'h1',metric_key:'loss',metric_value:8,returncode:0,decision:'KEEP',
    seeds:[1,2,3],metrics:{loss_ci95:0.1},log:'experiments/h1/runs/abc/run.log',metrics_file:'experiments/h1/runs/abc/metrics.json',
    comparison:{improvement:2,improvement_pct:20,baseline:{experiment:'baseline',metric_value:10},costs:{params_m:{value:6,baseline:5,ratio:1.2}}}})});
  await ui.run('openRun(2)');
  const details = ui.element('runDetails').innerHTML;
  assert.ok(details.includes('Cải thiện 2'));
  assert.ok(details.includes('3 seed'));
  assert.ok(details.includes('experiments/h1/runs/abc/run.log'));
});

test('operational layout puts blockers before fleet and keeps one optional map', () => {
  const html = fs.readFileSync(path.join(__dirname, '../bin/_dashboard_ui.py'), 'utf8');
  assert.ok(html.indexOf('id="workspace"') < html.indexOf('id="fleet"'));
  assert.ok(!html.includes('id="miniMap"'));
  assert.ok(!html.includes('id="mapInset"'));
  assert.ok(!html.includes('id="whispersList"'));
  assert.ok(html.includes('id="mapDetails"><summary>'));
});
