/* Operational dashboard: evidence, instances, diagnostics and paginated history. */
let historyOffset = 0, historyCursor = null, historyRequest = 0, historyTimer = null;
let artifactOffset = 0, artifactRequest = 0, artifactTimer = null;
let panelStamp = null, probeResults = {}, evidenceState = null, evidenceRequest = 0, runRequest = 0;
const PAGE_SIZE = 25;
const HEALTH_LABELS = { alive: "Tiến trình còn sống", activity: "Có hoạt động gần đây", stale: "Mất heartbeat", unknown: "Chưa xác nhận còn chạy", finished: "Đã kết thúc", idle: "Đang rảnh", error: "Có lỗi" };
function sourceName(id) { return ({claude:"Claude Code",codex:"Codex CLI",antigravity:"Antigravity",harness:"Harness"})[id] || "Chưa có nguồn"; }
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
  document.getElementById("instancesBox").innerHTML = instances.map(i => `<div class="instance-row"><div><strong>${esc(agentName(i.agent))}</strong><small>${esc(sourceName(i.source))} · ${esc(i.task || i.tool || "Chưa có nhiệm vụ")}</small></div><div><span class="chip ${i.health === "alive" ? "checked" : i.health === "error" ? "refuted" : "conjecture"}">${esc(healthName(i.health))}</span><small>${esc(statusName(i.status))} · ${esc(relAge(i.last_seen))}${i.pid ? " · PID " + esc(i.pid) : ""}</small></div><div><small>Phiên: ${esc(i.session_id || "chưa có")}</small><small>Instance: ${esc(i.instance_id || "chưa có")}</small></div></div>`).join("") || '<p class="section-note">Chưa có instance phù hợp. Các bản ghi cũ chỉ có vai trò sẽ không được tự gán một tiến trình đang sống.</p>';
}

function scheduleHistory() { clearTimeout(historyTimer); historyTimer = setTimeout(resetHistory, 300); }
function resetHistory() { historyOffset = 0; historyCursor = null; loadHistory(); }
function changeHistoryPage(delta) { historyOffset = Math.max(0, historyOffset + delta * PAGE_SIZE); loadHistory(); }
async function loadHistory(refresh = false) {
  if (refresh) { historyOffset = 0; historyCursor = null; }
  const request = ++historyRequest;
  const kind = document.getElementById("historyKind").value || "events";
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
function refreshPanelsIfChanged(snap) {
  const stamp = `${demoMode}:${snap.fleet?.updated_at}:${snap.trajectory_total}`;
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
      document.getElementById("evidenceMedia").innerHTML = data.media_type.startsWith("image/") ? `<img src="${esc(url)}" alt="${esc(state.path)}">` : `<iframe sandbox title="${esc(state.path)}" src="${esc(url)}"></iframe>`;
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
