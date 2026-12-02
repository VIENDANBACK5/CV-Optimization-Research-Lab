/* Operational dashboard: evidence, instances, diagnostics and paginated history. */
let historyOffset = 0, historyCursor = null, historyRequest = 0, historyTimer = null;
let artifactOffset = 0, artifactRequest = 0, artifactTimer = null;
let panelStamp = null, probeResults = {}, evidenceState = null, evidenceRequest = 0, runRequest = 0;
let previousHistoryKind = "";
const PAGE_SIZE = 25;
const HEALTH_LABELS = { alive: "Tiến trình còn sống", activity: "Có hoạt động gần đây", stale: "Mất heartbeat", unknown: "Chưa xác nhận còn chạy", finished: "Đã kết thúc", idle: "Đang rảnh", error: "Có lỗi" };
function sourceName(id) { return ({claude:"Claude Code",codex:"Codex CLI",antigravity:"Antigravity",harness:"Harness",composer:"Web Composer","chatgpt-web":"ChatGPT Web"})[id] || "Chưa có nguồn"; }
function healthName(id) { return HEALTH_LABELS[id] || "Chưa có heartbeat"; }
function fmt(value, digits = 4) { return typeof value === "number" && Number.isFinite(value) ? Number(value.toPrecision(digits)).toLocaleString("vi-VN", {maximumFractionDigits: 8}) : "chưa có"; }
function comparisonText(comparison) {
  if (!comparison || typeof comparison.improvement !== "number") return "chưa có đối chứng cùng chỉ số";
  const gain = comparison.improvement;
  return `${gain > 0 ? "Cải thiện" : gain < 0 ? "Giảm" : "Ngang đối chứng"}${gain ? " " + fmt(Math.abs(gain)) : ""}${typeof comparison.improvement_pct === "number" ? " (" + fmt(comparison.improvement_pct) + "%)" : ""}`;
}
function evidenceLink(path, label) { return `<button class="evidence-link" data-evidence="${esc(path)}">${esc(label || path)}</button>`; }
function evidenceButtonForRequirement(text) {
  const path = String(text).match(/(?:literature|method|paper|experiments|src)\/[\w./-]+\.(?:md|jsonl|json|tex|bib|py)/)?.[0];
  return path ? evidenceLink(path, "Xem bằng chứng") : evidenceLink("research_state.json", "Xem cấu hình nghiên cứu");
}
async function getJSON(url) {
  const res = await fetch(url);
  const data = await res.json();
  if (!res.ok || data.ok === false) throw new Error(data.message || "Không đọc được dữ liệu.");
  return data;
}

function renderOperations(snap) {
  const st = snap.state || {};
  document.getElementById("stageBrief").textContent = stageName(st.stage);
  const owner = {intake:"Antigravity",lit_review:"Antigravity",gap_analysis:"Claude Code",method:"Claude Code",critic_gate:"Codex CLI",baseline:"Antigravity",experimenting:"Claude Code",paper_writing:"Claude Code"}[st.stage] || "Người dùng";
  const next = st.stage === "done" ? "Đã kết thúc quy trình." : snap.gate_ready === true ? "Đủ bằng chứng để xem xét chuyển pha. Người dùng duyệt tại các điểm kiểm soát." : snap.gate_ready === false ? "Xử lý các điều kiện bị chặn bên dưới trước khi chuyển pha." : "Cần kiểm tra lỗi dữ liệu trước khi chuyển pha.";
  const outer = {DEEPEN:"đào sâu hướng hiện tại",BROADEN:"mở rộng hướng thử nghiệm",PIVOT:"đổi hướng nghiên cứu",CONCLUDE:"kết thúc vòng thử nghiệm"}[snap.outer_loop?.decision];
  document.getElementById("nextAction").innerHTML = `<p><strong>${esc(stageName(st.stage))}</strong> · Công cụ đề xuất: ${esc(owner)}</p><p>${esc(next)}</p>${st.active_hypothesis ? `<p>Giả thuyết: ${esc(st.active_hypothesis)}</p>` : ""}${outer ? `<p>Đề xuất vòng ngoài: ${esc(outer)}.</p>` : ""}`;
  document.getElementById("baselineInfo").textContent = st.baseline_reproduced ? `Đối chứng đang ghi trong trạng thái: ${st.target_metric || "chỉ số"} = ${fmt(st.baseline_value)}. Mỗi lần chạy được so với đối chứng hợp lệ trước nó.` : "Chưa tái lập đối chứng. Chênh lệch chỉ xuất hiện khi có đối chứng cùng chỉ số.";
  renderConnections(snap.connections || []);
  renderGPU(snap.gpu || {});
  renderInstances(snap);
}
function renderConnections(connections) {
  document.getElementById("connectionsBox").innerHTML = connections.map(c => {
    const probe = probeResults[c.source] || {};
    const activity = c.alive ? `${c.alive} tiến trình có heartbeat` : c.last_seen ? `Sự kiện gần nhất: ${relAge(c.last_seen)}` : "Chưa nhận sự kiện";
    const config = c.hook_configured === null ? "Theo dõi qua lệnh harness/wrapper" : c.hook_configured ? "Có cấu hình hook" : "Chưa có cấu hình hook";
    return `<div class="connection-card"><strong>${esc(sourceName(c.source))}</strong><p>${esc(activity)}</p><p>${esc(config)}</p><p>${c.runtime_found ? "Tìm thấy CLI cục bộ" : "Chưa tìm thấy CLI cục bộ"}${probe.runtime_ok === true ? " · CLI phản hồi" : probe.runtime_ok === false ? " · Kiểm tra CLI lỗi" : ""}</p>${probe.version ? `<p>${esc(probe.version)}</p>` : ""}${probe.error ? `<p>${esc(probe.error)}</p>` : ""}</div>`;
  }).join("") || '<p class="section-note">Chưa có thông tin kết nối.</p>';
}
async function probeConnections() {
  if (demoMode) { showNotice("Mô phỏng không kiểm tra công cụ thật."); return; }
  const button = document.getElementById("probeButton");
  button.disabled = true;
  try {
    const data = await getJSON("/api/connections");
    if (demoMode) return;
    probeResults = Object.fromEntries(data.connections.map(c => [c.source, c]));
    renderConnections(data.connections);
    showNotice("Đã kiểm tra CLI, cấu hình hook và lần nhận sự kiện. CLI phản hồi chưa chứng minh tài khoản đã đăng nhập hoặc hook đã hoạt động.");
  } catch (e) { showNotice(e.message, true); }
  finally { button.disabled = false; }
}
function renderGPU(gpu) {
  document.getElementById("gpuUpdated").textContent = gpu.ts ? relAge(gpu.ts) : "";
  const devices = gpu.devices || [];
  document.getElementById("gpuBox").innerHTML = devices.map(g => {
    const ratio = g.memory_total_mib > 0 && typeof g.memory_used_mib === "number" ? Math.min(100, Math.max(0, 100 * g.memory_used_mib / g.memory_total_mib)) : 0;
    return `<div class="gpu-card"><strong>${esc(g.name)} · GPU ${esc(g.index)}</strong><div class="gpu-values"><span>Tải: ${fmt(g.utilization_pct)}%</span><span>VRAM: ${fmt(g.memory_used_mib, 6)} / ${fmt(g.memory_total_mib, 6)} MiB</span><span>${fmt(g.temperature_c)} °C</span></div><div class="usage-bar" aria-hidden="true"><span style="width:${ratio}%"></span></div></div>`;
  }).join("") + `<p class="section-note">${esc(gpu.message || "Chưa có số liệu GPU. Đây là số liệu của máy phục vụ dashboard.")}</p>`;
}
function renderInstances(snap) {
  const all = snap.fleet?.instance_list || [];
  const instances = all.filter(i => !focusedSeat || i.agent === focusedSeat);
  const sessions = new Set(all.map(i => `${i.source}:${i.session_id}`));
  document.getElementById("instanceCounts").textContent = `${sessions.size} phiên · ${all.length} instance · ${all.filter(i => i.health === "alive").length} có heartbeat`;
  document.getElementById("instancesBox").innerHTML = instances.map(i => `<div class="instance-row"><div><strong>${esc(agentName(i.agent))}</strong><small>${esc(sourceName(i.source))} · ${esc(i.task || i.tool || "Chưa có nhiệm vụ")}</small></div><div><span class="chip ${i.health === "alive" ? "checked" : i.health === "error" ? "refuted" : "conjecture"}">${esc(healthName(i.health))}</span><small>${esc(statusName(i.status))} · ${esc(relAge(i.last_seen))}${i.pid ? " · PID " + esc(i.pid) : ""}</small></div><div><small>Phiên: ${esc(i.session_id || "chưa có")}</small><small>Instance: ${esc(i.instance_id || "chưa có")}</small></div><div><button type="button" class="btn" data-inspect-agent="${esc(i.agent)}" data-inspect-key="${esc(i.key || "")}">Soi tiến trình</button></div></div>`).join("") || '<p class="section-note">Chưa có instance phù hợp. Các bản ghi cũ chỉ có vai trò sẽ không được tự gán một tiến trình đang sống.</p>';
}

function scheduleHistory() { clearTimeout(historyTimer); historyTimer = setTimeout(resetHistory, 300); }
function resetHistory() { historyOffset = 0; historyCursor = null; loadHistory(); }
function changeHistoryPage(delta) { historyOffset = Math.max(0, historyOffset + delta * PAGE_SIZE); loadHistory(); }
async function loadHistory(refresh = false) {
  if (refresh) { historyOffset = 0; historyCursor = null; }
  const request = ++historyRequest;
  const kind = document.getElementById("historyKind").value || "events";
  if (kind !== previousHistoryKind) {
    previousHistoryKind = kind;
    const statuses = kind === "runs" ? ["KEEP", "DISCARD", "DISCARD_NO_GAIN"] : ["RUNNING", "ERROR", "DONE", "IDLE"];
    const select = document.getElementById("historyStatus");
    select.innerHTML = '<option value="">Tất cả trạng thái</option>' + statuses.map(s => `<option value="${s}">${esc(statusName(s))}</option>`).join("");
    select.value = "";
  }
  document.getElementById("historySource").disabled = kind === "runs";
  const params = new URLSearchParams({kind, offset:historyOffset, limit:PAGE_SIZE, q:document.getElementById("historyQuery").value, status:document.getElementById("historyStatus").value});
  if (kind === "events") params.set("source", document.getElementById("historySource").value);
  if (historyCursor !== null) params.set("until", historyCursor);
  try {
    const data = demoMode ? {items:kind === "events" ? lastSnap.events || [] : lastSnap.trajectory || [],total:kind === "events" ? (lastSnap.events || []).length : 0,offset:0,cursor:0} : await getJSON("/api/history?" + params);
    if (request !== historyRequest) return;
    historyCursor = data.cursor;
    document.getElementById("historyBox").innerHTML = data.items.map(r => kind === "runs" ? `<div class="history-row"><header><button class="evidence-link" data-run="${r.history_id}">${esc(r.experiment)}</button><span class="chip">${esc(statusName(r.decision))}</span></header><div>${esc(r.metric_key)} = ${fmt(r.metric_value)} · ${esc(comparisonText(r.comparison))}</div><small>${esc(r.ts || "")} · ${esc(r.git_commit || "chưa có commit")}</small></div>` : `<div class="history-row"><header><strong>${esc(agentName(r.agent))} · ${esc(eventName(r.event_type))}</strong><span>${esc(statusName(r.status || "LOG"))}</span></header><div>${esc([r.task, r.detail].filter(Boolean).join(" — ") || r.tool || "Sự kiện")}</div><small>${esc(sourceName(r.source))} · ${esc(r.ts || "")}<br>Phiên ${esc(r.session_id || "chưa có")} · Instance ${esc(r.instance_id || "chưa có")}</small></div>`).join("") || '<p class="section-note">Không có bản ghi phù hợp.</p>';
    document.getElementById("historyCount").textContent = data.total ? `${data.offset + 1}–${Math.min(data.offset + PAGE_SIZE, data.total)} / ${data.total} bản ghi` : "0 bản ghi";
    document.getElementById("historyPrev").disabled = historyOffset === 0;
    document.getElementById("historyNext").disabled = historyOffset + PAGE_SIZE >= data.total;
  } catch (e) { if (request === historyRequest) document.getElementById("historyBox").textContent = e.message; }
}
function scheduleArtifacts() { clearTimeout(artifactTimer); artifactTimer = setTimeout(() => { artifactOffset = 0; loadArtifacts(); }, 300); }
function changeArtifactPage(delta) { artifactOffset = Math.max(0, artifactOffset + delta * 50); loadArtifacts(); }
async function loadArtifacts() {
  const request = ++artifactRequest;
  try {
    const data = demoMode ? {items:[],total:0,offset:0} : await getJSON("/api/artifacts?" + new URLSearchParams({q:document.getElementById("artifactQuery").value,offset:artifactOffset,limit:50}));
    if (request !== artifactRequest) return;
    document.getElementById("artifactList").innerHTML = data.items.map(p => evidenceLink(p)).join("") || '<p class="section-note">Chưa có bằng chứng phù hợp.</p>';
    document.getElementById("artifactCount").textContent = `${data.total} tệp · trang ${Math.floor(artifactOffset / 50) + 1}`;
    document.getElementById("artifactPrev").disabled = artifactOffset === 0;
    document.getElementById("artifactNext").disabled = artifactOffset + 50 >= data.total;
  } catch (e) { if (request === artifactRequest) document.getElementById("artifactList").textContent = e.message; }
}
let composerStamp = null, composerRequestSeq = 0;
function refreshPanelsIfChanged(snap) {
  const stamp = `${demoMode}:${snap.fleet?.updated_at}:${snap.trajectory_total}`;
  const st = snap.state || {};
  const nextComposerStamp = `${demoMode}:${st.project_slug || "default"}:${st.stage}:${st.audit_mode}:${st.state_version ?? ""}`;
  if (nextComposerStamp !== composerStamp) {
    composerStamp = nextComposerStamp;
    loadComposer(true);
  }
  if (stamp === panelStamp) return;
  const changedMode = panelStamp === null || panelStamp.split(":")[0] !== String(demoMode);
  panelStamp = stamp;
  if (changedMode) { artifactOffset = 0; historyOffset = 0; historyCursor = null; loadArtifacts(); }
  if (historyOffset === 0 || changedMode) loadHistory(true);
}

function closeInspector(id) {
  if (id === "evidenceDialog") { evidenceRequest++; evidenceState = null; }
  if (id === "runDialog") runRequest++;
  document.getElementById(id).close();
}
async function openEvidence(path) {
  if (demoMode) { showNotice("Mô phỏng không đọc bằng chứng thật."); return; }
  const dialog = document.getElementById("evidenceDialog");
  document.getElementById("evidenceTitle").textContent = path;
  document.getElementById("evidenceText").textContent = "Đang đọc bằng chứng…";
  document.getElementById("evidenceText").hidden = false;
  document.getElementById("evidenceMedia").innerHTML = "";
  document.getElementById("evidenceMore").hidden = true;
  document.getElementById("evidenceMeta").textContent = "";
  if (!dialog.open) dialog.showModal();
  const request = ++evidenceRequest;
  evidenceState = {path, offset:0, request};
  await loadMoreEvidence(true);
}
async function loadMoreEvidence(first = false) {
  if (!evidenceState) return;
  const state = evidenceState;
  const button = document.getElementById("evidenceMore");
  button.disabled = true;
  try {
    const data = await getJSON("/api/evidence?" + new URLSearchParams({path:state.path,offset:state.offset}));
    if (state.request !== evidenceRequest) return;
    state.offset = data.next_offset || 0;
    document.getElementById("evidenceMeta").textContent = `${fmt(data.size, 8)} byte${data.has_more ? " · còn nội dung chưa đọc" : " · đã đọc hết"}`;
    if (data.media_type) {
      const url = "/api/evidence/raw?" + new URLSearchParams({path:state.path});
      document.getElementById("evidenceText").hidden = true;
      document.getElementById("evidenceMedia").innerHTML = data.media_type.startsWith("image/") ? `<img src="${esc(url)}" alt="${esc(state.path)}">` : `<iframe sandbox title="${esc(state.path)}" src="${esc(url)}"></iframe><p><a class="evidence-link" href="${esc(url)}" target="_blank" rel="noopener">Mở tệp ở tab riêng</a></p>`;
    } else {
      document.getElementById("evidenceText").textContent = first ? data.text : document.getElementById("evidenceText").textContent + data.text;
    }
    button.hidden = !data.has_more;
  } catch (e) { if (state.request === evidenceRequest) document.getElementById("evidenceText").textContent = e.message; }
  finally { button.disabled = false; }
}
async function openRun(id) {
  if (demoMode || id === "") return;
  const request = ++runRequest;
  const dialog = document.getElementById("runDialog");
  document.getElementById("runDetails").textContent = "Đang đọc lần chạy…";
  if (!dialog.open) dialog.showModal();
  try {
    const r = await getJSON("/api/run?" + new URLSearchParams({id}));
    if (request !== runRequest) return;
    document.getElementById("runTitle").textContent = r.experiment;
    const c = r.comparison || {}, m = r.metrics || {};
    const costs = Object.entries(c.costs || {}).map(([key,v]) => `<tr><td>${esc(({params_m:"Tham số (triệu)",flops_g:"FLOPs (tỷ)",epochs:"Epoch",wall_sec:"Thời gian (giây)"})[key] || key)}</td><td>${fmt(v.value)}</td><td>${fmt(v.baseline)}</td><td>${typeof v.ratio === "number" ? fmt(v.ratio) + "×" : "chưa có"}</td></tr>`).join("");
    document.getElementById("runDetails").innerHTML = `<p>${esc(r.hypothesis || "Chưa có giả thuyết")}</p><div class="detail-grid"><div><strong>${esc(r.metric_key)}</strong><p>${fmt(r.metric_value)}${typeof r.metric_std === "number" ? " ± " + fmt(r.metric_std) : ""}</p><small>${esc(statusName(r.decision))} · mã thoát ${esc(r.returncode)}</small></div><div><strong>${esc(comparisonText(c))}</strong><p>${c.baseline ? `Đối chứng: ${esc(c.baseline.experiment)} = ${fmt(c.baseline.metric_value)}` : "Chưa có đối chứng cùng chỉ số trước lần chạy này."}</p></div><div><strong>Kiểm chứng</strong><p>${Array.isArray(r.seeds) ? r.seeds.length : 1} seed · CI 95% (xấp xỉ): ±${fmt(m[(r.metric_key || "") + "_ci95"])}</p><p>${r.fair_budget_required ? "Có yêu cầu kiểm tra ngân sách" : "Chưa ghi nhận yêu cầu kiểm tra ngân sách"}</p></div><div><strong>Truy vết</strong><p>${esc(r.git_commit || "Chưa có commit")}</p><small>${esc(r.git_branch || "")} · ${esc(r.ts || "")}</small></div></div>${costs ? `<table class="cost-table"><thead><tr><th>Chi phí</th><th>Lần chạy</th><th>Đối chứng</th><th>Tỷ lệ</th></tr></thead><tbody>${costs}</tbody></table>` : ""}${r.anomalies?.length ? `<p class="chip refuted">${esc(r.anomalies.join(", "))}</p>` : ""}<div class="artifact-list">${r.log ? evidenceLink(r.log, "Mở nhật ký của lần chạy") : ""}${r.metrics_file ? evidenceLink(r.metrics_file, "Mở metrics của lần chạy") : ""}</div><details style="margin-top:16px;"><summary>Dữ liệu lần chạy</summary><pre class="evidence-text">${esc(JSON.stringify(r, null, 2))}</pre></details>`;
  } catch (e) { if (request === runRequest) document.getElementById("runDetails").textContent = e.message; }
}

let agentInspectorState = { agent: "coordinator", key: "", tab: "all", data: null };
let agentInspectorRequest = 0;

function _diffLinesHtml(text, cls) {
  if (!text) return "";
  const prefix = cls === "diff-del" ? "- " : "+ ";
  return String(text).split("\n").map(line => `<span class="${cls}">${esc(prefix + line)}</span>`).join("");
}

function _patchLinesHtml(patch) {
  return String(patch || "").split("\n").map(line => {
    const cls = line.startsWith("+") && !line.startsWith("+++") ? "diff-add"
      : line.startsWith("-") && !line.startsWith("---") ? "diff-del"
      : line.startsWith("@@") ? "diff-hunk-meta" : "diff-ctx";
    return `<span class="${cls}">${esc(line)}</span>`;
  }).join("");
}

function setAgentTab(tab, el) {
  agentInspectorState.tab = tab || "all";
  document.querySelectorAll("#agentTabs .seg-tab").forEach(btn => btn.classList.remove("active"));
  if (el) el.classList.add("active");
  if (agentInspectorState.data) renderAgentInspector(agentInspectorState.data);
}

async function openAgentInspector(agent, key = "", tab = "all") {
  const target = agent || "coordinator";
  agentInspectorState.agent = target;
  agentInspectorState.key = key || "";
  agentInspectorState.tab = tab || "all";
  document.querySelectorAll("#agentTabs .seg-tab").forEach(btn => btn.classList.toggle("active", btn.dataset?.agentTab === agentInspectorState.tab));
  const dialog = document.getElementById("agentDialog");
  document.getElementById("agentDialogTitle").textContent = `Soi agent · ${agentName(target)}`;
  document.getElementById("agentDialogSub").textContent = key ? `Instance: ${key}` : "Đang tải dữ liệu suy luận, code và giao tiếp…";
  document.getElementById("agentDialogMeta").innerHTML = "";
  document.getElementById("agentDialogBody").innerHTML = '<p class="section-note">Đang đọc transcript, diff công cụ, giao tiếp và log…</p>';
  if (!dialog.open) dialog.showModal();
  await refreshAgentInspector();
}

async function refreshAgentInspector() {
  const request = ++agentInspectorRequest;
  const { agent, key } = agentInspectorState;
  const params = new URLSearchParams({ agent: agent || "coordinator" });
  if (key) params.set("key", key);
  if (typeof demoMode !== "undefined" && demoMode) params.set("demo", "1");
  try {
    const data = await getJSON("/api/agent-inspector?" + params.toString());
    if (request !== agentInspectorRequest) return;
    agentInspectorState.data = data;
    renderAgentInspector(data);
  } catch (e) {
    if (request === agentInspectorRequest) {
      document.getElementById("agentDialogBody").innerHTML = `<p class="chip refuted">${esc(e.message)}</p>`;
    }
  }
}

async function switchInspectorInstance(keyVal) {
  agentInspectorState.key = keyVal || "";
  await refreshAgentInspector();
}

function renderAgentInspector(data) {
  const seat = data.seat || {};
  const instances = data.instances || [];
  const reasoning = data.reasoning || [];
  const diffs = data.diffs || [];
  const gitDiffs = data.git_diffs || [];
  const comms = data.comms || [];
  const tools = data.tools || [];
  const logs = data.logs || [];
  const tab = agentInspectorState.tab || "all";

  document.getElementById("agentDialogTitle").textContent = `Soi agent · ${agentName(data.agent)}`;
  document.getElementById("agentDialogSub").textContent = `${statusName(seat.status || "IDLE")}${seat.model ? " · " + seat.model : ""}${data.transcripts?.length ? " · Transcript: " + data.transcripts.join(", ") : ""}${data.demo ? " · DỮ LIỆU MÔ PHỎNG" : ""}`;

  const sel = document.getElementById("agentInstanceSelect");
  const opts = [`<option value="">Tất cả instance của ${esc(agentName(data.agent))} (${instances.length})</option>`]
    .concat(instances.map(i => `<option value="${esc(i.key || "")}">${esc(sourceName(i.source))} · ${esc((i.session_id || "").slice(0, 12))} (${esc(statusName(i.status))})</option>`));
  sel.innerHTML = opts.join("");
  if (agentInspectorState.key) sel.value = agentInspectorState.key;

  document.getElementById("agentDialogMeta").innerHTML = `
    <div><strong>Trạng thái &amp; Instance</strong><p>${esc(statusName(seat.status || "IDLE"))} · ${instances.length} instance</p><small>${esc(seat.task || "Chưa có nhiệm vụ hiện hành")}</small></div>
    <div><strong>Suy luận &amp; Lệnh công cụ</strong><p>${reasoning.length} lượt suy luận/hội thoại · ${tools.length} lệnh</p><small>${data.transcripts?.length ? "Có đọc transcript JSONL cục bộ" : "Chưa có đường dẫn transcript"}</small></div>
    <div><strong>Chỉnh sửa code &amp; Git diff</strong><p>${diffs.length} bản vá tool · ${gitDiffs.length} tệp git diff</p><small>Hiển thị dòng xóa (-) và thêm (+)</small></div>
    <div><strong>Giao tiếp &amp; Nhật ký CLI</strong><p>${comms.length} trao đổi · ${logs.length} nhật ký</p><small>Bao gồm Coordinator ↔ Subagent &amp; phản biện</small></div>`;

  const sections = [];
  const roleLabel = { thinking: "Suy luận nội bộ", user: "Yêu cầu / Prompt", assistant: "Phản hồi Agent", tool: "Gọi công cụ", system: "Hệ thống" };

  if (tab === "all" || tab === "reasoning") {
    const rCards = reasoning.slice().reverse().map(r => `
      <div class="reasoning-card">
        <div class="reasoning-head">
          <span class="chip ${r.role === "thinking" ? "conjecture" : r.role === "assistant" ? "checked" : "blue"}">${esc(roleLabel[r.role] || r.role || "Suy luận")}</span>
          <small>${esc(r.source || "hook")}${r.tool ? " · " + esc(r.tool) : ""}${r.model ? " · " + esc(r.model) : ""} · ${esc(relAge(r.ts))}</small>
        </div>
        <pre class="reasoning-text">${esc(r.text || "")}</pre>
      </div>`).join("");
    const tCards = tools.slice(0, 12).map(t => `
      <div class="reasoning-card">
        <div class="reasoning-head">
          <span class="chip">${esc(t.tool || "Tool")}</span>
          <small>${esc(t.ev || "")} · ${esc(relAge(t.ts))}</small>
        </div>
        <pre class="reasoning-text">${esc(t.args_preview || t.summary || "")}${t.output_preview ? "\n---\n" + esc(t.output_preview) : ""}${t.error ? "\n[LỖI] " + esc(t.error) : ""}</pre>
      </div>`).join("");
    sections.push(`<section class="inspector-sec"><h3>Suy luận, Hội thoại &amp; Thao tác công cụ</h3>${rCards || '<p class="section-note">Chưa thu được suy luận/hội thoại từ transcript hoặc PreInvocation hook cho phiên này.</p>'}${tCards ? `<details style="margin-top:8px;"${!rCards ? " open" : ""}><summary>Chi tiết lệnh công cụ (${tools.length})</summary>${tCards}</details>` : ""}</section>`);
  }

  if (tab === "all" || tab === "diffs") {
    const dCards = diffs.map(d => `
      <div class="diff-card">
        <div class="diff-file"><strong>${esc(d.file || "(chưa rõ tệp)")}</strong><span>${esc(d.tool || "Edit")} · ${esc(relAge(d.ts))}</span></div>
        ${(d.hunks || []).map(h => `<pre class="diff-pre">${_diffLinesHtml(h.old, "diff-del")}${_diffLinesHtml(h.new, "diff-add")}</pre>`).join("") || '<p class="section-note">Không có nội dung diff chi tiết.</p>'}
      </div>`).join("");
    const gCards = gitDiffs.map(g => `
      <div class="diff-card">
        <div class="diff-file"><strong>${esc(g.file)}</strong><span>git working diff</span></div>
        <pre class="diff-pre">${_patchLinesHtml(g.patch)}</pre>
      </div>`).join("");
    sections.push(`<section class="inspector-sec"><h3>Code đang viết &amp; Chỉnh sửa (Edit / Write / Git Diff)</h3>${dCards || gCards ? dCards + gCards : '<p class="section-note">Chưa ghi nhận chỉnh sửa tệp nào từ agent này.</p>'}</section>`);
  }

  if (tab === "all" || tab === "comms") {
    const cCards = comms.map(c => `
      <div class="comm-card">
        <div class="reasoning-head">
          <span class="chip ${c.direction === "reply" ? "checked" : c.direction === "debate" ? "conjecture" : "blue"}">${esc(agentName(c.from_agent || "coordinator"))} → ${esc(agentName(c.to_agent || "subagent"))}</span>
          <small>${esc(c.tool || c.direction || "")} · ${esc(relAge(c.ts))}</small>
        </div>
        ${c.title ? `<div class="comm-title">${esc(c.title)}</div>` : ""}
        ${c.body ? `<pre class="reasoning-text">${esc(c.body)}</pre>` : ""}
        ${c.file ? `<div style="margin-top:6px;">${evidenceLink(c.file, "Mở toàn văn " + c.file)}</div>` : ""}
      </div>`).join("");
    sections.push(`<section class="inspector-sec"><h3>Giao tiếp giữa các Agent &amp; Bàn giao</h3>${cCards || '<p class="section-note">Chưa có bản ghi điều phối, gửi tin nhắn hoặc phản biện cho agent này.</p>'}</section>`);
  }

  if (tab === "all" || tab === "logs") {
    const lCards = logs.map(l => `
      <div class="diff-card">
        <div class="diff-file"><strong>${esc(l.label)}</strong><span>${esc(l.path)}</span></div>
        <pre class="evidence-text">${esc(l.text || "(trống)")}</pre>
      </div>`).join("");
    sections.push(`<section class="inspector-sec"><h3>Nhật ký tiến trình CLI / Thí nghiệm</h3>${lCards || '<p class="section-note">Chưa có log tiến trình trực tiếp cho instance này.</p>'}</section>`);
  }

  document.getElementById("agentDialogBody").innerHTML = sections.join("");
}

async function postJSON(url, payload) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload || {}),
  });
  const data = await res.json();
  if (!res.ok || data.ok === false) throw new Error(data.message || "Thao tác thất bại.");
  return data;
}

function toggleNewProjectBox() {
  const box = document.getElementById("compNewProjectBox");
  box.hidden = !box.hidden;
}

function renderComposerData(data, syncFields = false) {
  const projects = data.projects || [];
  const state = data.state || {};
  const targets = data.import_targets || [];
  const packet = data.prompt_packet || {};

  const projSel = document.getElementById("compProjectSelect");
  if (projects.length) {
    projSel.innerHTML = projects.map(p => `<option value="${esc(p.slug)}">${esc(p.slug === "default" ? "Mặc định (root)" : "projects/" + p.slug)} · ${esc(stageName(p.stage))} (${esc(p.audit_mode || "strict")})</option>`).join("");
    projSel.value = data.active_slug || "default";
  }

  const tgtSel = document.getElementById("compImportTarget");
  if (targets.length) {
    const prevTgt = tgtSel.value;
    tgtSel.innerHTML = targets.map(t => `<option value="${esc(t.path)}">${esc(t.label)}</option>`).join("");
    tgtSel.value = (!syncFields && prevTgt && targets.some(t => t.path === prevTgt)) ? prevTgt : (data.suggested_import_target || targets[0].path);
  }

  if (syncFields) {
    document.getElementById("compTopic").value = state.topic || "";
    document.getElementById("compSeedPaper").value = state.seed_paper || "";
    document.getElementById("compMetric").value = state.target_metric || "";
    document.getElementById("compDirection").value = state.direction || "maximize";
    document.getElementById("compAudit").value = state.audit_mode || "strict";
    document.getElementById("compHypothesis").value = state.active_hypothesis || "";
  }

  if (typeof packet.prompt === "string") {
    document.getElementById("compPromptOutput").value = packet.prompt;
    const filesTxt = packet.included_files?.length ? ` · Đã gộp: ${packet.included_files.join(", ")}` : "";
    document.getElementById("compPromptMeta").textContent = `Đích: ${packet.target_brain || "chatgpt"} · Vai trò: ${agentName(packet.role || "coordinator")} · ${packet.char_count || packet.prompt.length} ký tự${filesTxt}`;
  }
}

async function loadComposer(syncFields = false) {
  const request = ++composerRequestSeq;
  if (typeof demoMode !== "undefined" && demoMode) {
    renderComposerData({
      active_slug: "demo-preview",
      projects: [{ slug: "demo-preview", stage: "method", audit_mode: "strict" }],
      state: { topic: "Mô phỏng: Adaptive IoU Loss", target_metric: "val_map", direction: "maximize", audit_mode: "strict", active_hypothesis: "Clamp union + tách scale cải thiện AP_S" },
      suggested_import_target: "method/proposal.md",
      import_targets: [{ path: "method/proposal.md", label: "Đề xuất phương pháp (method/proposal.md)" }, { path: "method/critic_review.md", label: "Phản biện (method/critic_review.md)" }],
      prompt_packet: { target_brain: "chatgpt", role: "method-theorist", char_count: 248, included_files: ["findings.md", "literature/references.bib"], prompt: "# NHIỆM VỤ MÔ PHỎNG CHATGPT WEB\n- Chủ đề: Adaptive IoU Loss\n- Chỉ số: val_map (maximize)\n- Hãy kiểm tra gradient bound khi union -> 0 và trả Markdown gắn thẻ [HYPOTHESIS]." },
    }, syncFields);
    return;
  }
  try {
    const brain = document.getElementById("compBrain").value || "chatgpt";
    const reqTxt = document.getElementById("compRequest").value || "";
    const data = await getJSON("/api/composer?" + new URLSearchParams({ brain, request: reqTxt }));
    if (request !== composerRequestSeq) return;
    if (data && (data.projects || data.state || data.prompt_packet)) {
      renderComposerData(data, syncFields);
    }
  } catch (e) { /* panel load failure does not crash main telemetry */ }
}

async function switchComposerProject(slug) {
  if (demoMode) { showNotice("Thoát chế độ mô phỏng trước khi chuyển dự án thật."); return; }
  try {
    const res = await postJSON("/api/composer", { op: "switch_project", slug });
    panelStamp = null;
    composerStamp = null;
    showNotice(res.message);
    await refreshSnapshot();
  } catch (e) { showNotice(e.message, true); }
}

async function createComposerProject() {
  if (demoMode) { showNotice("Thoát chế độ mô phỏng để tạo dự án mới."); return; }
  const slug = document.getElementById("compNewSlug").value.trim();
  const audit_mode = document.getElementById("compNewAudit").value || "strict";
  if (!slug) { showNotice("Nhập tên dự án (slug) trước khi tạo.", true); return; }
  try {
    const res = await postJSON("/api/composer", {
      op: "create_project", slug, audit_mode,
      topic: document.getElementById("compTopic").value.trim(),
      seed_paper: document.getElementById("compSeedPaper").value.trim(),
      target_metric: document.getElementById("compMetric").value.trim(),
      direction: document.getElementById("compDirection").value || "maximize",
    });
    document.getElementById("compNewSlug").value = "";
    document.getElementById("compNewProjectBox").hidden = true;
    panelStamp = null;
    composerStamp = null;
    showNotice(res.message);
    await refreshSnapshot();
  } catch (e) { showNotice(e.message, true); }
}

async function saveComposerBrief() {
  if (demoMode) return;
  try {
    const res = await postJSON("/api/composer", {
      op: "update_brief",
      topic: document.getElementById("compTopic").value,
      seed_paper: document.getElementById("compSeedPaper").value,
      target_metric: document.getElementById("compMetric").value,
      direction: document.getElementById("compDirection").value,
      audit_mode: document.getElementById("compAudit").value,
      active_hypothesis: document.getElementById("compHypothesis").value,
    });
    composerStamp = null;
    showNotice(res.message);
    await packComposerPrompt(false);
    await refreshSnapshot();
  } catch (e) { showNotice(e.message, true); }
}

async function packComposerPrompt(saveHandoff = false) {
  const brain = document.getElementById("compBrain").value || "chatgpt";
  if (demoMode && saveHandoff) { showNotice("Chế độ mô phỏng không ghi .locks/next_prompt.md."); return; }
  if (demoMode) { await loadComposer(false); return; }
  try {
    const res = await postJSON("/api/composer", {
      op: "pack_prompt",
      target_brain: brain,
      user_request: document.getElementById("compRequest").value || "",
      include_artifacts: document.getElementById("compIncludeArtifacts").checked !== false,
      save_to_handoff: Boolean(saveHandoff),
    });
    const packet = res.packet || {};
    document.getElementById("compPromptOutput").value = packet.prompt || "";
    const filesTxt = packet.included_files?.length ? ` · Đã gộp: ${packet.included_files.join(", ")}` : "";
    document.getElementById("compPromptMeta").textContent = `Đích: ${packet.target_brain} · Vai trò: ${agentName(packet.role || "coordinator")} · ${packet.char_count || 0} ký tự${filesTxt}`;
    if (saveHandoff) {
      showNotice("Đã lưu prompt bàn giao vào .locks/next_prompt.md và ghi nhận sự kiện điều phối.");
      await refreshSnapshot();
    }
  } catch (e) { showNotice(e.message, true); }
}

async function copyComposerPrompt() {
  const txt = document.getElementById("compPromptOutput").value || "";
  if (!txt.trim()) { showNotice("Chưa có prompt để sao chép.", true); return; }
  try {
    await navigator.clipboard.writeText(txt);
    showNotice("Đã sao chép Prompt! Bạn có thể dán thẳng sang chatgpt.com hoặc terminal.");
  } catch (e) {
    showNotice("Trình duyệt chặn tự động sao chép — hãy bôi đen trong ô Prompt và nhấn Ctrl+C.", true);
  }
}

async function importComposerResult() {
  if (demoMode) return;
  const target = document.getElementById("compImportTarget").value;
  const mode = document.getElementById("compImportMode").value || "replace";
  const source_label = document.getElementById("compImportSource").value || "chatgpt-web";
  const content = document.getElementById("compImportContent").value || "";
  try {
    const res = await postJSON("/api/composer", { op: "import_result", target, mode, source_label, content });
    const g = res.grounding;
    const rc = res.review_check;
    const gHtml = g
      ? `<p><span class="chip ${g.passed ? "checked" : "conjecture"}">${g.passed ? "check-doc: sạch (0 cảnh báo)" : `check-doc: ${g.flagged_count} dòng cần gắn nguồn`}</span></p>` +
        (g.flagged?.length ? `<ul>${g.flagged.slice(0, 6).map(f => `<li>Dòng ${esc(f.line)}: ${esc(f.reason)}</li>`).join("")}</ul>` : "")
      : "";
    const rcHtml = rc
      ? `<p><span class="chip ${rc.verdict === "GO" ? "checked" : "refuted"}">Kiểm tra cấu trúc phản biện: ${esc(rc.verdict)}</span>${rc.errors?.length ? " — " + esc(rc.errors.join("; ")) : ""}</p>`
      : "";
    const gateHtml = res.gate_ready
      ? `<p><span class="chip checked">Cổng pha ${esc(stageName(res.stage))}: ĐÃ SẴN SÀNG CHUYỂN PHA</span></p>`
      : `<p><strong>Điều kiện còn thiếu ở pha ${esc(stageName(res.stage))}:</strong></p><ul>${(res.missing_gates || []).map(m => `<li>${esc(requirementName(m))}</li>`).join("")}</ul>`;
    document.getElementById("compVerifyBox").innerHTML = `<p><strong>${esc(res.message)}</strong> (${fmt(res.bytes_written, 6)} byte) · ${evidenceLink(res.target, "Mở tệp vừa lưu")}</p>${gHtml}${rcHtml}${gateHtml}`;
    showNotice(res.message);
    composerStamp = null;
    await refreshSnapshot();
  } catch (e) {
    document.getElementById("compVerifyBox").innerHTML = `<p class="chip refuted">${esc(e.message)}</p>`;
    showNotice(e.message, true);
  }
}

async function composerAdvanceStage() {
  if (demoMode) return;
  try {
    const res = await postJSON("/api/composer", { op: "advance_stage" });
    composerStamp = null;
    showNotice(res.message, !res.ok);
    await refreshSnapshot();
  } catch (e) { showNotice(e.message, true); }
}
