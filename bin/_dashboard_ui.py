"""PequalNp-authentic editorial + Hub Organism + Golden-Spiral Proof Map UI."""

from __future__ import annotations

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CV = Opt ? — Theo dõi đội agent trực tiếp</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&display=swap" rel="stylesheet">
<style>
  :root {
    --surface: #F6F4EF;
    --raised: #FFFFFF;
    --organism: #FBFAF6;
    --sunk: #ECE8DF;
    --sunk-2: #F1EEE7;
    --ink: #1B1A17;
    --ink-2: #4A463E;
    --muted: #6B665B;
    --meta: #8A857A;
    --faint: #B5AFA2;
    --rule: #E2DED4;
    --rule-soft: #EEEAE2;
    --rule-strong: #D6D1C5;

    --dark-ticker: #171717;
    --dark-race: #0B0E15;
    --dark-map: #07080B;
    --amber: #E0A43A;
    --amber-glow: #F2B84B;
    --live-green: #3D8A5E;
    --live-bright: #3DAA6E;
    --checked-bg: #E6F0E9;
    --checked-ink: #2F6B4F;
    --blue: #2B6FD6;
    --blue-map: #5B9BFF;
    --red: #C2412D;
    --red-bg: #F7E4E0;

    --prog-lit: #9A8F3C;
    --prog-gap: #E0A43A;
    --prog-method: #5F86AA;
    --prog-critic: #C25A44;
    --prog-exp: #4E9A8A;
    --prog-paper: #8B6BB0;

    --serif: 'Newsreader', 'Iowan Old Style', Georgia, serif;
    --sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    --mono: 'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, Consolas, monospace;
    --page: 1240px;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html { scroll-behavior: smooth; }
  section[id], #fleet, #workspace, #race, #map, #logs { scroll-margin-top: 66px; }
  body {
    background: var(--surface);
    color: var(--ink);
    font-family: var(--sans);
    font-size: 15px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }

  .container {
    max-width: calc(var(--page) + 48px);
    margin: 0 auto;
    padding: 0 24px;
  }

  /* Top Header */
  header.site-nav {
    position: sticky; top: 0; z-index: 40;
    background: rgba(246, 244, 239, 0.94);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--rule);
  }
  .nav-inner {
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
    min-height: 54px; padding-top: 8px; padding-bottom: 8px; flex-wrap: wrap;
  }
  .brand-mark {
    font-family: var(--serif); font-style: italic; font-size: 1.3rem; font-weight: 400;
    color: var(--ink); text-decoration: none; letter-spacing: -0.01em;
    display: flex; align-items: center; gap: 10px;
  }
  .nav-links { display: flex; align-items: center; gap: 13px; font-size: 0.82rem; color: var(--ink-2); white-space: nowrap; }
  .nav-links a { color: inherit; text-decoration: none; transition: color 0.15s; }
  .nav-links a:hover { color: var(--ink); }
  .nav-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .action-status { padding: 8px 0; font-size: 0.84rem; color: var(--ink-2); }
  .action-status.error { color: var(--red); }
  .demo-banner { padding: 10px 14px; background: #F4E3BF; border: 1px solid #E0A43A; border-radius: 8px; margin-top: 14px; }
  button:focus-visible, a:focus-visible, input:focus-visible { outline: 2px solid var(--blue); outline-offset: 3px; }
  .btn:disabled { opacity: 0.6; cursor: wait; }
  #seatLayer { display: contents; }

  .btn {
    cursor: pointer; font-family: var(--sans); font-size: 0.8rem; font-weight: 500;
    padding: 6px 12px; border-radius: 6px; border: 1px solid var(--rule-strong);
    background: var(--raised); color: var(--ink); transition: background 0.15s, border-color 0.15s;
  }
  .btn:hover { background: var(--sunk-2); border-color: var(--meta); }
  .btn-dark {
    background: var(--ink); color: #F6F4EF; border-color: var(--ink); font-weight: 600;
  }
  .btn-dark:hover { background: #2F2D28; }

  /* Hero Activity Strip */
  .activity-strip {
    display: flex; align-items: center; justify-content: space-between; gap: 14px;
    padding: 18px 0 12px; flex-wrap: wrap;
  }
  .pill-bar {
    display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap;
    background: var(--raised); border: 1px solid var(--rule); border-radius: 999px;
    padding: 5px 14px; font-size: 0.8rem; color: var(--ink-2);
  }
  .live-dot {
    width: 8px; height: 8px; border-radius: 50%; background: var(--live-bright); display: inline-block;
    box-shadow: 0 0 0 3px rgba(61, 170, 110, 0.22);
    animation: breathe 2.4s ease-in-out infinite;
  }
  .live-dot.offline { background: var(--red); box-shadow: 0 0 0 3px rgba(194, 65, 45, 0.2); animation: none; }
  @keyframes breathe { 0%, 100% { transform: scale(1); opacity: 1; } 50% { transform: scale(1.25); opacity: 0.65; } }
  .divider-v { width: 1px; height: 14px; background: var(--rule); }
  .copy-cmd {
    font-family: var(--mono); font-size: 0.73rem; color: var(--muted); cursor: pointer;
    background: none; border: none; padding: 0;
  }
  .copy-cmd:hover { color: var(--ink); }
  .status-chips { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .chip {
    display: inline-flex; align-items: center; gap: 5px;
    font-family: var(--mono); font-size: 0.72rem; padding: 3px 9px; border-radius: 999px;
    background: var(--sunk-2); border: 1px solid var(--rule); color: var(--ink-2);
  }
  .chip.checked { background: var(--checked-bg); color: var(--checked-ink); border-color: #C4DEC9; }
  .chip.conjecture { background: transparent; border: 1px dashed var(--meta); font-style: italic; color: var(--muted); }
  .chip.refuted { background: var(--red-bg); color: var(--red); border-color: #E7C2BB; }
  .chip.blue { background: rgba(43, 111, 214, 0.08); color: var(--blue); border-color: rgba(43, 111, 214, 0.28); }

  /* Section scaffolding */
  section.band { padding: 48px 0; border-bottom: 1px solid var(--rule); }
  .sec-head {
    display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 12px;
    margin-bottom: 20px;
  }
  .sec-title-wrap { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; }
  h2.sec-title {
    font-family: var(--serif); font-weight: 400; font-size: 2rem; letter-spacing: -0.015em; color: var(--ink);
  }
  .sec-sub { font-family: var(--mono); font-size: 0.75rem; color: var(--muted); display: flex; align-items: center; gap: 6px; }
  .sec-link { font-size: 0.85rem; color: var(--ink); text-decoration: underline; text-underline-offset: 3px; }

  /* LIVE FLEET VIEWER: Hub Organism + Inside the Hub */
  .fleet-split {
    display: grid; grid-template-columns: 1.48fr 0.92fr; gap: 20px; align-items: stretch;
  }
  @media (max-width: 1020px) { .fleet-split { grid-template-columns: 1fr; } }

  .organism-canvas {
    position: relative; min-height: 490px;
    background: var(--organism); border: 1px solid var(--rule); border-radius: 14px;
    overflow: hidden; padding: 18px;
  }
  /* Subtle program wash blobs matching pequalnp organism */
  .wash {
    position: absolute; border-radius: 50%; pointer-events: none; filter: blur(42px); opacity: 0.24;
  }
  .wash-lit { width: 220px; height: 220px; left: 4%; top: 10%; background: var(--prog-gap); }
  .wash-method { width: 240px; height: 220px; right: 8%; top: 8%; background: var(--prog-method); }
  .wash-critic { width: 240px; height: 210px; right: 6%; bottom: 10%; background: var(--prog-critic); }
  .wash-exp { width: 250px; height: 210px; left: 6%; bottom: 8%; background: var(--prog-exp); }

  svg.spokes-svg {
    position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 1;
  }
  .org-swarm {
    position: absolute; inset: 0; pointer-events: none; z-index: 2;
  }
  .swarm-dot {
    position: absolute; width: 6px; height: 6px; border-radius: 50%;
    border: 1.5px solid var(--blue); background: transparent; opacity: 0.72;
    animation: out-breathe 3s ease-in-out infinite;
  }
  .swarm-dot.filled { background: var(--blue); opacity: 0.88; }
  @keyframes out-breathe { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.3); } }

  .org-top-meta {
    position: relative; z-index: 4; display: flex; justify-content: space-between; align-items: center;
    font-family: var(--mono); font-size: 0.72rem; color: var(--muted); margin-bottom: 12px;
  }
  .hard-link-pill { display: inline-flex; align-items: center; gap: 6px; }
  .hard-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--amber); box-shadow: 0 0 0 3px rgba(224,164,58,0.25); }

  /* Hub Spatial Layout (Rings + Central Disc) */
  .org-stage {
    position: relative; z-index: 3; width: 100%; height: 500px;
  }
  .hub-core {
    position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
    display: flex; flex-direction: column; align-items: center; z-index: 6;
  }
  .core-disc {
    width: 68px; height: 68px; border-radius: 50%;
    background: #1B1A17; color: #F6F4EF;
    border: 4px solid #FFFFFF;
    outline: 1px solid var(--rule-strong);
    display: flex; align-items: center; justify-content: center;
    font-family: var(--sans); font-size: 0.63rem; font-weight: 600; text-align: center;
    box-shadow: 0 8px 28px rgba(27, 26, 23, 0.16);
  }
  .core-pill {
    margin-top: 8px; padding: 3px 10px; border-radius: 999px;
    background: var(--raised); border: 1px solid var(--rule);
    font-family: var(--mono); font-size: 0.68rem; color: var(--ink-2); white-space: nowrap;
  }

  .seat-card {
    position: absolute; width: min(162px, 24%); text-align: left; font-family: var(--sans);
    background: var(--raised); border: 1px solid var(--rule); border-radius: 10px;
    padding: 8px 10px; z-index: 5; cursor: pointer;
    transform: translate(-50%, -50%);
    transition: border-color 0.18s, box-shadow 0.18s, transform 0.18s;
  }
  .seat-card:hover { border-color: var(--ink-2); transform: translate(-50%, calc(-50% - 2px)); z-index: 8; }
  .seat-card.selected {
    border-color: var(--ink) !important;
    box-shadow: 0 6px 18px rgba(27, 26, 23, 0.14);
    z-index: 9;
  }
  .seat-card.RUNNING { border-color: var(--live-green); }
  .seat-card.ERROR { border-color: var(--red); background: #FFF9F8; }
  .seat-card.STALE { border-color: var(--amber); background: #FFF9EA; }
  .seat-top { display: flex; align-items: center; gap: 6px; font-family: var(--mono); font-size: 0.74rem; font-weight: 600; color: var(--ink); }
  .prog-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  .seat-prog { font-size: 0.71rem; color: var(--muted); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .seat-state {
    display: block; margin-top: 3px; font-family: var(--mono); font-size: 0.66rem; color: var(--meta);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .seat-card.RUNNING .seat-state { color: var(--live-green); font-weight: 500; }
  .seat-card.ERROR .seat-state { color: var(--red); font-weight: 500; }

  .extra-seats { grid-column: 1 / -1; display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
  .extra-seats .seat-card { position: static; width: 170px; transform: none; }
  .extra-seats .seat-card:hover { transform: translateY(-1px); }

  @media (max-width: 720px) {
    .container { padding-left: 14px; padding-right: 14px; }
    .nav-links { gap: 12px; flex-wrap: wrap; }
    .ticker-meta { display: none; }
    .org-top-meta { flex-wrap: wrap; gap: 8px; }
    .org-stage { height: auto; display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; padding-top: 8px; }
    .hub-core { position: static; transform: none; grid-column: 1 / -1; margin: 6px auto 12px; }
    .seat-card { position: static; width: 100%; transform: none !important; }
    svg.spokes-svg { display: none; }
  }
  @media (max-width: 420px) {
    .org-stage { grid-template-columns: 1fr; }
    .lb-row { grid-template-columns: 22px minmax(0, 1fr) 82px; gap: 6px; }
    .lb-spark { display: none; }
    .lb-name { overflow-wrap: anywhere; }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; scroll-behavior: auto !important; }
  }

  /* Inside the Hub panel */
  .hub-panel {
    background: var(--raised); border: 1px solid var(--rule); border-radius: 14px;
    padding: 18px 20px; display: flex; flex-direction: column;
  }
  .hub-panel-head {
    display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 14px;
  }
  .hub-panel-head h3 { font-family: var(--serif); font-weight: 400; font-size: 1.45rem; white-space: nowrap; }
  .hub-feed { flex: 1; max-height: 375px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; padding-right: 4px; }
  .hub-msg { padding-bottom: 12px; border-bottom: 1px solid var(--rule-soft); }
  .hub-msg:last-child { border-bottom: none; }
  .hub-msg-head { display: flex; justify-content: space-between; font-family: var(--mono); font-size: 0.72rem; color: var(--ink); font-weight: 600; }
  .hub-msg-time { color: var(--meta); font-weight: 400; }
  .hub-quote { margin-top: 5px; font-size: 0.875rem; color: var(--ink-2); line-height: 1.48; }
  .hub-tags { margin-top: 7px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }

  /* Two-col Workspace: Leaderboard & The Desk */
  .workspace-2col { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; }
  @media (max-width: 960px) { .workspace-2col { grid-template-columns: 1fr; } }
  .sub-head {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding-bottom: 10px; border-bottom: 1px solid var(--rule); margin-bottom: 12px;
  }
  .sub-head h3 { font-family: var(--serif); font-weight: 400; font-size: 1.55rem; }
  .seg-tabs {
    display: inline-flex; flex-wrap: wrap; background: var(--sunk-2); border: 1px solid var(--rule); border-radius: 8px; padding: 2px;
  }
  .seg-tab {
    cursor: pointer; border: none; background: transparent; padding: 3px 9px; border-radius: 6px;
    font-size: 0.74rem; color: var(--muted); font-family: var(--sans);
  }
  .seg-tab.active { background: var(--raised); color: var(--ink); font-weight: 600; }

  .lb-row {
    display: grid; grid-template-columns: 28px 1fr 84px 78px; align-items: center; gap: 10px;
    padding: 9px 6px; border-bottom: 1px solid var(--rule-soft); font-size: 0.86rem;
  }
  .lb-rank { font-family: var(--mono); font-size: 0.78rem; color: var(--meta); text-align: right; }
  .lb-name { font-family: var(--mono); font-size: 0.82rem; font-weight: 600; color: var(--ink); }
  .lb-sub { font-size: 0.74rem; color: var(--meta); }
  .lb-spark { display: flex; align-items: flex-end; gap: 2px; height: 18px; }
  .spark-bar { width: 4px; background: var(--blue); border-radius: 1px; opacity: 0.75; }
  .lb-val { font-family: var(--mono); font-weight: 600; text-align: right; color: var(--ink); }

  .desk-list { display: flex; flex-direction: column; gap: 10px; max-height: 410px; overflow-y: auto; }
  .desk-card {
    background: var(--raised); border: 1px solid var(--rule); border-radius: 10px; padding: 12px 14px;
  }
  .desk-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; }
  .desk-chips { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .diff-pill {
    font-family: var(--mono); font-size: 0.68rem; font-weight: 600; padding: 2px 7px; border-radius: 5px;
  }
  .diff-hard { background: #F3D9CF; color: #9A3E22; }
  .diff-solid { background: #F4E3BF; color: #8A5A10; }
  .diff-warmup { background: #E3EFE6; color: #2F6B4F; }
  .desk-title { font-size: 0.9rem; color: var(--ink); font-weight: 500; }
  .desk-foot {
    margin-top: 8px; display: flex; justify-content: space-between;
    font-family: var(--mono); font-size: 0.72rem; color: var(--meta);
  }

  /* Dark Section 1: The Race */
  section.dark-race {
    background: var(--dark-race); color: #F6F4EF; padding: 52px 0; border-bottom: 1px solid #181D27;
  }
  section.dark-race h2.sec-title { color: #F6F4EF; }
  section.dark-race .sec-link { color: #E2DED4; }
  .race-tracks { display: flex; flex-direction: column; gap: 18px; margin-top: 22px; }
  .race-row {
    display: grid; grid-template-columns: 230px 1fr 230px; align-items: center; gap: 18px;
  }
  @media (max-width: 900px) { .race-row { grid-template-columns: 1fr; gap: 6px; } }
  .race-label { font-size: 0.88rem; color: #D6D1C5; }
  .race-chain { display: flex; align-items: center; position: relative; height: 22px; }
  .race-line { position: absolute; left: 6px; right: 20px; top: 50%; height: 1px; background: #2B313E; z-index: 0; }
  .race-line-fill { position: absolute; left: 6px; top: 50%; height: 1.5px; background: #F3E9D2; z-index: 1; }
  .race-dots { position: relative; z-index: 2; width: 100%; display: flex; justify-content: space-between; align-items: center; padding-right: 4px; }
  .rung {
    width: 7px; height: 7px; border-radius: 50%; background: #2B313E; border: 1px dashed #535C6E;
  }
  .rung.checked {
    background: #FFF4D6; border: none; box-shadow: 0 0 8px rgba(243, 233, 210, 0.75);
  }
  .rung.active {
    width: 12px; height: 12px; background: transparent; border: 2px solid var(--amber-glow);
    box-shadow: 0 0 10px rgba(242, 184, 75, 0.65);
  }
  .rung.target {
    width: 13px; height: 13px; background: transparent; border: 1.5px solid #3A4252;
    display: flex; align-items: center; justify-content: center;
  }
  .rung.target::after { content: ""; width: 4px; height: 4px; border-radius: 50%; background: #4B5565; }
  .rung.target.active-front { border-color: var(--amber); }
  .rung.target.active-front::after { background: var(--amber-glow); }
  .rung.target.reached { border-color: #FFF4D6; box-shadow: 0 0 8px rgba(243, 233, 210, 0.55); }
  .rung.target.reached::after { background: #FFF4D6; }
  .race-meta { text-align: right; font-family: var(--mono); font-size: 0.76rem; color: var(--amber); }
  .race-meta.done { color: var(--live-bright); }

  /* Dark Section 2: Living Proof Map */
  section.dark-map {
    background: radial-gradient(75% 75% at 40% 50%, #0D1016 0%, var(--dark-map) 100%);
    color: #F6F4EF; padding: 48px 0 36px; border-bottom: 1px solid #141820;
  }
  .map-header {
    display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 16px;
  }
  .map-headline { font-family: var(--serif); font-size: clamp(24px, 2.7vw, 34px); font-weight: 400; line-height: 1.18; max-width: 680px; }
  .map-search {
    display: flex; align-items: center; gap: 8px; background: rgba(255,255,255,0.04);
    border: 1px solid #262C3A; border-radius: 8px; padding: 7px 12px; min-width: 280px;
  }
  .map-search input {
    background: transparent; border: none; outline: none; color: #F6F4EF; font-family: var(--sans); font-size: 0.84rem; width: 100%;
  }
  .map-stage {
    position: relative; height: 470px; border-radius: 14px; overflow: hidden;
    border: 1px solid #1C222E; background: radial-gradient(70% 70% at 45% 48%, #0E121A 0%, #050608 100%);
  }
  canvas#proofMap { width: 100%; height: 100%; display: block; cursor: grab; }
  canvas#proofMap:active { cursor: grabbing; }
  .map-tooltip {
    position: absolute; pointer-events: none; display: none; z-index: 12;
    background: rgba(14, 18, 26, 0.94); border: 1px solid #30384A; border-radius: 8px;
    padding: 8px 11px; font-family: var(--mono); font-size: 0.74rem; color: #F6F4EF; max-width: 270px;
  }
  .map-legend {
    position: absolute; left: 16px; bottom: 14px; z-index: 10;
    background: rgba(11, 14, 21, 0.84); border: 1px solid #222836; border-radius: 999px;
    padding: 5px 14px; display: flex; flex-wrap: wrap; gap: 14px; font-size: 0.74rem; color: #D6D1C5;
  }
  .leg-item { display: inline-flex; align-items: center; gap: 6px; }
.map-inset canvas { width: 100%; height: 100%; display: block; }
  .map-controls {
    position: absolute; right: 16px; bottom: 14px; z-index: 10; display: flex; flex-direction: column; align-items: flex-end; gap: 5px;
  }
  .map-btn {
    min-width: 34px; height: 32px; padding: 0 8px; border-radius: 7px; border: 1px solid #2B3344;
    background: rgba(17, 21, 30, 0.9); color: #F6F4EF; font-family: var(--mono); font-size: 0.74rem; white-space: nowrap; cursor: pointer;
  }
  .map-btn:hover { border-color: #64748B; }

  /* 3-Number Summary Strip */
  .summary-strip {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; padding: 34px 0; border-bottom: 1px solid var(--rule);
  }
  @media (max-width: 720px) { .summary-strip { grid-template-columns: 1fr; } }
  .sum-num { font-family: var(--serif); font-size: 2.3rem; font-weight: 400; color: var(--ink); }
  .sum-lbl { font-size: 0.85rem; color: var(--muted); }

  /* Logs & Memory Footer Band */
  .pre-card {
    background: var(--raised); border: 1px solid var(--rule); border-radius: 12px; padding: 16px 18px;
  }
  .pre-body {
    max-height: 270px; overflow-y: auto; white-space: pre-wrap;
    font-family: var(--mono); font-size: 0.76rem; color: var(--ink-2); margin-top: 10px;
  }
  select.log-sel {
    background: var(--sunk-2); color: var(--ink); border: 1px solid var(--rule);
    border-radius: 6px; padding: 4px 10px; font-family: var(--mono); font-size: 0.76rem;
  }

  footer.site-foot { padding: 28px 0 40px; font-size: 0.8rem; color: var(--muted); display: flex; justify-content: space-between; flex-wrap: wrap; gap: 12px; }

  .overview { display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;padding:16px 0 24px;border-bottom:1px solid var(--rule); }
  .overview h1 { font-family:var(--serif);font-size:clamp(26px,3vw,38px);font-weight:400;line-height:1.2; }
  .overview-sub { color:var(--muted);margin-top:6px;font-size:0.9rem; }
  .overview-stats { display:flex;gap:18px;flex-wrap:wrap;font-size:0.84rem;color:var(--ink-2); }
  .priority-band { padding-top:24px; }
  .sub-head h2 { font-family:var(--serif);font-weight:400;font-size:1.55rem; }
  .next-action { padding:12px 14px;margin-bottom:14px;background:#F4E3BF;border-left:3px solid var(--amber);border-radius:6px;font-size:0.86rem; }
  .next-action p + p { margin-top:6px; }
  .connections-grid { display:grid;grid-template-columns:1fr 1fr;gap:8px; }
  .connection-card,.gpu-card,.instance-row,.history-row { border:1px solid var(--rule);border-radius:8px;background:var(--raised);padding:12px 14px; }
  .connection-card { font-size:0.8rem;overflow-wrap:anywhere; }
  .connection-card p { margin-top:4px;color:var(--muted); }
  .gpu-card + .gpu-card { margin-top:8px; }
  .gpu-values { display:flex;gap:18px;flex-wrap:wrap;margin-top:8px;font-family:var(--mono);font-size:0.8rem; }
  .usage-bar { background:var(--sunk);height:5px;border-radius:3px;margin-top:8px;overflow:hidden; }
  .usage-bar span { height:100%;background:var(--prog-exp);display:block; }
  .instance-details { margin-top:20px; }
  summary { cursor:pointer; }
  .section-note { margin:10px 0;color:var(--muted);font-size:0.82rem; }
  .instance-list,.history-list { display:flex;flex-direction:column;gap:8px;max-height:520px;overflow:auto; }
  .instance-row { display:grid;grid-template-columns:minmax(150px,1.2fr) 1fr 1fr auto;gap:12px;align-items:center;font-size:0.82rem; }
  .instance-row small { color:var(--muted);display:block;overflow-wrap:anywhere; }
  .history-row { font-size:0.85rem;overflow-wrap:anywhere; }
  .history-row header { display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:5px; }
  .history-filters { display:flex;gap:12px;flex-wrap:wrap;margin:14px 0; }
  .history-filters label { display:flex;flex-direction:column;gap:5px;color:var(--muted);font-size:0.78rem; }
  .history-filters input,.history-filters select { border:1px solid var(--rule-strong);border-radius:6px;padding:8px 10px;background:white;color:var(--ink);font:inherit;min-height:36px;max-width:100%; }
  .search-label { flex:1;min-width:min(240px,100%); }
  .pagination { display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:14px;font-size:0.8rem;color:var(--muted); }
  .artifact-list { display:flex;gap:8px;flex-wrap:wrap; }
  .evidence-link { border:0;background:none;color:var(--blue);font:inherit;text-align:left;text-decoration:underline;text-underline-offset:3px;cursor:pointer;overflow-wrap:anywhere; }
  .artifact-list .evidence-link { padding:8px 10px;border:1px solid var(--rule);border-radius:6px;background:white;font-size:0.82rem; }
  .explore-details > summary { max-width:1240px;margin:0 auto;padding:20px 24px;font-size:1rem; }
  .inspector { width:min(1000px,calc(100vw - 28px));max-height:90vh;margin:auto;border:1px solid var(--rule-strong);border-radius:12px;padding:22px;background:var(--surface);color:var(--ink);overflow:auto; }
  .inspector::backdrop { background:rgba(0,0,0,.45); }
  .inspector-head { display:flex;justify-content:space-between;gap:12px;align-items:center;position:sticky;top:-22px;background:var(--surface);padding:10px 0;z-index:2;border-bottom:1px solid var(--rule); }
  .inspector h2 { font-size:1.25rem;overflow-wrap:anywhere; }
  .evidence-text { white-space:pre-wrap;overflow-wrap:anywhere;font-family:var(--mono);font-size:0.82rem;background:white;padding:16px;border:1px solid var(--rule);border-radius:8px; }
  .inspector iframe { width:100%;height:65vh;border:1px solid var(--rule);background:white; }
  .inspector img { display:block;max-width:100%;height:auto;margin:auto; }
  .detail-grid { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:14px 0; }
  .detail-grid > div { padding:12px;background:white;border:1px solid var(--rule);border-radius:8px;overflow-wrap:anywhere; }
  .cost-table { border-collapse:collapse;width:100%;font-size:0.83rem;margin:16px 0; }
  .cost-table td,.cost-table th { text-align:left;padding:8px;border-bottom:1px solid var(--rule); }
  .inspector-toolbar { display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin:12px 0; }
  .inspector-select-wrap { display:flex;flex-direction:column;gap:4px;font-size:0.76rem;color:var(--muted);min-width:min(260px,100%); }
  .inspector-select-wrap select { border:1px solid var(--rule-strong);border-radius:6px;padding:6px 10px;background:white;color:var(--ink);font:inherit;min-height:34px; }
  .inspector-sec { margin-top:16px; }
  .inspector-sec h3 { font-size:0.95rem;margin-bottom:8px;color:var(--ink);font-family:var(--sans);font-weight:700; }
  .reasoning-card,.diff-card,.comm-card { background:white;border:1px solid var(--rule);border-radius:8px;padding:10px 12px;margin-bottom:8px; }
  .reasoning-head,.diff-file { display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;font-size:0.78rem; }
  .diff-file span,.reasoning-head small { color:var(--muted);font-family:var(--mono);font-size:0.72rem; }
  .reasoning-text { white-space:pre-wrap;overflow-wrap:anywhere;font-family:var(--mono);font-size:0.78rem;line-height:1.45;color:var(--ink);margin:0; }
  .comm-title { font-weight:600;font-size:0.82rem;margin-bottom:4px;color:var(--ink); }
  .diff-pre { white-space:pre-wrap;overflow-wrap:anywhere;font-family:var(--mono);font-size:0.76rem;line-height:1.42;background:var(--surface);border:1px solid var(--rule);border-radius:6px;padding:8px 0;margin:6px 0 0;overflow-x:auto; }
  .diff-pre span { display:block;padding:1px 10px; }
  .diff-del { background:#FEF2F2;color:#991B1B; }
  .diff-add { background:#ECFDF5;color:#166534; }
  .diff-hunk-meta { background:#EFF6FF;color:#1D4ED8;font-weight:600; }
  .diff-ctx { color:var(--ink-2); }
  .composer-head { display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px; }
  .composer-head-actions { display:flex;align-items:center;gap:8px;flex-wrap:wrap; }
  .composer-head-actions select,.composer-create input,.composer-create select { border:1px solid var(--rule-strong);border-radius:6px;padding:6px 10px;background:white;color:var(--ink);font:inherit;min-height:34px; }
  .composer-create { display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;background:var(--raised);border:1px solid var(--rule);border-radius:10px;padding:12px 14px;margin-bottom:14px; }
  .composer-create[hidden] { display:none; }
  .composer-grid { display:grid;grid-template-columns:1fr 1fr;gap:24px; }
  .composer-card { background:var(--raised);border:1px solid var(--rule);border-radius:14px;padding:18px 20px;display:flex;flex-direction:column;gap:10px; }
  .composer-form-row { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px; }
  .composer-field { display:flex;flex-direction:column;gap:4px;font-size:0.78rem;color:var(--muted); }
  .composer-field input,.composer-field select { border:1px solid var(--rule-strong);border-radius:6px;padding:7px 10px;background:white;color:var(--ink);font:inherit;min-height:34px;width:100%; }
  .composer-textarea { border:1px solid var(--rule-strong);border-radius:8px;padding:10px;background:white;color:var(--ink);font-family:var(--mono);font-size:0.78rem;line-height:1.45;width:100%;resize:vertical; }
  .composer-actions { display:flex;gap:8px;flex-wrap:wrap;align-items:center; }
  .composer-verify { background:white;border:1px solid var(--rule);border-radius:8px;padding:10px 12px;font-size:0.82rem; }
  .composer-verify ul { margin:6px 0 0 18px; }
  .lb-row { grid-template-columns:28px minmax(160px,1fr) 110px 160px; }
  @media(max-width:960px) { .composer-grid { grid-template-columns:1fr; } }
  @media(max-width:720px) {
    .connections-grid,.detail-grid,.composer-form-row { grid-template-columns:1fr; }
    .instance-row { grid-template-columns:1fr;gap:5px; }
    .lb-row { grid-template-columns:22px minmax(0,1fr) 110px; }
    .lb-spark { display:none; }
    .lb-name { overflow-wrap:anywhere; }
    .inspector { padding:14px; }
  }

</style>
</head>
<body>

<header class="site-nav">
  <div class="container nav-inner">
    <a href="#" class="brand-mark">
      <span>CV = Opt ?</span>
      <span class="chip" id="navStage">Tiếp nhận</span>
    </a>
    <nav class="nav-links">
      <a href="#workspace">Việc cần làm</a>
      <a href="#composer">Bàn giao</a>
      <a href="#fleet">Đội agent</a>
      <a href="#results">Kết quả</a>
      <a href="#history">Lịch sử</a>
      <a href="#evidence">Bằng chứng</a>


      <a href="#logs">Nhật ký</a>
    </nav>
    <div class="nav-actions">
      <button class="btn" onclick="toggleDemo()" id="demoToggle">Xem mô phỏng</button>
      <button class="btn" data-live-action onclick="triggerAction('outer_eval')">Đánh giá hướng nghiên cứu</button>
      <button class="btn" data-live-action onclick="triggerAction('report_html')">Xuất báo cáo HTML</button>

    </div>
  </div>
</header>


<div class="container">
  <div id="demoBanner" class="demo-banner" hidden>MÔ PHỎNG — dữ liệu minh họa, không ghi vào dự án. Chọn “Về dữ liệu thật” để thoát.</div>
  <div id="actionStatus" class="action-status" role="status" aria-live="polite" hidden></div>
  <div class="activity-strip">
    <div class="pill-bar">
      <span class="live-dot" id="liveDot"></span>
      <span><strong id="activeCountPill">0</strong> instance có heartbeat</span>
      <span class="divider-v"></span>
      <span id="liveStatusLabel">ĐANG KẾT NỐI</span>
      <span class="divider-v"></span>
      <button class="copy-cmd" onclick="copyCmd()" title="Sao chép lệnh khởi chạy Claude Code">Chạy Claude Code: <code>claude</code> &#x2398;</button>
    </div>
    <div class="status-chips" id="topChips"></div>
  </div>


  <div class="overview">
    <div><h1 id="heroTitle">CV &amp; Opt Lab</h1><div id="heroSub" class="overview-sub">Theo dõi nghiên cứu</div></div>
    <div class="overview-stats">
      <span><strong id="statSessions">0</strong> lần chạy</span>
      <span><strong id="statActive">0</strong> vai trò đang có việc</span>
      <span>Tốt nhất <strong id="statBest">chưa có</strong></span>
    </div>
  </div>

  <section class="band priority-band" id="workspace">
    <div class="workspace-2col">
      <div>
        <div class="sub-head"><h2>Việc cần xử lý</h2><span class="chip" id="deskQueueCount"></span></div>
        <div id="nextAction" class="next-action"></div>
        <div class="desk-list" id="deskBox"></div>
      </div>
      <div>
        <div class="sub-head"><h2>Kết nối công cụ</h2><button id="probeButton" class="btn" onclick="probeConnections()">Kiểm tra kết nối</button></div>
        <div id="connectionsBox" class="connections-grid"></div>
        <div class="sub-head" style="margin-top:20px;"><h2>GPU và VRAM</h2><span id="gpuUpdated" class="sec-sub"></span></div>
        <div id="gpuBox"></div>
      </div>
    </div>
  </section>

  <section class="band" id="composer">
    <div class="composer-head">
      <div>
        <h2 style="font-size:1.45rem;">Bàn giao việc &amp; Cầu nối ChatGPT Web</h2>
        <div class="section-note" style="margin:4px 0 0;">Chọn dự án, đóng gói ngữ cảnh cho ChatGPT Web (0 tốn token CLI) hoặc Claude/Codex, rồi nạp &amp; kiểm chứng kết quả ngay tại đây.</div>
      </div>
      <div class="composer-head-actions">
        <select id="compProjectSelect" aria-label="Chọn dự án nghiên cứu" onchange="switchComposerProject(this.value)"></select>
        <button type="button" class="btn" id="compNewProjBtn" onclick="toggleNewProjectBox()">+ Dự án mới</button>
        <button type="button" class="btn" id="compAdvanceBtn" data-live-action onclick="composerAdvanceStage()">Kiểm tra &amp; Chuyển pha</button>
      </div>
    </div>
    <div id="compNewProjectBox" class="composer-create" hidden>
      <label class="composer-field">Tên dự án (slug)
        <input id="compNewSlug" type="text" placeholder="vd: adaptive-iou-v2">
      </label>
      <label class="composer-field">Mức kiểm duyệt
        <select id="compNewAudit"><option value="strict">Nghiêm ngặt (strict)</option><option value="fast">Nhanh (fast)</option></select>
      </label>
      <button type="button" class="btn" id="compCreateProjConfirm" data-live-action onclick="createComposerProject()">Tạo &amp; chuyển dự án</button>
    </div>
    <div class="composer-grid">
      <div class="composer-card">
        <div class="sub-head" style="margin-bottom:4px;"><h3>1. Đề bài &amp; Đóng gói Prompt</h3></div>
        <div class="composer-form-row">
          <label class="composer-field">Chủ đề / Đề bài
            <input id="compTopic" type="text" placeholder="vd: Scale-invariant bounding box loss">
          </label>
          <label class="composer-field">Bài báo gốc (Seed paper)
            <input id="compSeedPaper" type="text" placeholder="vd: arXiv:2305.00001 hoặc tên paper">
          </label>
          <label class="composer-field">Chỉ số mục tiêu (Metric)
            <input id="compMetric" type="text" placeholder="vd: val_map">
          </label>
          <label class="composer-field">Hướng tối ưu &amp; Kiểm duyệt
            <div style="display:flex;gap:6px;">
              <select id="compDirection" aria-label="Hướng tối ưu" style="flex:1;min-width:0;"><option value="maximize">Tối đa (max)</option><option value="minimize">Tối thiểu (min)</option></select>
              <select id="compAudit" aria-label="Mức kiểm duyệt" style="flex:0 0 88px;width:88px;"><option value="strict">strict</option><option value="fast">fast</option></select>
            </div>
          </label>
        </div>
        <label class="composer-field">Giả thuyết đang theo
          <input id="compHypothesis" type="text" placeholder="vd: Clamp mẫu số union + tách scale cải thiện AP_S">
        </label>
        <div class="composer-actions">
          <button type="button" class="btn" id="compSaveBriefBtn" data-live-action onclick="saveComposerBrief()">Lưu đề bài &amp; cấu hình</button>
        </div>
        <label class="composer-field">Yêu cầu / Lệnh gửi thêm cho Brain
          <textarea id="compRequest" class="composer-textarea" rows="3" placeholder="Gõ yêu cầu chi tiết: chứng minh bất đẳng thức, tìm gap, thiết kế ablation..."></textarea>
        </label>
        <div class="composer-form-row">
          <label class="composer-field">Đích đóng gói
            <select id="compBrain" onchange="packComposerPrompt(false)">
              <option value="chatgpt">ChatGPT Web (0 token CLI)</option>
              <option value="claude">Claude Code</option>
              <option value="codex">Codex CLI</option>
              <option value="antigravity">Antigravity Scout</option>
            </select>
          </label>
          <label class="composer-field" style="justify-content:flex-end;">
            <span style="display:flex;align-items:center;gap:6px;color:var(--ink);"><input id="compIncludeArtifacts" type="checkbox" checked> Kèm ngữ cảnh tệp dự án &amp; BibTeX</span>
          </label>
        </div>
        <div class="composer-actions">
          <button type="button" class="btn" id="compPackBtn" onclick="packComposerPrompt(false)">Đóng gói Prompt</button>
          <button type="button" class="btn" id="compCopyBtn" onclick="copyComposerPrompt()">Sao chép Prompt</button>
          <button type="button" class="btn" id="compSendHandoffBtn" data-live-action onclick="packComposerPrompt(true)">Lưu bàn giao (.locks/next_prompt.md)</button>
        </div>
        <div id="compPromptMeta" class="section-note" style="margin:0;"></div>
        <textarea id="compPromptOutput" class="composer-textarea" rows="7" readonly placeholder="Prompt đóng gói sẽ hiện ở đây..."></textarea>
      </div>
      <div class="composer-card">
        <div class="sub-head" style="margin-bottom:4px;"><h3>2. Nạp kết quả &amp; Kiểm chứng tự động</h3></div>
        <div class="composer-form-row">
          <label class="composer-field">Tệp đích trong dự án
            <select id="compImportTarget"></select>
          </label>
          <label class="composer-field">Chế độ ghi &amp; Nguồn
            <div style="display:flex;gap:6px;">
              <select id="compImportMode" aria-label="Chế độ ghi"><option value="replace">Ghi đè tệp</option><option value="append">Nối vào cuối</option></select>
              <select id="compImportSource" aria-label="Nguồn kết quả"><option value="chatgpt-web">ChatGPT Web</option><option value="claude-web">Claude Web</option><option value="gemini-web">Gemini</option><option value="codex-cli">Codex CLI</option></select>
            </div>
          </label>
        </div>
        <label class="composer-field">Dán kết quả từ ChatGPT Web / công cụ ngoài
          <textarea id="compImportContent" class="composer-textarea" rows="12" placeholder="Dán câu trả lời Markdown (kèm [HYPOTHESIS], công thức, hoặc JSON phản biện D1-D6) vào đây..."></textarea>
        </label>
        <div class="composer-actions">
          <button type="button" class="btn" id="compImportBtn" data-live-action onclick="importComposerResult()">Lưu &amp; Kiểm chứng ngay</button>
        </div>
        <div id="compVerifyBox" class="composer-verify">Chưa nạp kết quả nào trong phiên này. Sau khi lưu, hệ thống tự chạy <code>check-doc</code> kiểm chứng nguồn và cập nhật điều kiện chuyển pha.</div>
      </div>
    </div>
  </section>

  <!-- LIVE FLEET VIEWER (Hub Organism + Inside the Hub) -->
  <section class="band" id="fleet">
    <div class="sec-head">
      <div class="sec-title-wrap">
        <h2 class="sec-title">Đội agent trực tiếp</h2>
        <span class="sec-sub"><span class="live-dot" style="width:7px;height:7px;"></span><span id="fleetUpdated">đang chờ sự kiện</span></span>
      </div>
      <div class="sec-sub">
        <span id="fleetSummaryCounts">Đang tải đội agent</span>
        <span>&middot;</span>
        <span class="sec-sub">Nhấn để lọc · Đúp chuột hoặc bấm Soi để xem suy luận &amp; code</span>
      </div>
    </div>

    <div class="fleet-split">
      <div class="organism-canvas" id="organismCanvas">
        <div class="wash wash-lit"></div>
        <div class="wash wash-method"></div>
        <div class="wash wash-critic"></div>
        <div class="wash wash-exp"></div>
        <svg class="spokes-svg" id="spokesSvg"></svg>
        <div class="org-swarm" id="orgSwarm"></div>

        <div class="org-top-meta">
          <span class="hard-link-pill"><span class="hard-dot"></span><span id="hardLinkText">PHA HIỆN TẠI &middot; Tiếp nhận</span></span>
          <span id="worktreeBadge">git: main</span>
        </div>

        <div class="org-stage" id="orgStage">
          <div class="hub-core" id="hubCore">
            <div class="core-disc" id="coreDisc">CHỜ</div>
            <div class="core-pill" id="corePill">chờ kết quả đối chứng</div>
          </div>
          <div id="seatLayer"></div>
        </div>
        <div id="extraSeats" class="extra-seats"></div>
      </div>

      <div class="hub-panel">
        <div class="hub-panel-head">
          <h3>Dòng sự kiện</h3>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn" id="hubInspectBtn" onclick="openAgentInspector(hubInspectTarget)" style="padding:3px 9px;font-size:0.74rem;">Soi Điều phối</button>
            <button class="chip" id="hubFilterClear" style="display:none;cursor:pointer;" onclick="clearSeatFocus()"></button>
            <span class="chip checked"><span class="live-dot" style="width:6px;height:6px;"></span> TRỰC TIẾP</span>
          </div>
        </div>
        <div class="hub-feed" id="hubFeed"></div>
      </div>
    </div>
    <details open class="instance-details">
      <summary>Phiên và instance · <span id="instanceCounts"></span></summary>
      <p class="section-note">Heartbeat xác nhận tiến trình do harness quản lý. Hook chỉ xác nhận hoạt động gần nhất; trạng thái cũ được đánh dấu chưa xác nhận.</p>
      <div id="instancesBox" class="instance-list"></div>
    </details>
  </section>

  <section class="band" id="results">
    <div class="sub-head">
      <h2>Kết quả so với đối chứng</h2>
      <div class="seg-tabs">
        <button class="seg-tab active" onclick="setLbMode('all', this)">Tất cả</button>
        <button class="seg-tab" onclick="setLbMode('keep', this)">Được giữ lại</button>
      </div>
    </div>
    <div id="baselineInfo" class="sec-sub"></div>
    <p id="lbSubline" class="section-note"></p>
    <div id="leaderboardBox"></div>
  </section>

  <section class="band" id="history">
    <div class="sub-head"><h2>Lịch sử đầy đủ</h2><button class="btn" onclick="loadHistory()">Làm mới</button></div>
    <div class="history-filters">
      <label>Loại dữ liệu<select id="historyKind" onchange="resetHistory()"><option value="events">Sự kiện agent</option><option value="runs">Lần chạy thí nghiệm</option></select></label>
      <label>Nguồn<select id="historySource" onchange="resetHistory()"><option value="">Tất cả công cụ</option value="claude">Claude Code</option><option value="codex">Codex CLI</option><option value="antigravity">Antigravity</option><option value="harness">Harness</option><option value="legacy">Chưa có nguồn</option></select></label>
      <label>Trạng thái<select id="historyStatus" onchange="resetHistory()"><option value="">Tất cả trạng thái</option><option value="RUNNING">Đang chạy</option><option value="ERROR">Có lỗi</option><option value="DONE">Hoàn tất</option><option value="IDLE">Đang rảnh</option><option value="KEEP">Giữ lại</option><option value="DISCARD">Loại bỏ do lỗi</option><option value="DISCARD_NO_GAIN">Không cải thiện</option></select></label>
      <label class="search-label">Tìm kiếm<input id="historyQuery" type="search" placeholder="Nhiệm vụ, phiên, thí nghiệm, commit..." oninput="scheduleHistory()"></label>
    </div>
    <div id="historyBox" class="history-list"></div>
    <div class="pagination"><button id="historyPrev" class="btn" onclick="changeHistoryPage(-1)">Trang trước</button><span id="historyCount" role="status"></span><button id="historyNext" class="btn" onclick="changeHistoryPage(1)">Trang sau</button></div>
  </section>

  <section class="band" id="evidence">
    <div class="sub-head"><h2>Bằng chứng và tài liệu</h2><button class="btn" onclick="loadArtifacts()">Làm mới</button></div>
    <div class="history-filters"><label class="search-label">Tìm tệp<input id="artifactQuery" type="search" placeholder="Proposal, phản biện, metrics, log, hình, PDF..." oninput="scheduleArtifacts()"></label></div>
    <div id="artifactList" class="artifact-list"></div>
    <div class="pagination"><button id="artifactPrev" class="btn" onclick="changeArtifactPage(-1)">Trang trước</button><span id="artifactCount"></span><button id="artifactNext" class="btn" onclick="changeArtifactPage(1)">Trang sau</button></div>
  </section>
</div>

<details class="explore-details" id="phaseDetails">
  <summary>Tiến trình 9 pha · <span id="stageBrief">Tiếp nhận</span></summary>

<!-- DARK SECTION 1: THE RACE -->
<section class="dark-race" id="race">
  <div class="container">
    <div class="sec-head" style="margin-bottom:10px;">
      <h2 class="sec-title">Tiến trình nghiên cứu</h2>
      <a href="#map" class="sec-link">Xem bản đồ nghiên cứu &rarr;</a>
    </div>
    <div style="font-size:0.85rem;color:#9CA3AF;">9 pha nghiên cứu. Trạng thái chuyển pha do bộ điều phối kiểm tra; việc đến một pha chưa chứng minh nội dung đã được kiểm chứng.</div>
    <div class="race-tracks" id="raceTracks"></div>
    <div style="margin-top:20px;font-family:var(--mono);font-size:0.74rem;color:#8A857A;display:flex;gap:18px;flex-wrap:wrap;">
      <span><span style="color:#FFF4D6;">&#9679;</span> đã đi qua</span>
      <span><span style="color:#F2B84B;">&#9675;</span> pha hiện tại</span>
      <span><span style="color:#535C6E;">&#9676;</span> chưa đến</span>
    </div>
  </div>
</section>

</details>
<details class="explore-details" id="mapDetails"><summary>Khám phá bản đồ nghiên cứu</summary>
<!-- DARK SECTION 2: LIVING RESEARCH MAP -->
<section class="dark-map" id="map">
  <div class="container">
    <div class="map-header">
      <div class="map-headline" id="mapHeadline">Chưa có kết quả thí nghiệm.</div>
      <div class="map-search">
        <span style="color:#8A857A;">&#x1F50D;</span>
        <input id="mapSearch" type="text" aria-label="Tìm trên bản đồ" placeholder="Tìm thí nghiệm, nhánh, trạng thái..." oninput="drawMap()">
      </div>
    </div>
    <div class="map-stage">
      <canvas id="proofMap"></canvas>
      <div class="map-tooltip" id="mapTooltip"></div>
      <div class="map-legend">
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;background:#FFF4D6;display:inline-block;"></span> lần chạy được giữ lại</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;background:#94A3B8;display:inline-block;"></span> có tệp, chưa xác minh</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;border:1px dashed #94A3B8;display:inline-block;"></span> đang chạy / đang chờ</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;border:1.5px solid #C2412D;display:inline-block;"></span> loại bỏ / không thông qua</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;border:2px solid #5B9BFF;background:#5B9BFF;display:inline-block;"></span> nhiều seed / đã tích hợp</span>
      </div>

      <div class="map-controls">
        <button class="map-btn" aria-label="Phóng to bản đồ" onclick="zoomMap(1.22)">+</button>
        <button class="map-btn" aria-label="Thu nhỏ bản đồ" onclick="zoomMap(0.82)">&minus;</button>
        <button class="map-btn" onclick="resetMap()">Đặt lại</button>
      </div>
    </div>
    <details style="margin-top:16px;color:#CBD5E1;font-size:0.85rem;">
      <summary style="cursor:pointer;">Xem các nút dưới dạng danh sách</summary>
      <div id="mapList" style="max-height:260px;overflow:auto;margin-top:10px;"></div>
    </details>
  </div>
</section>
</details>

<div class="container">
  <div class="summary-strip" id="summaryStrip">
    <div><div class="sum-num" id="sumKeep">0</div><div class="sum-lbl">lần chạy được giữ lại · toàn dự án</div></div>
    <div><div class="sum-num" id="sumDiscard">0</div><div class="sum-lbl">lần chạy bị loại bỏ · toàn dự án</div></div>
    <div><div class="sum-num" id="sumDebate">0</div><div class="sum-lbl">vòng phản biện hiển thị</div></div>
  </div>

  <section class="band" id="logs" style="border-bottom:none;padding-bottom:24px;">
    <div class="workspace-2col">
      <div class="pre-card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h3 style="font-family:var(--serif);font-weight:400;font-size:1.4rem;">Nhật ký thí nghiệm gần nhất</h3>
          <select id="logSelect" aria-label="Chọn thí nghiệm để xem nhật ký" class="log-sel" onchange="fetchLog()"></select>
        </div>
        <pre class="pre-body" id="logBox">(chưa chọn nhật ký thí nghiệm)</pre>
      </div>
      <div class="pre-card">
        <h3 style="font-family:var(--serif);font-weight:400;font-size:1.4rem;">Ghi nhớ dự án (findings.md)</h3>
        <pre class="pre-body" id="findingsBox">(chưa có nội dung)</pre>
      </div>
    </div>
  </section>

  <footer class="site-foot">
    <div><span style="font-family:var(--serif);font-style:italic;font-size:1.05rem;color:var(--ink);">CV = Opt ?</span> &middot; Theo dõi đội agent (Antigravity + Claude Code + Codex CLI + PyTorch)</div>
    <div id="footMeta" style="font-family:var(--mono);">Đang chờ dữ liệu</div>
  </footer>
</div>


<dialog id="evidenceDialog" class="inspector" aria-labelledby="evidenceTitle">
  <div class="inspector-head"><h2 id="evidenceTitle">Bằng chứng</h2><button class="btn" onclick="closeInspector('evidenceDialog')">Đóng</button></div>
  <div id="evidenceMeta" class="section-note"></div>
  <pre id="evidenceText" class="evidence-text"></pre>
  <div id="evidenceMedia"></div>
  <button id="evidenceMore" class="btn" onclick="loadMoreEvidence()" hidden>Đọc tiếp</button>
</dialog>
<dialog id="runDialog" class="inspector" aria-labelledby="runTitle">
  <div class="inspector-head"><h2 id="runTitle">Chi tiết lần chạy</h2><button class="btn" onclick="closeInspector('runDialog')">Đóng</button></div>
  <div id="runDetails"></div>
</dialog>
<dialog id="agentDialog" class="inspector" aria-labelledby="agentDialogTitle">
  <div class="inspector-head">
    <div>
      <h2 id="agentDialogTitle">Chi tiết agent</h2>
      <div id="agentDialogSub" class="section-note" style="margin:2px 0 0;"></div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn" id="agentRefreshBtn" onclick="refreshAgentInspector()">Làm mới</button>
      <button class="btn" onclick="closeInspector('agentDialog')">Đóng</button>
    </div>
  </div>
  <div class="inspector-toolbar">
    <label class="inspector-select-wrap">Instance / Phiên
      <select id="agentInstanceSelect" onchange="switchInspectorInstance(this.value)"></select>
    </label>
    <div class="seg-tabs" id="agentTabs" role="tablist" aria-label="Loại dữ liệu agent">
      <button type="button" class="seg-tab active" data-agent-tab="all" onclick="setAgentTab('all', this)">Tất cả</button>
      <button type="button" class="seg-tab" data-agent-tab="reasoning" onclick="setAgentTab('reasoning', this)">Suy luận &amp; Hội thoại</button>
      <button type="button" class="seg-tab" data-agent-tab="diffs" onclick="setAgentTab('diffs', this)">Code &amp; Diff</button>
      <button type="button" class="seg-tab" data-agent-tab="comms" onclick="setAgentTab('comms', this)">Giao tiếp</button>
      <button type="button" class="seg-tab" data-agent-tab="logs" onclick="setAgentTab('logs', this)">Nhật ký</button>
    </div>
  </div>
  <div id="agentDialogMeta" class="detail-grid"></div>
  <div id="agentDialogBody"></div>
</dialog>
<script src="/dashboard-ops.js"></script>
<script>
const STAGES = ["intake","lit_review","gap_analysis","method","critic_gate","baseline","experimenting","paper_writing","done"];
const STAGE_NAMES = ["Tiếp nhận", "Tổng quan tài liệu", "Phân tích khoảng trống", "Xây dựng phương pháp", "Phản biện phương pháp", "Tái lập đối chứng", "Thực nghiệm", "Viết bài và kiểm tra", "Hoàn tất"];
const AGENT_NAMES = {
  "coordinator": "Điều phối", "antigravity": "Antigravity", "lit-reviewer": "Tổng quan tài liệu", "paper-analyst": "Phân tích bài báo",
  "method-theorist": "Xây dựng phương pháp", "critic-gate": "Phản biện phương pháp",
  "experiment-coder": "Lập trình thực nghiệm", "paper-writer": "Viết bài báo", "codex-reviewer": "Phản biện Codex"
};
const STATUS_NAMES = {
  RUNNING: "Đang chạy", IDLE: "Đang rảnh", DONE: "Hoàn tất", ERROR: "Có lỗi", LOG: "Sự kiện", STALE: "Mất heartbeat", UNKNOWN: "Chưa xác nhận còn chạy",
  KEEP: "Giữ lại", DISCARD: "Loại bỏ", DISCARD_NO_GAIN: "Không cải thiện", LANDED: "Đã tích hợp", ACTIVE: "Đang thử", PENDING: "Đang chờ",
  GO: "Thông qua", "NO-GO": "Không thông qua", pending: "Đang chờ", passed: "Đạt", failed: "Không đạt",
  idle: "Đang rảnh", running: "Đang chạy", PRESENT: "Có tệp, chưa xác minh", MISSING: "Chưa có tệp"
};
const EVENT_NAMES = {
  SessionStart: "Bắt đầu phiên", SessionEnd: "Kết thúc phiên", SubagentStart: "Khởi chạy agent",
  PreInvocation: "Đang suy luận", PostInvocation: "Xong lượt suy luận",
  StageDispatch: "Phân công pha", StageFinish: "Hoàn tất pha", AntigravityHandoff: "Chuyển sang Antigravity",
  ProcessStart: "Tiến trình bắt đầu", ProcessEnd: "Tiến trình kết thúc", Heartbeat: "Nhịp xác nhận tiến trình",
  SubagentStop: "Kết thúc agent", SubagentDispatch: "Giao việc", PreToolUse: "Đang dùng công cụ",
  PostToolUse: "Đã dùng công cụ", Stop: "Kết thúc lượt", ExperimentStart: "Bắt đầu thí nghiệm",
  ExperimentEnd: "Kết thúc thí nghiệm", StageRoute: "Chuyển hướng pha", StageAdvance: "Chuyển pha",
  OuterPivot: "Đổi hướng nghiên cứu", EvalLock: "Khóa đánh giá", WorktreeSpawn: "Tạo nhánh thử nghiệm",
  WorktreeLand: "Tích hợp nhánh", PaperAudit: "Kiểm tra bài báo", DebatePrompt: "Chuẩn bị phản biện",
  DebateCriticStart: "Bắt đầu phản biện", DebateCriticEnd: "Kết thúc phản biện", DebateCriticError: "Lỗi phản biện",
  DebateRebuttalStart: "Bắt đầu phản hồi", DebateRebuttalEnd: "Đã phản hồi", DebateRebuttalError: "Lỗi phản hồi",
  Demo: "Mô phỏng"
};
let hubInspectTarget = "coordinator";
function stageName(id) { return STAGE_NAMES[STAGES.indexOf(id || "intake")] || id; }
function agentName(id) { return AGENT_NAMES[id] || id; }
function statusName(id) { return STATUS_NAMES[id] || id || "Chưa có"; }
function eventName(id) { return EVENT_NAMES[id] || id; }
function requirementName(text) {
  const messages = {
    "research_state.json: set topic or seed_paper": "Chưa có chủ đề hoặc bài báo gốc (topic / seed_paper trong research_state.json).",
    "research_state.json: set target_metric": "Chưa chọn chỉ số đánh giá (target_metric trong research_state.json).",
    "literature/references.bib has 0 verified entries (run bin/lit_fetch.py)": "Chưa có trích dẫn đã xác minh trong literature/references.bib; dùng bin/lit_fetch.py.",
    "literature/survey.md lacks SOTA comparison entries": "Chưa có so sánh các phương pháp hiện có trong literature/survey.md.",
    "literature/gap_analysis.md lacks detailed analysis / candidate gaps": "Cần phân tích khoảng trống nghiên cứu trong literature/gap_analysis.md.",
    "method/proposal.md lacks hypothesis & mathematical formulation": "Cần bổ sung giả thuyết và công thức phương pháp trong method/proposal.md.",
    "method/math_proofs.md is missing or empty": "Chưa có chứng minh trong method/math_proofs.md.",
    "method/critic_review.md is missing": "Chưa có bản phản biện method/critic_review.md.",
    "baseline_reproduced is false (run exp_runner.py --baseline)": "Chưa tái lập đối chứng; chạy exp_runner.py --baseline.",
    "baseline_reproduced is false": "Chưa tái lập đối chứng.",
    "experiments/trajectory.jsonl has no passing baseline run": "Chưa có lần chạy đối chứng hợp lệ trong experiments/trajectory.jsonl.",
    "Need at least 1 passing non-baseline experiment in experiments/trajectory.jsonl": "Cần ít nhất một thí nghiệm hợp lệ ngoài đối chứng trong experiments/trajectory.jsonl.",
    "multi_seed_verified is false (re-run best experiment with --seeds)": "Chưa kiểm chứng nhiều seed; chạy lại thí nghiệm tốt nhất với --seeds."
  };
  if (messages[text]) return messages[text];
  if (/structured .*critic_review.json/.test(String(text))) return "Chưa có bản phản biện JSON hợp lệ; chạy lượt phản biện qua controller.";
  if (/review inputs missing or changed/.test(String(text))) return "Bằng chứng đầu vào của bản phản biện đã thay đổi hoặc còn thiếu; cần phản biện lại.";
  if (/Best run has no immutable best_run_id/.test(String(text))) return "Run tốt nhất chưa có ID bất biến; cần chạy lượt xác nhận.";
  if (/Best verification requires current evaluation lock|Strict experiment exit requires locked evaluation/.test(String(text))) return "Cần khóa và kiểm tra tệp đánh giá trước khi xác nhận kết quả.";
  if (/Best candidate needs successful predeclared multi-seed verification/.test(String(text))) return "Cần xác nhận đúng phương pháp tốt nhất bằng nhiều seed đã khai báo trước.";
  if (/paired baseline|Baseline must use the same metric/.test(String(text))) return "Cần đối chứng ghép cặp đúng metric, seed và protocol đã khai báo.";
  if (/hypothesis with falsification|Proposal must reference its hypothesis/.test(String(text))) return "Đề xuất cần tham chiếu ID giả thuyết và tiêu chí bác bỏ trong method/claims.json.";
  if (String(text).startsWith("gate_decision is")) return "Phản biện phương pháp chưa thông qua (gate_decision phải là GO).";
  return text;
}
const SEAT_COLORS = {
  "coordinator": "#3D8A5E",
  "antigravity": "#1B8A9E",
  "lit-reviewer": "#9A8F3C",
  "paper-analyst": "#E0A43A",
  "method-theorist": "#5F86AA",
  "critic-gate": "#C25A44",
  "experiment-coder": "#4E9A8A",
  "paper-writer": "#8B6BB0",
  "codex-reviewer": "#2B6FD6"
};
const SEAT_PROGRAMS = {
  "coordinator": "Điều phối nghiên cứu",
  "antigravity": "Web sâu, PDF & hình ảnh",
  "lit-reviewer": "Tài liệu và BibTeX",
  "paper-analyst": "Phân tích khoảng trống",
  "method-theorist": "Phương pháp và chứng minh",
  "critic-gate": "Phản biện theo D1–D6",
  "experiment-coder": "Thực nghiệm PyTorch / GPU",
  "paper-writer": "Bản thảo LaTeX và hình",
  "codex-reviewer": "Phản biện bằng Codex"
};

let lastSnap = null;
let lbMode = "all";
let focusedSeat = null;
let mapCam = { x: 0, y: 0, scale: 1 };
let mapNodes = [];
let mapClusters = [];
let dragState = null;
let liveSnap = null;
let demoMode = false;
let actionPending = false;
let logRequestId = 0;

function showNotice(text, error = false) {
  const box = document.getElementById("actionStatus");
  box.hidden = false;
  box.classList.toggle("error", error);
  box.textContent = text;
}

async function toggleDemo() {
  if (demoMode) {
    demoMode = false;
    document.getElementById("demoToggle").textContent = "Xem mô phỏng";
    document.getElementById("demoBanner").hidden = true;
    document.querySelectorAll("[data-live-action]").forEach(b => b.disabled = false);
    if (liveSnap) renderAll(liveSnap);
    else await refreshSnapshot();
    return;
  }
  try {
    const res = await fetch("/api/demo");
    if (!res.ok) throw new Error("Không tải được mô phỏng.");
    const snap = await res.json();
    demoMode = true;
    focusedSeat = null;
    document.getElementById("demoToggle").textContent = "Về dữ liệu thật";
    document.getElementById("demoBanner").hidden = false;
    document.querySelectorAll("[data-live-action]").forEach(b => b.disabled = true);
    renderAll(snap);
  } catch (e) { showNotice(e.message, true); }
}

async function refreshSnapshot() {
  try {
    const res = await fetch("/api/snapshot");
    if (!res.ok) throw new Error("Không tải được dữ liệu dự án.");
    liveSnap = await res.json();
    if (!demoMode) renderAll(liveSnap);
  } catch (e) { showNotice(e.message, true); }
}

function toggleSeatFocus(id) {
  focusedSeat = (focusedSeat === id) ? null : id;
  if (lastSnap) { renderWhispersAndHub(lastSnap); renderOrganism(lastSnap); renderInstances(lastSnap); }
}

function clearSeatFocus() {
  focusedSeat = null;
  if (lastSnap) { renderWhispersAndHub(lastSnap); renderOrganism(lastSnap); renderInstances(lastSnap); }
}

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
}

function relAge(iso) {
  if (!iso) return "chưa có sự kiện";
  const sec = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 1000));
  if (isNaN(sec)) return iso;
  if (sec < 60) return `${sec} giây trước`;
  if (sec < 3600) return `${Math.floor(sec/60)} phút trước`;
  return `${Math.floor(sec/3600)} giờ trước`;
}

function setLbMode(m, el) {
  lbMode = m;
  document.querySelectorAll(".seg-tab").forEach(b => b.classList.remove("active"));
  if (el) el.classList.add("active");
  if (lastSnap) renderLeaderboard((lbMode === "keep" ? lastSnap.leaderboard_kept : lastSnap.leaderboard) || lastSnap.trajectory || [], lastSnap.state || {});
}

async function copyCmd() {
  try {
    await navigator.clipboard.writeText("claude");
    showNotice("Đã sao chép lệnh: claude");
  } catch (e) { showNotice("Không sao chép được. Chạy lệnh claude trong terminal của workspace.", true); }
}

async function triggerAction(name) {
  if (demoMode || actionPending) return;
  actionPending = true;
  document.querySelectorAll("[data-live-action]").forEach(b => b.disabled = true);
  try {
    const res = await fetch("/api/action", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({action: name})
    });
    const result = await res.json();
    if (!res.ok || !result.ok) throw new Error(result.message || "Thao tác không thành công.");
    const decisions = { DEEPEN: "Đào sâu hướng hiện tại", BROADEN: "Mở rộng hướng thử nghiệm", PIVOT: "Đổi hướng nghiên cứu", CONCLUDE: "Kết thúc vòng thử nghiệm" };
    showNotice(name === "outer_eval" ? `Đề xuất: ${decisions[result.data?.decision] || result.data?.decision}. Đây là khuyến nghị, chưa chuyển pha.` : result.message);
    await refreshSnapshot();
  } catch (e) { showNotice(e.message, true); }
  finally {
    actionPending = false;
    document.querySelectorAll("[data-live-action]").forEach(b => b.disabled = demoMode);
  }
}

function renderTopAndHero(snap) {
  const st = snap.state || {};
  const git = snap.git || {};
  const traj = snap.trajectory || [];
  const seats = Object.values((snap.fleet && snap.fleet.seats) || {});
  const running = seats.filter(s => s.status === "RUNNING");

  document.getElementById("navStage").textContent = stageName(st.stage);
  document.getElementById("activeCountPill").textContent = String((snap.fleet?.instance_list || []).filter(i => i.health === 'alive').length);
  document.getElementById("statActive").textContent = String(running.length);
  document.getElementById("statSessions").textContent = String(snap.trajectory_total ?? traj.length);
  document.getElementById("statBest").textContent = st.best_value !== null && st.best_value !== undefined
    ? `${st.best_value} (${st.best_experiment || "-"})` : "chưa có";

  document.getElementById("heroTitle").textContent = st.topic ? st.topic : "Nghiên cứu CV và tối ưu hóa";
  document.getElementById("heroSub").textContent = st.stage === "done" ? "Đã hoàn tất quy trình." : `Pha: ${stageName(st.stage)}.`;
  document.getElementById("hardLinkText").textContent = `PHA HIỆN TẠI · ${stageName(st.stage)}`;
  document.getElementById("worktreeBadge").textContent = `git: ${git.branch || "main"}@${git.head || "-"}`;

  // Core disc & ticker
  const bestTxt = st.best_value !== null && st.best_value !== undefined
    ? `tốt nhất: ${st.best_experiment} · ${st.target_metric || "chỉ số"}=${st.best_value}`
    : (st.baseline_reproduced ? `đối chứng: ${st.baseline_value}` : `pha: ${stageName(st.stage)}`);
  document.getElementById("corePill").textContent = bestTxt;
  const integrity = snap.eval_integrity || {};
  document.getElementById("coreDisc").textContent = st.eval_locked ? (integrity.ok === true ? "ĐÃ KHÓA" : "CẦN XEM") : "CHƯA KHÓA";

  document.getElementById("topChips").innerHTML = [
    `<span class="chip ${st.eval_locked ? (integrity.ok === true ? 'checked' : 'refuted') : 'conjecture'}">${st.eval_locked ? (integrity.ok === true ? 'Khóa SHA-256 còn nguyên vẹn' : 'Cần kiểm tra khóa đánh giá') : 'Chưa khóa đánh giá'}</span>`,
    `<span class="chip ${snap.review_integrity?.ok === true ? 'checked' : (st.gate_decision === 'NO-GO' ? 'refuted' : 'conjecture')}">Phản biện: ${snap.review_integrity?.ok === true ? 'Đạt, bằng chứng còn hiệu lực' : st.gate_decision === 'GO' ? 'Cần kiểm tra lại bằng chứng' : esc(statusName(st.gate_decision))}</span>`,
    `<span class="chip ${snap.verification?.ok === true ? 'blue' : ''}">${snap.verification?.ok === true ? 'Đã kiểm chứng đúng run nhiều seed' : 'Chưa kiểm chứng run tốt nhất'}</span>`,
    `<span class="chip ${st.audit_status === 'passed' ? 'checked' : ''}">Kiểm tra: ${esc(statusName(st.audit_status))}</span>`
  ].join("");
}

function renderWhispersAndHub(snap) {
  const events = (snap.events || []).filter(e => !focusedSeat || e.agent === focusedSeat);
  const rounds = (snap.debate?.rounds || []).filter(() => !focusedSeat || ["critic-gate", "codex-reviewer"].includes(focusedSeat));
  const runningSeat = Object.values(snap.fleet?.seats || {}).find(s => s.status === "RUNNING")?.id;
  hubInspectTarget = focusedSeat || runningSeat || "coordinator";
  const inspectBtn = document.getElementById("hubInspectBtn");
  inspectBtn.textContent = `Soi ${agentName(hubInspectTarget)}`;
  const clearBtn = document.getElementById("hubFilterClear");
  clearBtn.style.display = focusedSeat ? "inline-flex" : "none";
  clearBtn.textContent = focusedSeat ? "× " + agentName(focusedSeat) : "";
  const eventCards = events.slice(0, 10).map(e => `
    <div class="hub-msg"><div class="hub-msg-head"><span>${esc(agentName(e.agent))} · ${esc(eventName(e.event_type))}</span><span class="hub-msg-time">${esc(relAge(e.ts))}</span></div>
    <div class="hub-quote">${esc([e.task, e.detail].filter(Boolean).join(" — ") || e.tool || "Sự kiện")}</div>
    <div class="hub-tags"><span class="chip">${esc(sourceName(e.source))}</span><span class="chip ${e.status === "ERROR" ? "refuted" : ""}">${esc(statusName(e.status || "LOG"))}</span><button type="button" class="evidence-link" data-inspect-agent="${esc(e.agent)}" data-inspect-key="${esc(e.instance_key || "")}" style="font-size:0.72rem;margin-left:auto;">Soi chi tiết</button></div></div>
  `).join("");
  const debateCards = rounds.slice(-3).reverse().map(r => `
    <div class="hub-msg"><div class="hub-msg-head"><span>Phản biện vòng ${esc(r.round)}</span><span class="chip ${r.verdict === "GO" ? "checked" : r.verdict === "NO-GO" ? "refuted" : "conjecture"}">${esc(statusName(r.verdict))}</span></div>
    <div class="hub-quote">${esc((r.critic_preview || "").slice(0, 220))}</div>
    <button class="evidence-link" data-evidence="${esc(r.critic_file)}">Đọc bản phản biện</button>
    ${r.rebuttal_file ? `<button class="evidence-link" data-evidence="${esc(r.rebuttal_file)}">Đọc phản hồi</button>` : ""}</div>
  `).join("");
  document.getElementById("hubFeed").innerHTML = (eventCards + debateCards) || '<p class="section-note">Chưa có sự kiện phù hợp. Lịch sử phía dưới lưu các sự kiện đã nhận, không chứa toàn bộ hội thoại của agent.</p>';
}

function renderOrganism(snap) {
  const fleet = snap.fleet || {};
  const seats = Object.values(fleet.seats || {});
  const totalEvents = seats.reduce((acc, s) => acc + Number(s.event_count || 0), 0);
  document.getElementById("fleetUpdated").textContent = fleet.updated_at ? `cập nhật ${relAge(fleet.updated_at)}` : "đang chờ sự kiện";
  document.getElementById("fleetSummaryCounts").textContent = `${seats.length} vai trò · ${totalEvents} sự kiện`;

  const layer = document.getElementById("seatLayer");
  const keyboardFocus = document.activeElement?.dataset?.seat;
  const ringSeats = seats.slice(0, 9);
  const ringCount = Math.max(1, ringSeats.length);
  const seatCards = seats.map((s, idx) => {
    const color = SEAT_COLORS[s.id] || "#6B665B";
    const uncertain = s.status === 'RUNNING' && ['stale', 'unknown'].includes(s.health);
    const statusTxt = uncertain ? healthName(s.health) : s.status === "RUNNING"
      ? `● ${s.tool || s.task || "Đang chạy"}`
      : `${statusName(s.status || 'IDLE')}${s.event_count ? ` · ${s.event_count} sự kiện` : ""}`;
    const selCls = focusedSeat === s.id ? "selected" : "";
    const statusClass = uncertain ? 'STALE' : ["RUNNING", "IDLE", "DONE", "ERROR"].includes(s.status) ? s.status : "IDLE";
    let posStyle = "";
    if (idx < ringSeats.length) {
      const angle = -Math.PI / 2 + (idx * Math.PI * 2) / ringCount;
      const leftPct = (50 + Math.cos(angle) * 37.5).toFixed(2);
      const topPct = (50 + Math.sin(angle) * 40.5).toFixed(2);
      posStyle = `style="left:${leftPct}%;top:${topPct}%;"`;
    }
    return `
      <button type="button" class="seat-card ${statusClass} ${selCls}" ${posStyle} data-seat="${esc(s.id)}" aria-pressed="${focusedSeat === s.id}" title="${esc(s.id)}">
        <div class="seat-top">
          <span class="prog-dot" style="background:${color};"></span>
          <span>${esc(agentName(s.id))}</span>
        </div>
        <div class="seat-prog">${esc(SEAT_PROGRAMS[s.id] || s.role || "")}</div>
        <div class="seat-state" title="${esc([s.task, s.detail].filter(Boolean).join(' — '))}">${esc(statusTxt)}</div>
        <div class="seat-state">${esc(s.last_seen ? `Sự kiện: ${relAge(s.last_seen)}` : 'Chưa nhận sự kiện')}</div>
      </button>`;
  });
  layer.innerHTML = seatCards.slice(0, 9).join("");
  document.getElementById("extraSeats").innerHTML = seatCards.slice(9).join("");
  if (keyboardFocus) {
    [...document.querySelectorAll("button[data-seat]")].find(card => card.dataset.seat === keyboardFocus)?.focus({ preventScroll: true });
  }

  // Perimeter swarm dots representing trajectory runs & worktree leaves
  const traj = snap.trajectory || [];
  const swarmEl = document.getElementById("orgSwarm");
  const dotsHtml = traj.slice(-28).map((r, i) => {
    const angle = (i / Math.max(1, Math.min(28, traj.length))) * Math.PI * 2;
    const left = 50 + Math.cos(angle) * 47.5;
    const top = 50 + Math.sin(angle) * 46.5;
    const filled = r.decision === "KEEP" ? "filled" : "";
    return `<span class="swarm-dot ${filled}" style="left:${left.toFixed(1)}%;top:${top.toFixed(1)}%;animation-delay:${(i*0.18).toFixed(2)}s;" title="${esc(r.experiment)}: ${esc(r.decision)}"></span>`;
  }).join("");
  swarmEl.innerHTML = dotsHtml;

  requestAnimationFrame(() => drawSpokes(seats));
}

function drawSpokes(seats) {
  const svg = document.getElementById("spokesSvg");
  const canvas = document.getElementById("organismCanvas");
  const core = document.getElementById("coreDisc");
  if (!svg || !canvas || !core || window.innerWidth <= 720) return;

  const cr = canvas.getBoundingClientRect();
  const dr = core.getBoundingClientRect();
  const cx = dr.left - cr.left + dr.width / 2;
  const cy = dr.top - cr.top + dr.height / 2;

  let out = `<circle cx="${cx}" cy="${cy}" r="145" fill="none" stroke="#E2DED4" stroke-dasharray="3,6" stroke-width="1"/>`;
  document.querySelectorAll("#seatLayer .seat-card").forEach((card, idx) => {
    const r = card.getBoundingClientRect();
    const sx = r.left - cr.left + r.width / 2;
    const sy = r.top - cr.top + r.height / 2;
    const sid = card.getAttribute("data-seat");
    const seat = seats[idx] || {};
    const color = SEAT_COLORS[sid] || "#B5AFA2";
    const active = seat.status === "RUNNING" && seat.health === "alive";
    const sw = focusedSeat === sid ? 3.2 : (seat.status === "RUNNING" ? 2.6 : 1.25);
    const op = focusedSeat === sid ? 0.98 : (seat.status === "RUNNING" ? 0.92 : 0.42);
    out += `<line x1="${cx}" y1="${cy}" x2="${sx}" y2="${sy}" stroke="${color}" stroke-width="${sw}" stroke-opacity="${op}"/>`;
    if (active && !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      out += `<circle r="3.5" fill="${color}"><animateMotion dur="1.4s" repeatCount="indefinite" path="M${sx},${sy} L${cx},${cy}"/></circle>`;
    }
  });
  svg.innerHTML = out;
}

function renderLeaderboard(traj, st) {
  let runs = traj.filter(r => typeof r.metric_value === "number" && Number.isFinite(r.metric_value) && r.returncode === 0 && (!r.metric_key || !st.target_metric || r.metric_key === st.target_metric));
  if (lbMode === "keep") runs = runs.filter(r => r.decision === "KEEP");
  const dir = st.direction || "maximize";
  runs.sort((a, b) => dir === "maximize" ? b.metric_value - a.metric_value : a.metric_value - b.metric_value);

  document.getElementById("lbSubline").textContent = `Xếp hạng 10 kết quả hợp lệ tốt nhất trên toàn lịch sử · ${st.target_metric || "chỉ số chưa xác định"} (${dir === "maximize" ? "càng cao càng tốt" : "càng thấp càng tốt"}).`;
  const box = document.getElementById("leaderboardBox");
  if (!runs.length) {
    box.innerHTML = `<div class="desk-card" style="color:var(--muted);">Chưa có kết quả hợp lệ cho bộ lọc này. Kết quả được ghi qua <code>bin/exp_runner.py</code>.</div>`;
    return;
  }

  box.innerHTML = runs.slice(0, 10).map((r, i) => {
    const kept = r.decision === "KEEP";
    const seedText = Array.isArray(r.seeds) && r.seeds.length ? `${r.seeds.length} seed` : "1 lần chạy";
    const stdTxt = typeof r.metric_std === "number" ? ` ± ${r.metric_std.toFixed(2)}` : "";
    return `
      <div class="lb-row">
        <div class="lb-rank">${i + 1}</div>
        <div>
          <div class="lb-name"><button class="evidence-link" data-run="${r.history_id ?? ''}">${esc(r.experiment)}</button> <span class="chip ${kept ? 'checked' : 'refuted'}" style="padding:1px 6px;font-size:0.65rem;">${esc(statusName(r.decision))}</span></div>
          <div class="lb-sub">${esc((r.hypothesis || "").slice(0, 64))} &middot; ${esc(r.wall_sec || 0)}s</div>
        </div>
        <div class="lb-spark" style="font-size:0.72rem;color:var(--muted);">${seedText}</div>
        <div class="lb-val">${r.metric_value}${esc(stdTxt)}<div class="lb-sub">${comparisonText(r.comparison)}</div></div>
      </div>`;
  }).join("");
}

function renderDesk(snap) {
  const missing = snap.missing_gates || [];
  const treeNodes = Object.values((snap.tree && snap.tree.nodes) || {});
  const st = snap.state || {};
  document.getElementById("deskQueueCount").textContent = `${missing.length} điều kiện còn thiếu · ${treeNodes.length} nhánh`;

  const cards = [];
  missing.forEach((m, idx) => {
    cards.push(`
      <div class="desk-card">
        <div class="desk-top">
          <div class="desk-chips">
            <span class="diff-pill diff-hard">điều kiện</span>
            <span class="chip conjecture">${esc(stageName(st.stage))}</span>
          </div>
          <span style="font-family:var(--mono);font-size:0.72rem;color:var(--amber);">đang chặn</span>
        </div>
        <div class="desk-title">${esc(requirementName(m))}</div>
        <div class="desk-foot"><span>Điều kiện #${idx + 1}</span>${evidenceButtonForRequirement(m)}</div>
      </div>`);
  });

  treeNodes.slice().reverse().slice(0, 3).forEach(n => {
    const dec = n.decision || "ACTIVE";
    const diffCls = dec === "KEEP" || dec === "LANDED" ? "diff-warmup" : (dec === "ACTIVE" ? "diff-solid" : "diff-hard");
    cards.push(`
      <div class="desk-card">
        <div class="desk-top">
          <div class="desk-chips">
            <span class="diff-pill ${diffCls}">${esc(statusName(dec))}</span>
            <span class="chip">${esc(n.git_branch || "main")}</span>
          </div>
          <span style="font-family:var(--mono);font-size:0.72rem;color:var(--meta);">nhánh gốc: ${esc(n.parent || "gốc")}</span>
        </div>
        <div class="desk-title">${esc(n.name)}: ${esc(n.hypothesis || "(chưa có giả thuyết)")}</div>
        <div class="desk-foot"><span>chỉ số=${esc(n.metric_value ?? "chưa có")}</span><span>${esc(relAge(n.updated_at))}</span></div>
      </div>`);
  });

  if (!cards.length) {
    const message = st.stage === 'done' ? 'Đã kết thúc quy trình nghiên cứu.' : snap.gate_ready === true
      ? `Đã đủ điều kiện chuyển pha ${esc(stageName(st.stage))}. Kiểm tra điểm duyệt của người dùng trước khi chạy orchestrator.py advance.`
      : 'Chưa kiểm tra được điều kiện chuyển pha. Xem lỗi dữ liệu bên dưới.';
    cards.push(`<div class="desk-card"><div class="desk-title">${message}</div></div>`);
  }
  (snap.snapshot_errors || []).concat(snap.eval_integrity?.errors || []).forEach(error => {
    cards.unshift(`<div class="desk-card"><span class="chip refuted">Cần kiểm tra</span><div class="desk-title">${esc(error)}</div></div>`);
  });
  document.getElementById("deskBox").innerHTML = cards.join("");
}

function renderRace(snap) {
  const st = snap.state || {};
  const current = Math.max(0, STAGES.indexOf(st.stage || "intake"));
  document.getElementById("raceTracks").innerHTML = STAGES.map((stage, i) => {
    const reached = i < current;
    const active = i === current;
    const note = active
      ? (stage === "done" ? "Đã kết thúc quy trình" : snap.gate_ready === true ? "Đủ điều kiện chuyển pha" : snap.gate_ready === false ? "Còn điều kiện chưa đạt" : "Chưa kiểm tra được điều kiện")
      : reached ? "Đã đi qua pha này" : "Chưa đến pha này";
    return `
      <div class="race-row">
        <div class="race-label">${i + 1}. ${esc(stageName(stage))}</div>
        <div class="race-chain">
          <div class="race-line"></div>
          <span class="rung ${reached ? "checked" : active ? "active" : ""}"></span>
        </div>
        <div class="race-meta ${reached ? "done" : ""}">${note}</div>
      </div>`;
  }).join("");
}

function buildMapNodes(snap) {
  const traj = snap.trajectory || [];
  const tree = Object.values((snap.tree && snap.tree.nodes) || {});
  const seats = Object.values((snap.fleet && snap.fleet.seats) || {});
  const GOLDEN = Math.PI * (3 - Math.sqrt(5));

  const clusters = [
    { id: "lit", title: "TÀI LIỆU", cx: 0.22, cy: 0.36, color: "#E8907A", nodes: [] },
    { id: "method", title: "PHƯƠNG PHÁP", cx: 0.56, cy: 0.28, color: "#8FB0D6", nodes: [] },
    { id: "exp", title: "THÍ NGHIỆM", cx: 0.48, cy: 0.66, color: "#7FC8A0", nodes: [] },
    { id: "critic", title: "PHẢN BIỆN", cx: 0.72, cy: 0.60, color: "#B79AE0", nodes: [] },
    { id: "paper", title: "BẢN THẢO", cx: 0.82, cy: 0.20, color: "#F0C978", nodes: [] }
  ];

  const st = snap.state || {};
  const artifacts = [
    { cl: 0, label: "literature/references.bib", detail: "Trích dẫn BibTeX" },
    { cl: 0, label: "literature/gap_analysis.md", detail: "Khoảng trống nghiên cứu" },
    { cl: 1, label: "method/proposal.md", detail: "Đề xuất phương pháp" },
    { cl: 1, label: "method/math_proofs.md", detail: "Chứng minh toán học" },
    { cl: 3, label: "method/critic_review.md", detail: "Bản phản biện phương pháp" },
    { cl: 4, label: "paper/main.tex", detail: "Bản thảo LaTeX" }
  ];
  artifacts.forEach(a => {
    const exists = snap.artifacts?.[a.label]?.exists === true;
    clusters[a.cl].nodes.push({
      label: a.label, kind: "milestone", status: exists ? "PRESENT" : "MISSING",
      detail: a.detail + " · " + (exists ? "Có tệp, chưa xác minh nội dung" : "Chưa có tệp"),
      color: exists ? "#94A3B8" : "#64748B"
    });
  });
  if (st.baseline_reproduced && typeof st.baseline_value === "number") {
    clusters[2].nodes.push({ label: "Đối chứng", kind: "milestone", status: "DONE", detail: "Giá trị đối chứng đã ghi: " + st.baseline_value, color: "#FFF4D6" });
  }

  // Populate nodes from seats + trajectory + tree
  seats.forEach(s => {
    const targetCluster = s.id.includes("lit") || s.id.includes("analyst") || s.id.includes("antigravity") ? clusters[0]
      : (s.id.includes("method") ? clusters[1]
      : (s.id.includes("critic") || s.id.includes("codex") ? clusters[3]
      : (s.id.includes("paper") ? clusters[4] : clusters[2])));
    targetCluster.nodes.push({
      label: agentName(s.id), kind: "seat", status: s.status === "RUNNING" && ['stale', 'unknown'].includes(s.health) ? (s.health === 'stale' ? 'STALE' : 'UNKNOWN') : s.status, detail: [s.task || SEAT_PROGRAMS[s.id] || s.role, healthName(s.health)].filter(Boolean).join(' · '),
      color: ['stale', 'unknown'].includes(s.health) ? "#E0A43A" : s.status === "RUNNING" ? "#5B9BFF" : targetCluster.color
    });
  });

  traj.forEach(r => {
    clusters[2].nodes.push({
      label: r.experiment, kind: "exp", status: r.decision,
      detail: `${r.metric_key}=${r.metric_value} (${statusName(r.decision)})`,
      color: r.decision === "KEEP" ? "#FFF4D6" : "#C2412D",
      multiseed: r.returncode === 0 && Array.isArray(r.seeds) && r.seeds.length >= 2
    });
  });

  tree.forEach(t => {
    if (!clusters[2].nodes.some(n => n.label === t.name)) {
      clusters[2].nodes.push({
        label: t.name, kind: "branch", status: t.decision, detail: t.git_branch || "branch",
        color: t.decision === "LANDED" ? "#5B9BFF" : "#7FC8A0"
      });
    }
  });

  mapClusters = clusters;
  mapNodes = [];
  clusters.forEach(cl => {
    cl.nodes.forEach((n, i) => {
      const r = 18 + Math.sqrt(i + 1) * 20;
      const a = i * GOLDEN;
      mapNodes.push({
        ...n, cluster: cl.title,
        nx: cl.cx + Math.cos(a) * (r / 900),
        ny: cl.cy + Math.sin(a) * (r / 470),
        clx: cl.cx, cly: cl.cy, clColor: cl.color
      });
    });
  });

  drawMap();
}

function drawMap() {
  const c = document.getElementById("proofMap");
  if (!c) return;
  const dpr = window.devicePixelRatio || 1;
  const w = c.clientWidth || 1000, h = c.clientHeight || 470;
  c.width = w * dpr; c.height = h * dpr;
  const ctx = c.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);

  const q = (document.getElementById("mapSearch")?.value || "").trim().toLowerCase();
  const matches = n => !q || `${n.label} ${n.detail || ''} ${statusName(n.status)} ${n.status || ''}`.toLowerCase().includes(q);
  document.getElementById("mapList").innerHTML = mapNodes.filter(matches).map(n =>
    `<div style="padding:7px 0;border-bottom:1px solid #262C3A;"><strong>${esc(n.label)}</strong> · ${esc(statusName(n.status))}<br>${esc(n.detail || '')}</div>`
  ).join("") || "Không có nút phù hợp với bộ lọc.";
  ctx.save();
  ctx.translate(w/2 + mapCam.x, h/2 + mapCam.y);
  ctx.scale(mapCam.scale, mapCam.scale);
  ctx.translate(-w/2, -h/2);

  // Cluster halos & labels
  const seenCl = new Map();
  mapNodes.forEach(n => {
    if (!seenCl.has(n.cluster)) seenCl.set(n.cluster, { x: n.clx*w, y: n.cly*h, color: n.clColor });
  });

  seenCl.forEach((cl, title) => {
    const grad = ctx.createRadialGradient(cl.x, cl.y, 4, cl.x, cl.y, 110);
    grad.addColorStop(0, cl.color + "26");
    grad.addColorStop(1, "transparent");
    ctx.fillStyle = grad;
    ctx.beginPath(); ctx.arc(cl.x, cl.y, 110, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = cl.color;
    ctx.font = "600 10.5px 'JetBrains Mono', monospace";
    ctx.textAlign = "center";
    ctx.fillText(title, cl.x, cl.y + 84);
  });

  mapNodes.forEach(n => {
    const px = n.nx * w, py = n.ny * h;
    n._sx = (px - w/2) * mapCam.scale + w/2 + mapCam.x;
    n._sy = (py - h/2) * mapCam.scale + h/2 + mapCam.y;
    const match = matches(n);
    ctx.globalAlpha = match ? 0.95 : 0.16;

    if (n.multiseed || n.status === "RUNNING") {
      ctx.strokeStyle = "#5B9BFF";
      ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.arc(px, py, 7.5, 0, Math.PI*2); ctx.stroke();
    }
    if (["PENDING", "IDLE", "MISSING"].includes(n.status)) {
      ctx.save();
      ctx.setLineDash([2, 2]);
      ctx.strokeStyle = "#64748B";
      ctx.lineWidth = 1.1;
      ctx.beginPath(); ctx.arc(px, py, 3.6, 0, Math.PI*2); ctx.stroke();
      ctx.restore();
    } else {
      ctx.fillStyle = n.color;
      ctx.beginPath(); ctx.arc(px, py, n.kind === "exp" ? 4.4 : 3.4, 0, Math.PI*2); ctx.fill();
    }
  });
  ctx.restore();
}

function zoomMap(factor) { mapCam.scale = Math.max(0.5, Math.min(4.0, mapCam.scale * factor)); drawMap(); }
function resetMap() { mapCam = { x: 0, y: 0, scale: 1 }; drawMap(); }

function initMapInteractions() {
  const c = document.getElementById("proofMap");
  const tip = document.getElementById("mapTooltip");
  if (!c) return;
  c.addEventListener("mousedown", e => { dragState = { x: e.clientX - mapCam.x, y: e.clientY - mapCam.y }; });
  window.addEventListener("mouseup", () => { dragState = null; });
  c.addEventListener("mousemove", e => {
    const rect = c.getBoundingClientRect();
    if (dragState) {
      mapCam.x = e.clientX - dragState.x;
      mapCam.y = e.clientY - dragState.y;
      drawMap();
      return;
    }
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    const hit = mapNodes.find(n => Math.hypot((n._sx || 0) - mx, (n._sy || 0) - my) < 10);
    if (hit) {
      tip.style.display = "block";
      tip.style.left = Math.min(rect.width - 230, mx + 12) + "px";
      tip.style.top = Math.max(8, my - 12) + "px";
      tip.innerHTML = `<strong>${esc(hit.label)}</strong><div style="color:#94A3B8;margin-top:2px;">${esc(hit.detail)}</div>`;
    } else {
      tip.style.display = "none";
    }
  });
}

async function fetchLog() {
  const requestId = ++logRequestId;
  const sel = document.getElementById("logSelect");
  const exp = sel.value;
  if (demoMode) { document.getElementById("logBox").textContent = "Mô phỏng không đọc nhật ký thật."; return; }
  if (!exp) { document.getElementById("logBox").textContent = "(chưa có lần chạy thí nghiệm)"; return; }
  try {
    const res = await fetch(`/api/log?exp=${encodeURIComponent(exp)}`);
    if (!res.ok) throw new Error("Không tải được nhật ký thí nghiệm.");
    const data = await res.json();
    if (requestId !== logRequestId || demoMode || sel.value !== exp) return;
    document.getElementById("logBox").textContent = data.text || "(nhật ký trống)";
  } catch (e) {
    if (requestId === logRequestId && !demoMode) document.getElementById("logBox").textContent = e.message;
  }
}

function renderAll(snap) {
  lastSnap = snap;
  const traj = snap.trajectory || [];
  const seats = Object.values((snap.fleet && snap.fleet.seats) || {});
  const activeSeats = seats.filter(s => s.status === "RUNNING").length;
  const keptN = traj.filter(r => r.decision === "KEEP").length;
  const discN = traj.filter(r => r.decision === "DISCARD").length;
  const debN = ((snap.debate && snap.debate.rounds) || []).length;

  renderTopAndHero(snap);
  renderOperations(snap);
  renderWhispersAndHub(snap);
  renderOrganism(snap);
  renderLeaderboard((lbMode === "keep" ? snap.leaderboard_kept : snap.leaderboard) || traj, snap.state || {});
  renderDesk(snap);
  renderRace(snap);
  buildMapNodes(snap);

  document.getElementById("mapHeadline").textContent =
    `${keptN} lần chạy được giữ lại trong ${traj.length} lần hiển thị. ${activeSeats} agent có trạng thái đang chạy.`;

  document.getElementById("sumKeep").textContent = String(snap.run_summary?.kept ?? keptN);
  document.getElementById("sumDiscard").textContent = String(snap.run_summary?.discarded ?? discN);
  document.getElementById("sumDebate").textContent = String(debN);
  document.getElementById("findingsBox").textContent = snap.findings || "(chưa có nội dung)";
  document.getElementById("footMeta").textContent = snap.ts ? `Cập nhật dữ liệu: ${new Date(snap.ts).toLocaleString('vi-VN')}` : "Chưa có thời điểm cập nhật";

  const sel = document.getElementById("logSelect");
  const prev = sel.value;
  const expNames = [...new Set([...(snap.log_experiments || []), ...traj.map(r => r.experiment).filter(Boolean)])].reverse();
  const options = expNames.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  if (sel.innerHTML !== options) sel.innerHTML = options;
  if (prev && expNames.includes(prev)) sel.value = prev;
  fetchLog();
  refreshPanelsIfChanged(snap);
}

function connectStream() {
  const lbl = document.getElementById("liveStatusLabel");
  const es = new EventSource("/api/stream");
  es.onopen = () => {
    document.querySelectorAll(".live-dot").forEach(el => el.classList.remove("offline"));
    lbl.textContent = "ĐÃ KẾT NỐI";
  };
  es.onmessage = (ev) => {
    try {
      liveSnap = JSON.parse(ev.data);
      if (!demoMode) renderAll(liveSnap);
    } catch (e) { showNotice("Không đọc được bản cập nhật từ máy chủ.", true); }
  };
  es.onerror = () => {
    document.querySelectorAll(".live-dot").forEach(el => el.classList.add("offline"));
    lbl.textContent = "ĐANG KẾT NỐI LẠI";
  };
}

initMapInteractions();
document.addEventListener("click", e => {
  const evidence = e.target.closest("button[data-evidence]");
  const run = e.target.closest("button[data-run]");
  const inspect = e.target.closest("button[data-inspect-agent]");
  if (evidence) openEvidence(evidence.dataset.evidence);
  else if (run) openRun(run.dataset.run);
  else if (inspect) openAgentInspector(inspect.dataset.inspectAgent, inspect.dataset.inspectKey || "");
});
document.getElementById("mapDetails").addEventListener("toggle", () => { if (lastSnap) drawMap(); });
document.getElementById("evidenceDialog").addEventListener("close", () => { evidenceRequest++; evidenceState = null; });
document.getElementById("runDialog").addEventListener("close", () => { runRequest++; });
document.getElementById("agentDialog").addEventListener("close", () => { agentInspectorRequest++; });
document.getElementById("organismCanvas").addEventListener("click", e => {
  const card = e.target.closest("button[data-seat]");
  if (card) toggleSeatFocus(card.dataset.seat);
});
document.getElementById("organismCanvas").addEventListener("dblclick", e => {
  const card = e.target.closest("button[data-seat]");
  if (card) openAgentInspector(card.dataset.seat);
});
window.addEventListener("resize", () => {
  if (lastSnap) { renderOrganism(lastSnap); drawMap(); }
});
refreshSnapshot();
if (new URLSearchParams(location.search).get("demo") === "1") toggleDemo();
setInterval(() => { if (!document.hidden) fetchLog(); }, 2500);
connectStream();
</script>
</body>
</html>
"""
