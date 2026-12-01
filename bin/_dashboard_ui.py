"""Self-contained HTML/CSS/SVG/JS frontend for the PequalNp-style Live Research Fleet UI."""

from __future__ import annotations

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CV &amp; Opt Research Lab — Live Agent Fleet</title>
<style>
  :root {
    --bg: #070b11;
    --panel: #0e1520;
    --panel-2: #121c2b;
    --border: #1e293b;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --cyan: #38bdf8;
    --green: #22c55e;
    --amber: #f59e0b;
    --red: #ef4444;
    --purple: #a78bfa;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #0f1e33 0%, var(--bg) 55%);
    color: var(--text);
    font-family: var(--sans);
    line-height: 1.45;
    min-height: 100vh;
    padding: 16px 20px 36px;
  }
  .wrap { max-width: 1460px; margin: 0 auto; }

  /* Top header */
  .topbar {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 18px; margin-bottom: 14px;
  }
  .brand h1 { font-size: 1.15rem; font-weight: 700; letter-spacing: 0.02em; display: flex; align-items: center; gap: 10px; }
  .brand .sub { font-size: 0.85rem; color: var(--muted); margin-top: 2px; }
  .live-pill {
    display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px;
    border-radius: 999px; font-size: 0.75rem; font-weight: 700; font-family: var(--mono);
    background: rgba(34,197,94,0.12); color: var(--green); border: 1px solid rgba(34,197,94,0.35);
  }
  .live-pill.offline { background: rgba(239,68,68,0.12); color: var(--red); border-color: rgba(239,68,68,0.35); }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
  .live-pill:not(.offline) .dot { animation: pulse 1.5s infinite; }
  @keyframes pulse { 0%,100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.35; transform: scale(1.35); } }

  .badges { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .badge {
    font-family: var(--mono); font-size: 0.74rem; padding: 4px 9px; border-radius: 7px;
    background: var(--panel-2); border: 1px solid var(--border); color: var(--muted);
  }
  .badge.ok { color: var(--green); border-color: rgba(34,197,94,0.35); background: rgba(34,197,94,0.08); }
  .badge.warn { color: var(--amber); border-color: rgba(245,158,11,0.35); background: rgba(245,158,11,0.08); }
  .badge.err { color: var(--red); border-color: rgba(239,68,68,0.35); background: rgba(239,68,68,0.08); }
  .badge.info { color: var(--cyan); border-color: rgba(56,189,248,0.35); background: rgba(56,189,248,0.08); }

  .actions { display: flex; flex-wrap: wrap; gap: 6px; }
  button.btn {
    cursor: pointer; font-family: var(--mono); font-size: 0.75rem; font-weight: 600;
    padding: 6px 10px; border-radius: 7px; border: 1px solid var(--border);
    background: var(--panel-2); color: var(--text); transition: 0.15s;
  }
  button.btn:hover { border-color: var(--cyan); color: var(--cyan); }
  button.btn.primary { border-color: rgba(56,189,248,0.45); background: rgba(56,189,248,0.12); color: var(--cyan); }

  /* Pipeline bar */
  .pipeline {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 12px 16px; margin-bottom: 14px;
  }
  .stages { display: grid; grid-template-columns: repeat(9, minmax(85px, 1fr)); gap: 6px; overflow-x: auto; }
  .stage-step {
    text-align: center; padding: 7px 6px; border-radius: 8px; font-family: var(--mono); font-size: 0.73rem;
    border: 1px solid var(--border); background: var(--panel-2); color: var(--muted);
  }
  .stage-step.done { border-color: rgba(34,197,94,0.35); color: var(--green); background: rgba(34,197,94,0.08); }
  .stage-step.active { border-color: var(--cyan); color: #fff; background: rgba(56,189,248,0.18); box-shadow: 0 0 12px rgba(56,189,248,0.2); font-weight: 700; }
  .gates-row { margin-top: 8px; font-size: 0.8rem; color: var(--muted); display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }

  /* KPI Strip */
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-bottom: 14px; }
  .kpi {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 11px 14px;
  }
  .kpi .k-lbl { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
  .kpi .k-val { font-size: 1.45rem; font-weight: 700; font-family: var(--mono); margin-top: 2px; color: var(--cyan); }
  .kpi .k-val.pos { color: var(--green); }

  /* Agent Fleet */
  .section-title {
    font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted);
    margin: 14px 0 8px; display: flex; justify-content: space-between; align-items: center;
  }
  .fleet-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(265px, 1fr)); gap: 10px; margin-bottom: 14px; }
  .seat {
    background: var(--panel); border: 1px solid var(--border); border-radius: 11px; padding: 12px 14px;
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  .seat.RUNNING {
    border-color: rgba(34,197,94,0.75);
    box-shadow: 0 0 18px rgba(34,197,94,0.16);
    background: linear-gradient(160deg, rgba(34,197,94,0.08), var(--panel) 65%);
  }
  .seat.ERROR { border-color: rgba(239,68,68,0.7); background: linear-gradient(160deg, rgba(239,68,68,0.08), var(--panel)); }
  .seat-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .seat-name { font-weight: 700; font-size: 0.94rem; }
  .seat-role { font-size: 0.74rem; color: var(--muted); }
  .seat-status {
    font-family: var(--mono); font-size: 0.68rem; font-weight: 700; padding: 2px 8px; border-radius: 999px;
    background: var(--panel-2); color: var(--muted); border: 1px solid var(--border);
  }
  .seat.RUNNING .seat-status { background: rgba(34,197,94,0.18); color: var(--green); border-color: rgba(34,197,94,0.5); }
  .seat.ERROR .seat-status { background: rgba(239,68,68,0.18); color: var(--red); border-color: rgba(239,68,68,0.5); }
  .seat-meta { font-family: var(--mono); font-size: 0.74rem; color: #cbd5e1; min-height: 36px; word-break: break-word; }
  .seat-foot {
    display: flex; justify-content: space-between; margin-top: 8px; padding-top: 6px;
    border-top: 1px solid rgba(30,41,59,0.7); font-family: var(--mono); font-size: 0.68rem; color: var(--muted);
  }

  /* Main 2-col panels */
  .grid-2 { display: grid; grid-template-columns: 1.15fr 1fr; gap: 12px; margin-bottom: 14px; }
  @media (max-width: 980px) { .grid-2 { grid-template-columns: 1fr; } }
  .panel {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px;
    display: flex; flex-direction: column;
  }
  .panel h2 {
    font-size: 0.88rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted);
    margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center;
  }
  .scroll-box { max-height: 310px; overflow-y: auto; font-family: var(--mono); font-size: 0.76rem; }

  /* Event stream */
  .ev-row {
    display: grid; grid-template-columns: 68px 115px 1fr; gap: 8px; padding: 6px 4px;
    border-bottom: 1px solid rgba(30,41,59,0.55); align-items: start;
  }
  .ev-ts { color: var(--muted); font-size: 0.7rem; }
  .ev-ag { color: var(--cyan); font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ev-msg { color: #cbd5e1; word-break: break-word; }
  .ev-type { color: var(--purple); font-weight: 600; margin-right: 5px; }

  /* Filter tabs */
  .tabs { display: flex; gap: 5px; }
  .tab {
    cursor: pointer; font-family: var(--mono); font-size: 0.68rem; padding: 2px 7px; border-radius: 6px;
    border: 1px solid var(--border); background: var(--panel-2); color: var(--muted);
  }
  .tab.active { color: var(--cyan); border-color: var(--cyan); }

  /* Tree nodes */
  .tree-node {
    padding: 6px 9px; margin-bottom: 5px; border-radius: 7px; background: var(--panel-2);
    border-left: 3px solid var(--muted); display: flex; justify-content: space-between; gap: 8px;
  }
  .tree-node.KEEP, .tree-node.LANDED { border-left-color: var(--green); }
  .tree-node.ACTIVE { border-left-color: var(--cyan); }
  .tree-node.DISCARD, .tree-node.PRUNED, .tree-node.DISCARD_NO_GAIN { border-left-color: var(--red); opacity: 0.82; }

  /* Debate cards */
  .deb-card {
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 9px 11px; margin-bottom: 8px;
  }
  .deb-card pre, .pre-box {
    white-space: pre-wrap; font-family: var(--mono); font-size: 0.75rem; color: #cbd5e1; margin-top: 5px;
  }
  select.log-sel {
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 3px 8px; font-family: var(--mono); font-size: 0.74rem;
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div class="brand">
      <h1>
        <span>CV &amp; Opt Research Lab</span>
        <span id="livePill" class="live-pill"><span class="dot"></span><span id="liveTxt">CONNECTING</span></span>
      </h1>
      <div class="sub" id="topicLine">Topic: (unset)</div>
    </div>
    <div class="badges" id="topBadges"></div>
    <div class="actions">
      <button class="btn primary" onclick="triggerAction('demo_burst')">Demo Burst</button>
      <button class="btn" onclick="triggerAction('outer_eval')">Outer Eval</button>
      <button class="btn" onclick="triggerAction('report_html')">Export HTML</button>
      <button class="btn" onclick="triggerAction('reset_fleet')">Reset Fleet</button>
    </div>
  </div>

  <div class="pipeline">
    <div class="stages" id="stagesBar"></div>
    <div class="gates-row" id="gatesRow"></div>
  </div>

  <div class="kpis" id="kpiRow"></div>

  <div class="section-title">
    <span>Live Agent Fleet (Claude Code Hooks + Codex CLI + GPU Runner)</span>
    <span id="fleetUpdated" style="font-family:var(--mono);font-size:0.72rem;"></span>
  </div>
  <div class="fleet-grid" id="fleetGrid"></div>

  <div class="grid-2">
    <div class="panel">
      <h2><span>Optimization Trajectory</span><span id="trajMeta" style="font-family:var(--mono);font-size:0.72rem;"></span></h2>
      <div id="trajSvg" style="width:100%;min-height:230px;"></div>
    </div>
    <div class="panel">
      <h2><span>Exploration Tree (Accepted vs Dead Ends)</span><span id="treeMeta" style="font-family:var(--mono);font-size:0.72rem;"></span></h2>
      <div class="scroll-box" id="treeBox"></div>
    </div>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h2>
        <span>Live Comms &amp; Tool Stream</span>
        <span class="tabs" id="evTabs">
          <span class="tab active" onclick="setFilter('all', this)">All</span>
          <span class="tab" onclick="setFilter('agent', this)">Agents</span>
          <span class="tab" onclick="setFilter('debate', this)">Debate</span>
          <span class="tab" onclick="setFilter('exp', this)">Exp</span>
        </span>
      </h2>
      <div class="scroll-box" id="eventsBox"></div>
    </div>
    <div class="panel">
      <h2><span>Adversarial Debate &amp; Critic Review</span><span id="debMeta" style="font-family:var(--mono);font-size:0.72rem;"></span></h2>
      <div class="scroll-box" id="debateBox"></div>
    </div>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h2>
        <span>Experiment Run Log Tail</span>
        <select id="logSelect" class="log-sel" onchange="fetchLog()"></select>
      </h2>
      <div class="scroll-box"><pre class="pre-box" id="logBox">(no experiment log selected)</pre></div>
    </div>
    <div class="panel">
      <h2><span>Long-Term Memory (findings.md)</span></h2>
      <div class="scroll-box"><pre class="pre-box" id="findingsBox">(empty)</pre></div>
    </div>
  </div>
</div>

<script>
const STAGES = ["intake","lit_review","gap_analysis","method","critic_gate","baseline","experimenting","paper_writing","done"];
let currentFilter = "all";
let lastSnapshot = null;

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

function setFilter(f, el) {
  currentFilter = f;
  document.querySelectorAll("#evTabs .tab").forEach(t => t.classList.remove("active"));
  if (el) el.classList.add("active");
  if (lastSnapshot) renderEvents(lastSnapshot.events || []);
}

async function triggerAction(name) {
  try {
    const res = await fetch("/api/action", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({action: name})
    });
    const data = await res.json();
    if (data && data.message) console.log("Action:", data.message);
    const snap = await (await fetch("/api/snapshot")).json();
    renderAll(snap);
  } catch (e) { console.error(e); }
}

function renderStages(st, missing, outer) {
  const curIdx = Math.max(0, STAGES.indexOf(st.stage || "intake"));
  document.getElementById("stagesBar").innerHTML = STAGES.map((s, idx) => {
    const cls = idx < curIdx ? "done" : (idx === curIdx ? "active" : "");
    return `<div class="stage-step ${cls}">${idx}. ${esc(s)}</div>`;
  }).join("");
  const gateHtml = (missing && missing.length)
    ? `<span style="color:var(--amber)">Pending gates:</span> ${missing.map(m => `<span class="badge warn">${esc(m)}</span>`).join("")}`
    : `<span class="badge ok">All exit gates satisfied for ${esc(st.stage)}</span>`;
  const outerHtml = outer ? `<span class="badge info">Outer: ${esc(outer.decision)} — ${esc(outer.reason)}</span>` : "";
  document.getElementById("gatesRow").innerHTML = gateHtml + outerHtml;
}

function renderFleet(fleet) {
  const seats = Object.values((fleet && fleet.seats) || {});
  document.getElementById("fleetUpdated").textContent = fleet && fleet.updated_at ? `Updated ${fleet.updated_at}` : "Waiting for hooks...";
  document.getElementById("fleetGrid").innerHTML = seats.map(s => {
    const st = s.status || "IDLE";
    const toolLine = s.tool ? `<div style="color:var(--cyan)">Tool: ${esc(s.tool)}</div>` : "";
    const taskLine = s.task ? `<div>Task: ${esc(s.task)}</div>` : "";
    const detLine = s.detail ? `<div style="color:var(--muted)">${esc(s.detail)}</div>` : `<div style="color:#475569">Standing by</div>`;
    return `
      <div class="seat ${esc(st)}">
        <div class="seat-head">
          <div>
            <div class="seat-name">${esc(s.label || s.id)}</div>
            <div class="seat-role">${esc(s.role || "")}</div>
          </div>
          <span class="seat-status">${esc(st)}</span>
        </div>
        <div class="seat-meta">${toolLine}${taskLine}${detLine}</div>
        <div class="seat-foot">
          <span>events: ${Number(s.event_count || 0)}</span>
          <span>${s.last_seen ? esc(s.last_seen.slice(11,19) + "Z") : "—"}</span>
        </div>
      </div>`;
  }).join("");
}

function renderTrajectory(traj, st) {
  const runs = (traj || []).filter(r => typeof r.metric_value === "number");
  document.getElementById("trajMeta").textContent = `${runs.length} numeric run(s)`;
  const box = document.getElementById("trajSvg");
  if (!runs.length) {
    box.innerHTML = `<div style="color:var(--muted);font-family:var(--mono);font-size:0.8rem;padding:40px 10px;text-align:center">No numeric runs logged in experiments/trajectory.jsonl yet.</div>`;
    return;
  }
  const w = 560, h = 220, padL = 48, padR = 20, padT = 22, padB = 34;
  const vals = runs.map(r => r.metric_value);
  if (typeof st.baseline_value === "number") vals.push(st.baseline_value);
  let minV = Math.min(...vals), maxV = Math.max(...vals);
  if (minV === maxV) { minV -= 1; maxV += 1; }
  const span = maxV - minV;
  minV -= span * 0.1; maxV += span * 0.1;
  const xPos = i => runs.length === 1 ? (padL + (w - padL - padR)/2) : padL + (i / (runs.length - 1)) * (w - padL - padR);
  const yPos = v => padT + (1 - (v - minV) / (maxV - minV)) * (h - padT - padB);

  let lines = "";
  for (let g = 0; g <= 4; g++) {
    const gv = minV + (g / 4) * (maxV - minV);
    const gy = yPos(gv);
    lines += `<line x1="${padL}" y1="${gy}" x2="${w-padR}" y2="${gy}" stroke="#1e293b" stroke-dasharray="3,3"/>`;
    lines += `<text x="${padL-6}" y="${gy+4}" text-anchor="end" fill="#64748b" font-size="10" font-family="monospace">${gv.toFixed(2)}</text>`;
  }
  if (typeof st.baseline_value === "number") {
    const by = yPos(st.baseline_value);
    lines += `<line x1="${padL}" y1="${by}" x2="${w-padR}" y2="${by}" stroke="#f59e0b" stroke-dasharray="5,4" stroke-width="1.3"/>`;
  }
  const poly = runs.map((r, i) => `${xPos(i).toFixed(1)},${yPos(r.metric_value).toFixed(1)}`).join(" ");
  const pts = runs.map((r, i) => {
    const cx = xPos(i), cy = yPos(r.metric_value);
    const c = r.decision === "KEEP" ? "#22c55e" : "#ef4444";
    return `<g><circle cx="${cx}" cy="${cy}" r="5" fill="${c}" stroke="#070b11" stroke-width="1.5"><title>${esc(r.experiment)}: ${r.metric_value} (${esc(r.decision)})</title></circle>` +
           `<text x="${cx}" y="${cy-9}" text-anchor="middle" fill="#cbd5e1" font-size="9.5" font-family="monospace">${esc(r.experiment)}</text></g>`;
  }).join("");
  box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto">${lines}<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="${poly}"/>${pts}</svg>`;
}

function renderTree(tree) {
  const nodes = Object.values((tree && tree.nodes) || {});
  document.getElementById("treeMeta").textContent = `${nodes.length} node(s)`;
  if (!nodes.length) {
    document.getElementById("treeBox").innerHTML = `<div style="color:var(--muted)">No branches in experiments/tree.json yet.</div>`;
    return;
  }
  document.getElementById("treeBox").innerHTML = nodes.map(n => {
    const dec = n.decision || "ACTIVE";
    const mval = (n.metric_value !== null && n.metric_value !== undefined) ? n.metric_value : "n/a";
    return `<div class="tree-node ${esc(dec)}">
      <div>
        <strong>${esc(n.name)}</strong> <span style="color:var(--muted)">&larr; ${esc(n.parent || "root")}</span>
        <div style="color:var(--muted);font-size:0.7rem">${esc(n.git_branch || "-")} | ${esc((n.hypothesis || "").slice(0,70))}</div>
      </div>
      <div style="text-align:right">
        <span class="badge ${dec === 'KEEP' || dec === 'LANDED' ? 'ok' : (dec === 'ACTIVE' ? 'info' : 'err')}">${esc(dec)}</span>
        <div style="font-size:0.72rem;margin-top:3px">${esc(mval)}</div>
      </div>
    </div>`;
  }).join("");
}

function renderEvents(events) {
  const filtered = (events || []).filter(e => {
    if (currentFilter === "all") return true;
    const t = String(e.event_type || "").toLowerCase();
    if (currentFilter === "agent") return t.includes("subagent") || t.includes("tool") || t.includes("session") || t.includes("stop");
    if (currentFilter === "debate") return t.includes("debate") || t.includes("stage");
    if (currentFilter === "exp") return t.includes("experiment") || t.includes("worktree") || t.includes("eval");
    return true;
  });
  if (!filtered.length) {
    document.getElementById("eventsBox").innerHTML = `<div style="color:var(--muted)">No matching events yet. Start Claude Code or click Demo Burst.</div>`;
    return;
  }
  document.getElementById("eventsBox").innerHTML = filtered.map(e => {
    const tm = e.ts ? e.ts.slice(11,19) : "--:--:--";
    const msg = [e.tool ? `[${e.tool}]` : "", e.task || "", e.detail || ""].filter(Boolean).join(" — ");
    return `<div class="ev-row">
      <span class="ev-ts">${esc(tm)}</span>
      <span class="ev-ag">${esc(e.agent)}</span>
      <span class="ev-msg"><span class="ev-type">${esc(e.event_type)}</span>${esc(msg)}</span>
    </div>`;
  }).join("");
}

function renderDebate(deb) {
  const rounds = (deb && deb.rounds) || [];
  document.getElementById("debMeta").textContent = `${rounds.length} debate round(s)`;
  let html = rounds.map(r => `
    <div class="deb-card">
      <div style="display:flex;justify-content:space-between">
        <strong>Round ${esc(r.round)} (${esc(r.target)})</strong>
        <span style="color:var(--muted);font-size:0.72rem">${esc(r.critic_file)}</span>
      </div>
      <pre>${esc(r.critic_preview)}</pre>
      ${r.rebuttal_preview ? `<div style="color:var(--cyan);margin-top:6px;font-size:0.72rem">Rebuttal:</div><pre>${esc(r.rebuttal_preview)}</pre>` : ""}
    </div>`).join("");
  if (deb && deb.latest_review) {
    html += `<div class="deb-card"><strong>Latest Critic Review (method/critic_review.md)</strong><pre>${esc(deb.latest_review)}</pre></div>`;
  }
  document.getElementById("debateBox").innerHTML = html || `<div style="color:var(--muted)">No debate rounds or critic_review.md yet.</div>`;
}

async function fetchLog() {
  const sel = document.getElementById("logSelect");
  const exp = sel.value;
  if (!exp) { document.getElementById("logBox").textContent = "(no experiment runs yet)"; return; }
  try {
    const res = await fetch(`/api/log?exp=${encodeURIComponent(exp)}`);
    const data = await res.json();
    document.getElementById("logBox").textContent = data.text || "(empty log)";
  } catch (e) { console.error(e); }
}

function renderAll(snap) {
  lastSnapshot = snap;
  const st = snap.state || {};
  const git = snap.git || {};
  document.getElementById("topicLine").textContent =
    `Topic: ${st.topic || "(unset)"} | Metric: ${st.target_metric || "(unset)"} (${st.direction || "maximize"})`;

  document.getElementById("topBadges").innerHTML = [
    `<span class="badge info">git: ${esc(git.branch || "no-git")}@${esc(git.head || "-")}</span>`,
    `<span class="badge ${st.eval_locked ? 'ok' : 'warn'}">eval: ${st.eval_locked ? 'LOCKED' : 'unlocked'}</span>`,
    `<span class="badge ${st.gate_decision === 'GO' ? 'ok' : (st.gate_decision === 'NO-GO' ? 'err' : 'warn')}">gate: ${esc(st.gate_decision)}</span>`,
    `<span class="badge ${st.multi_seed_verified ? 'ok' : ''}">multi-seed: ${st.multi_seed_verified ? 'YES' : 'no'}</span>`,
    `<span class="badge ${st.audit_status === 'passed' ? 'ok' : ''}">audit: ${esc(st.audit_status)}</span>`
  ].join("");

  const activeCount = Object.values((snap.fleet && snap.fleet.seats) || {}).filter(s => s.status === "RUNNING").length;
  const traj = snap.trajectory || [];
  const kept = traj.filter(r => r.decision === "KEEP").length;
  const delta = (typeof st.best_value === "number" && typeof st.baseline_value === "number")
    ? `${(st.best_value - st.baseline_value) >= 0 ? "+" : ""}${(st.best_value - st.baseline_value).toFixed(3)}` : "n/a";

  document.getElementById("kpiRow").innerHTML = `
    <div class="kpi"><div class="k-lbl">Active Agents</div><div class="k-val">${activeCount}</div></div>
    <div class="kpi"><div class="k-lbl">Baseline</div><div class="k-val">${st.baseline_value ?? "n/a"}</div></div>
    <div class="kpi"><div class="k-lbl">Best (${esc(st.best_experiment || "-")})</div><div class="k-val pos">${st.best_value ?? "n/a"}</div></div>
    <div class="kpi"><div class="k-lbl">Delta vs Baseline</div><div class="k-val pos">${esc(delta)}</div></div>
    <div class="kpi"><div class="k-lbl">Runs (KEEP / Total)</div><div class="k-val">${kept} / ${traj.length}</div></div>
  `;

  renderStages(st, snap.missing_gates || [], snap.outer_loop);
  renderFleet(snap.fleet);
  renderTrajectory(traj, st);
  renderTree(snap.tree);
  renderEvents(snap.events || []);
  renderDebate(snap.debate);
  document.getElementById("findingsBox").textContent = snap.findings || "(empty)";

  const sel = document.getElementById("logSelect");
  const prev = sel.value;
  const expNames = [...new Set(traj.map(r => r.experiment).filter(Boolean))].reverse();
  sel.innerHTML = expNames.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  if (prev && expNames.includes(prev)) sel.value = prev;
  fetchLog();
}

function connectStream() {
  const pill = document.getElementById("livePill");
  const txt = document.getElementById("liveTxt");
  const es = new EventSource("/api/stream");
  es.onopen = () => { pill.classList.remove("offline"); txt.textContent = "LIVE STREAM"; };
  es.onmessage = (ev) => {
    try { renderAll(JSON.parse(ev.data)); } catch (e) { console.error(e); }
  };
  es.onerror = () => {
    pill.classList.add("offline");
    txt.textContent = "RECONNECTING";
  };
}

fetch("/api/snapshot").then(r => r.json()).then(renderAll).catch(console.error);
connectStream();
</script>
</body>
</html>
"""
