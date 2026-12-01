"""PequalNp-authentic editorial + Hub Organism + Golden-Spiral Proof Map UI."""

from __future__ import annotations

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CV = Opt ? — Live Agent Fleet</title>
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
    height: 54px;
  }
  .brand-mark {
    font-family: var(--serif); font-style: italic; font-size: 1.3rem; font-weight: 400;
    color: var(--ink); text-decoration: none; letter-spacing: -0.01em;
    display: flex; align-items: center; gap: 10px;
  }
  .nav-links { display: flex; align-items: center; gap: 20px; font-size: 0.875rem; color: var(--ink-2); }
  .nav-links a { color: inherit; text-decoration: none; transition: color 0.15s; }
  .nav-links a:hover { color: var(--ink); }
  .nav-actions { display: flex; align-items: center; gap: 8px; }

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

  /* Breaking Ticker */
  .ticker {
    background: var(--dark-ticker); color: #ECE8DF;
    border-bottom: 1px solid #2A2925;
    font-size: 0.83rem;
  }
  .ticker-inner {
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
    padding: 9px 24px;
  }
  .ticker-msg { display: flex; align-items: baseline; gap: 8px; flex: 1; min-width: 0; }
  .ticker-tag { color: var(--amber-glow); font-weight: 600; white-space: nowrap; }
  .ticker-text { color: #E5E0D5; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .ticker-meta {
    display: flex; align-items: center; gap: 12px; white-space: nowrap;
    font-family: var(--mono); font-size: 0.74rem; color: var(--meta);
  }
  .ticker-meta a { color: #F6F4EF; text-decoration: underline; text-underline-offset: 3px; font-family: var(--sans); font-size: 0.8rem; }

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

  /* Split Hero */
  .hero {
    display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 40px;
    padding: 18px 0 42px; border-bottom: 1px solid var(--rule);
  }
  @media (max-width: 960px) { .hero { grid-template-columns: 1fr; gap: 28px; } }

  h1.display {
    font-family: var(--serif); font-weight: 400;
    font-size: clamp(46px, 5.4vw, 74px);
    line-height: 1.02; letter-spacing: -0.025em; color: var(--ink);
  }
  .display-sub {
    font-family: var(--serif); font-style: italic; font-weight: 400;
    font-size: clamp(24px, 2.5vw, 34px); color: var(--muted); margin-top: 8px;
  }
  .hero-lead {
    margin-top: 18px; font-size: 1rem; color: var(--ink-2); max-width: 560px;
  }
  .hero-stats {
    margin-top: 20px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    font-family: var(--mono); font-size: 0.82rem; color: var(--ink-2);
  }
  .hero-stats strong { font-size: 0.96rem; color: var(--ink); }
  .hero-cta { margin-top: 22px; display: flex; flex-wrap: wrap; gap: 10px; }

  /* Whispers + Mini Map */
  .whispers-head {
    display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px;
    font-family: var(--mono); font-size: 0.72rem; letter-spacing: 0.06em; color: var(--muted);
  }
  .whispers-head a { font-family: var(--sans); font-size: 0.8rem; color: var(--ink); text-decoration: underline; text-underline-offset: 3px; }
  .whispers-list { display: flex; flex-direction: column; gap: 8px; max-height: 220px; overflow-y: auto; padding-right: 4px; }
  .whisper-card {
    background: transparent; padding: 6px 2px; border-bottom: 1px solid var(--rule-soft);
  }
  .whisper-card:first-child {
    background: var(--raised); border: 1px solid var(--rule); border-radius: 10px; padding: 10px 12px;
  }
  .whisper-meta {
    display: flex; justify-content: space-between; font-family: var(--mono); font-size: 0.72rem; color: var(--meta);
  }
  .whisper-route { color: var(--ink); font-weight: 500; }
  .whisper-body { font-size: 0.82rem; color: var(--ink-2); margin-top: 3px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }

  .mini-map-wrap { margin-top: 16px; }
  .mini-map-box {
    position: relative; height: 140px; border-radius: 10px; overflow: hidden;
    background: radial-gradient(75% 75% at 40% 50%, #10141D 0%, #07080B 100%);
    border: 1px solid #1E232E;
  }
  canvas.mini-canvas { width: 100%; height: 100%; display: block; }
  .mini-map-label {
    position: absolute; left: 10px; bottom: 8px; font-family: var(--mono); font-size: 0.7rem; color: #D6D1C5;
    background: rgba(7, 8, 11, 0.75); padding: 2px 7px; border-radius: 5px;
  }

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
    position: relative; z-index: 3; width: 100%; height: 425px;
  }
  .hub-core {
    position: absolute; left: 50%; top: 48%; transform: translate(-50%, -50%);
    display: flex; flex-direction: column; align-items: center; z-index: 6;
  }
  .core-disc {
    width: 68px; height: 68px; border-radius: 50%;
    background: #1B1A17; color: #F6F4EF;
    border: 4px solid #FFFFFF;
    outline: 1px solid var(--rule-strong);
    display: flex; align-items: center; justify-content: center;
    font-family: var(--mono); font-size: 0.72rem; font-weight: 600; letter-spacing: 0.14em;
    box-shadow: 0 8px 28px rgba(27, 26, 23, 0.16);
  }
  .core-pill {
    margin-top: 8px; padding: 3px 10px; border-radius: 999px;
    background: var(--raised); border: 1px solid var(--rule);
    font-family: var(--mono); font-size: 0.68rem; color: var(--ink-2); white-space: nowrap;
  }

  .seat-card {
    position: absolute; width: 198px;
    background: var(--raised); border: 1px solid var(--rule); border-radius: 10px;
    padding: 9px 11px; z-index: 5; cursor: pointer;
    transition: border-color 0.18s, box-shadow 0.18s, transform 0.18s;
  }
  .seat-card:hover { border-color: var(--ink-2); transform: translateY(-1px); z-index: 8; }
  .seat-card.selected {
    border-color: var(--ink) !important;
    box-shadow: 0 6px 18px rgba(27, 26, 23, 0.14);
    z-index: 9;
  }
  .seat-card.RUNNING { border-color: var(--live-green); }
  .seat-card.ERROR { border-color: var(--red); background: #FFF9F8; }
  .seat-top { display: flex; align-items: center; gap: 6px; font-family: var(--mono); font-size: 0.76rem; font-weight: 600; color: var(--ink); }
  .prog-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  .seat-prog { font-size: 0.74rem; color: var(--muted); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .seat-state {
    display: block; margin-top: 4px; font-family: var(--mono); font-size: 0.68rem; color: var(--meta);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .seat-card.RUNNING .seat-state { color: var(--live-green); font-weight: 500; }
  .seat-card.ERROR .seat-state { color: var(--red); font-weight: 500; }

  /* Seat positions around central disc (8 seats) */
  .pos-0 { left: 50%; top: 4px; transform: translateX(-50%); } /* Coordinator */
  .pos-1 { left: 16px; top: 38px; }   /* Lit Reviewer */
  .pos-2 { left: 12px; top: 175px; }  /* Paper Analyst */
  .pos-3 { right: 16px; top: 38px; }  /* Method Theorist */
  .pos-4 { right: 12px; top: 175px; } /* Critic Gate */
  .pos-5 { right: 26px; bottom: 16px; } /* Codex Reviewer */
  .pos-6 { left: 50%; bottom: 6px; transform: translateX(-50%); } /* Experiment Coder */
  .pos-7 { left: 26px; bottom: 16px; } /* Paper Writer */

  @media (max-width: 720px) {
    .org-stage { height: auto; display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; padding-top: 8px; }
    .hub-core { position: static; transform: none; grid-column: 1 / -1; margin: 6px auto 12px; }
    .seat-card { position: static; width: 100%; transform: none !important; }
    svg.spokes-svg { display: none; }
  }

  /* Inside the Hub panel */
  .hub-panel {
    background: var(--raised); border: 1px solid var(--rule); border-radius: 14px;
    padding: 18px 20px; display: flex; flex-direction: column;
  }
  .hub-panel-head {
    display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;
  }
  .hub-panel-head h3 { font-family: var(--serif); font-weight: 400; font-size: 1.45rem; }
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
    display: inline-flex; background: var(--sunk-2); border: 1px solid var(--rule); border-radius: 8px; padding: 2px;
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
  .map-inset {
    position: absolute; right: 56px; bottom: 14px; z-index: 10;
    width: 164px; height: 94px; border-radius: 8px; overflow: hidden;
    background: rgba(7, 8, 11, 0.88); border: 1px solid #262E3E;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.45); pointer-events: none;
  }
  .map-inset canvas { width: 100%; height: 100%; display: block; }
  .map-controls {
    position: absolute; right: 16px; bottom: 14px; z-index: 10; display: flex; flex-direction: column; gap: 5px;
  }
  .map-btn {
    width: 32px; height: 32px; border-radius: 7px; border: 1px solid #2B3344;
    background: rgba(17, 21, 30, 0.9); color: #F6F4EF; font-family: var(--mono); cursor: pointer;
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
</style>
</head>
<body>

<header class="site-nav">
  <div class="container nav-inner">
    <a href="#" class="brand-mark">
      <span>CV = Opt ?</span>
      <span class="chip" id="navStage">intake</span>
    </a>
    <nav class="nav-links">
      <a href="#fleet">Fleet</a>
      <a href="#workspace">Desk</a>
      <a href="#race">The race</a>
      <a href="#map">Map</a>
      <a href="#logs">Logs</a>
    </nav>
    <div class="nav-actions">
      <button class="btn" onclick="triggerAction('demo_burst')">Demo Burst</button>
      <button class="btn" onclick="triggerAction('outer_eval')">Outer Eval</button>
      <button class="btn" onclick="triggerAction('report_html')">Export HTML</button>
      <button class="btn btn-dark" onclick="triggerAction('reset_fleet')">Reset Fleet</button>
    </div>
  </div>
</header>

<div class="ticker">
  <div class="container ticker-inner">
    <div class="ticker-msg">
      <span class="ticker-tag">Just in:</span>
      <span class="ticker-text" id="tickerText">Workspace initialized — awaiting first experiment or Claude Code hook event.</span>
    </div>
    <div class="ticker-meta">
      <span id="tickerAge">idle</span>
      <a href="#map">See the map &rarr;</a>
    </div>
  </div>
</div>

<div class="container">
  <div class="activity-strip">
    <div class="pill-bar">
      <span class="live-dot" id="liveDot"></span>
      <span><strong id="activeCountPill">0</strong> working on it now</span>
      <span class="divider-v"></span>
      <span id="liveStatusLabel">CONNECTING</span>
      <span class="divider-v"></span>
      <button class="copy-cmd" onclick="copyCmd()" title="Copy Claude launch command">Claude + Codex: <code>claude</code> &#x2398;</button>
    </div>
    <div class="status-chips" id="topChips"></div>
  </div>

  <div class="hero">
    <div>
      <h1 class="display" id="heroTitle">CV &amp; Opt Lab</h1>
      <div class="display-sub" id="heroSub">Researching live.</div>
      <p class="hero-lead" id="heroLead">
        Autonomous Computer Vision &amp; Optimization research fleet connecting Claude Code hooks, Codex CLI cross-debate, SHA-256 eval guard, and GPU experiment runners.
      </p>
      <div class="hero-stats">
        <span><strong id="statSessions">0</strong> runs so far</span>
        <span>&middot;</span>
        <span style="display:inline-flex;align-items:center;gap:6px;"><span class="live-dot" style="width:7px;height:7px;"></span><strong id="statActive">0</strong> lead agents working now</span>
        <span>&middot;</span>
        <span>best <strong id="statBest">n/a</strong></span>
      </div>
      <div class="hero-cta">
        <a href="#fleet" class="btn btn-dark" style="text-decoration:none;">Watch fleet live</a>
        <a href="#logs" class="btn" style="text-decoration:none;">Inspect findings &amp; logs</a>
      </div>
    </div>

    <div>
      <div class="whispers-head">
        <span><span class="live-dot" style="width:6px;height:6px;margin-right:5px;"></span>AGENTS TALKING &middot; LIVE</span>
        <a href="#fleet">Open the live fleet viewer &rarr;</a>
      </div>
      <div class="whispers-list" id="whispersList"></div>

      <div class="mini-map-wrap">
        <div class="whispers-head" style="margin-bottom:6px;">
          <span>Latest on the map</span>
          <a href="#map">Open the map &rarr;</a>
        </div>
        <div class="mini-map-box">
          <canvas id="miniMap" class="mini-canvas"></canvas>
          <div class="mini-map-label" id="miniMapLabel">Map ready</div>
        </div>
      </div>
    </div>
  </div>

  <!-- LIVE FLEET VIEWER (Hub Organism + Inside the Hub) -->
  <section class="band" id="fleet">
    <div class="sec-head">
      <div class="sec-title-wrap">
        <h2 class="sec-title">Live fleet viewer</h2>
        <span class="sec-sub"><span class="live-dot" style="width:7px;height:7px;"></span><span id="fleetUpdated">waiting for hooks</span></span>
      </div>
      <div class="sec-sub">
        <span id="fleetSummaryCounts">8 seats &middot; 0 events</span>
        <span>&middot;</span>
        <span class="sec-link" style="cursor:pointer;" onclick="triggerAction('demo_burst')">Trigger demo pulse &rarr;</span>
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
          <span class="hard-link-pill"><span class="hard-dot"></span><span id="hardLinkText">ACTIVE STAGE &middot; intake</span></span>
          <span id="worktreeBadge">git: main</span>
        </div>

        <div class="org-stage" id="orgStage">
          <div class="hub-core" id="hubCore">
            <div class="core-disc" id="coreDisc">GATE</div>
            <div class="core-pill" id="corePill">awaiting baseline</div>
          </div>
          <div id="seatLayer"></div>
        </div>
      </div>

      <div class="hub-panel">
        <div class="hub-panel-head">
          <h3>Inside the hub</h3>
          <div style="display:flex;align-items:center;gap:8px;">
            <button class="chip" id="hubFilterClear" style="display:none;cursor:pointer;" onclick="clearSeatFocus()"></button>
            <span class="chip checked"><span class="live-dot" style="width:6px;height:6px;"></span> LIVE</span>
          </div>
        </div>
        <div class="hub-feed" id="hubFeed"></div>
      </div>
    </div>
  </section>

  <!-- LEADERBOARD & THE DESK -->
  <section class="band" id="workspace">
    <div class="workspace-2col">
      <div>
        <div class="sub-head">
          <h3>Experiment leaderboard</h3>
          <div class="seg-tabs">
            <button class="seg-tab active" onclick="setLbMode('all', this)">All runs</button>
            <button class="seg-tab" onclick="setLbMode('keep', this)">Kept only</button>
          </div>
        </div>
        <div style="font-size:0.84rem;color:var(--muted);margin-bottom:10px;" id="lbSubline">0 experiments logged across all branches.</div>
        <div id="leaderboardBox"></div>
      </div>

      <div>
        <div class="sub-head">
          <h3>The desk</h3>
          <span class="chip" id="deskQueueCount">0 open gates</span>
        </div>
        <div style="font-size:0.84rem;color:var(--muted);margin-bottom:10px;">Pending pipeline gates, debate rounds, and verification tasks.</div>
        <div class="desk-list" id="deskBox"></div>
      </div>
    </div>
  </section>
</div>

<!-- DARK SECTION 1: THE RACE -->
<section class="dark-race" id="race">
  <div class="container">
    <div class="sec-head" style="margin-bottom:10px;">
      <h2 class="sec-title">The race</h2>
      <a href="#map" class="sec-link">Explore the proof map &rarr;</a>
    </div>
    <div style="font-size:0.85rem;color:#9CA3AF;">Six research fronts progressing from literature &amp; gap formulation to verified paper artifacts.</div>
    <div class="race-tracks" id="raceTracks"></div>
    <div style="margin-top:20px;font-family:var(--mono);font-size:0.74rem;color:#8A857A;display:flex;gap:18px;flex-wrap:wrap;">
      <span><span style="color:#FFF4D6;">&#9679;</span> checked rung</span>
      <span><span style="color:#F2B84B;">&#9675;</span> active frontier</span>
      <span><span style="color:#535C6E;">&#9676;</span> unchecked</span>
    </div>
  </div>
</section>

<!-- DARK SECTION 2: LIVING RESEARCH MAP -->
<section class="dark-map" id="map">
  <div class="container">
    <div class="map-header">
      <div class="map-headline" id="mapHeadline">0 units verified across research fronts. 0 active seats working open edges.</div>
      <div class="map-search">
        <span style="color:#8A857A;">&#x1F50D;</span>
        <input id="mapSearch" type="text" placeholder="Filter experiment, branch, or verdict..." oninput="drawMap()">
      </div>
    </div>
    <div class="map-stage">
      <canvas id="proofMap"></canvas>
      <div class="map-tooltip" id="mapTooltip"></div>
      <div class="map-legend">
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;background:#FFF4D6;display:inline-block;"></span> kept / checked</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;border:1px dashed #94A3B8;display:inline-block;"></span> active / pending</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;border:1.5px solid #C2412D;display:inline-block;"></span> discarded / NO-GO</span>
        <span class="leg-item"><span style="width:9px;height:9px;border-radius:50%;border:2px solid #5B9BFF;background:#5B9BFF;display:inline-block;"></span> multi-seed / landed</span>
      </div>
      <div class="map-inset"><canvas id="mapInset"></canvas></div>
      <div class="map-controls">
        <button class="map-btn" onclick="zoomMap(1.22)">+</button>
        <button class="map-btn" onclick="zoomMap(0.82)">&minus;</button>
        <button class="map-btn" onclick="resetMap()">Fit</button>
      </div>
    </div>
  </div>
</section>

<div class="container">
  <div class="summary-strip" id="summaryStrip">
    <div><div class="sum-num" id="sumKeep">0</div><div class="sum-lbl">experiments kept / verified</div></div>
    <div><div class="sum-num" id="sumDiscard">0</div><div class="sum-lbl">hypotheses refuted / discarded</div></div>
    <div><div class="sum-num" id="sumDebate">0</div><div class="sum-lbl">debate rounds &amp; critic checks</div></div>
  </div>

  <section class="band" id="logs" style="border-bottom:none;padding-bottom:24px;">
    <div class="workspace-2col">
      <div class="pre-card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h3 style="font-family:var(--serif);font-weight:400;font-size:1.4rem;">Experiment log tail</h3>
          <select id="logSelect" class="log-sel" onchange="fetchLog()"></select>
        </div>
        <pre class="pre-body" id="logBox">(no experiment log selected)</pre>
      </div>
      <div class="pre-card">
        <h3 style="font-family:var(--serif);font-weight:400;font-size:1.4rem;">Long-term memory (findings.md)</h3>
        <pre class="pre-body" id="findingsBox">(empty)</pre>
      </div>
    </div>
  </section>

  <footer class="site-foot">
    <div><span style="font-family:var(--serif);font-style:italic;font-size:1.05rem;color:var(--ink);">CV = Opt ?</span> &middot; Live Agent Fleet Viewer (Claude Code + Codex CLI + PyTorch Runner)</div>
    <div id="footMeta" style="font-family:var(--mono);">SSE /api/stream</div>
  </footer>
</div>

<script>
const STAGES = ["intake","lit_review","gap_analysis","method","critic_gate","baseline","experimenting","paper_writing","done"];
const SEAT_COLORS = {
  "coordinator": "#3D8A5E",
  "lit-reviewer": "#9A8F3C",
  "paper-analyst": "#E0A43A",
  "method-theorist": "#5F86AA",
  "critic-gate": "#C25A44",
  "experiment-coder": "#4E9A8A",
  "paper-writer": "#8B6BB0",
  "codex-reviewer": "#2B6FD6"
};
const SEAT_PROGRAMS = {
  "coordinator": "Orchestrator hub",
  "lit-reviewer": "Library & BibTeX",
  "paper-analyst": "Gap deconstruction",
  "method-theorist": "Formulation & proofs",
  "critic-gate": "Adversarial D1-D6",
  "experiment-coder": "PyTorch & GPU runs",
  "paper-writer": "LaTeX & figures",
  "codex-reviewer": "Cross-model audit"
};

let lastSnap = null;
let lbMode = "all";
let focusedSeat = null;
let mapCam = { x: 0, y: 0, scale: 1 };
let mapNodes = [];
let mapClusters = [];
let dragState = null;

function toggleSeatFocus(id) {
  focusedSeat = (focusedSeat === id) ? null : id;
  if (lastSnap) { renderWhispersAndHub(lastSnap); renderOrganism(lastSnap); }
}

function clearSeatFocus() {
  focusedSeat = null;
  if (lastSnap) { renderWhispersAndHub(lastSnap); renderOrganism(lastSnap); }
}

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

function relAge(iso) {
  if (!iso) return "idle";
  const sec = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 1000));
  if (isNaN(sec)) return iso;
  if (sec < 60) return `${sec} s ago`;
  if (sec < 3600) return `${Math.floor(sec/60)} min ago`;
  return `${Math.floor(sec/3600)} h ago`;
}

function setLbMode(m, el) {
  lbMode = m;
  document.querySelectorAll(".seg-tab").forEach(b => b.classList.remove("active"));
  if (el) el.classList.add("active");
  if (lastSnap) renderLeaderboard(lastSnap.trajectory || [], lastSnap.state || {});
}

function copyCmd() {
  navigator.clipboard?.writeText("claude").catch(() => {});
}

async function triggerAction(name) {
  try {
    await fetch("/api/action", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({action: name})
    });
    const snap = await (await fetch("/api/snapshot")).json();
    renderAll(snap);
  } catch (e) { console.error(e); }
}

function renderTopAndHero(snap) {
  const st = snap.state || {};
  const git = snap.git || {};
  const traj = snap.trajectory || [];
  const seats = Object.values((snap.fleet && snap.fleet.seats) || {});
  const running = seats.filter(s => s.status === "RUNNING");

  document.getElementById("navStage").textContent = st.stage || "intake";
  document.getElementById("activeCountPill").textContent = String(running.length);
  document.getElementById("statActive").textContent = String(running.length);
  document.getElementById("statSessions").textContent = String(traj.length);
  document.getElementById("statBest").textContent = st.best_value !== null && st.best_value !== undefined
    ? `${st.best_value} (${st.best_experiment || "-"})` : "n/a";

  document.getElementById("heroTitle").textContent = st.topic ? st.topic : "CV & Opt Research?";
  document.getElementById("heroSub").textContent = st.stage === "done" ? "Draft verified." : `Stage: ${st.stage || "intake"}.`;
  document.getElementById("hardLinkText").textContent = `ACTIVE STAGE · ${st.stage || "intake"}`;
  document.getElementById("worktreeBadge").textContent = `git: ${git.branch || "main"}@${git.head || "-"}`;

  // Core disc & ticker
  const bestTxt = st.best_value !== null && st.best_value !== undefined
    ? `accepted ${st.best_experiment} · ${st.target_metric || "metric"}=${st.best_value}`
    : (st.baseline_reproduced ? `baseline ${st.baseline_value}` : `stage: ${st.stage || "intake"}`);
  document.getElementById("corePill").textContent = bestTxt;
  document.getElementById("coreDisc").textContent = st.eval_locked ? "LOCKED" : "GATE";

  const latestEv = (snap.events || [])[0];
  if (latestEv) {
    document.getElementById("tickerText").textContent =
      `[${latestEv.agent}] ${latestEv.event_type}${latestEv.task ? " — " + latestEv.task : ""}${latestEv.detail ? " (" + latestEv.detail + ")" : ""}`;
    document.getElementById("tickerAge").textContent = relAge(latestEv.ts);
  }

  document.getElementById("topChips").innerHTML = [
    `<span class="chip ${st.eval_locked ? 'checked' : 'conjecture'}">${st.eval_locked ? 'Eval SHA-256 Locked' : 'Eval Unlocked'}</span>`,
    `<span class="chip ${st.gate_decision === 'GO' ? 'checked' : (st.gate_decision === 'NO-GO' ? 'refuted' : 'conjecture')}">Gate: ${esc(st.gate_decision)}</span>`,
    `<span class="chip ${st.multi_seed_verified ? 'blue' : ''}">${st.multi_seed_verified ? 'Multi-Seed Verified' : 'Single-Seed'}</span>`,
    `<span class="chip ${st.audit_status === 'passed' ? 'checked' : ''}">Audit: ${esc(st.audit_status)}</span>`
  ].join("");
}

function renderWhispersAndHub(snap) {
  const events = snap.events || [];
  const deb = snap.debate || {};
  const wEl = document.getElementById("whispersList");
  const hEl = document.getElementById("hubFeed");
  const clearBtn = document.getElementById("hubFilterClear");
  if (clearBtn) {
    if (focusedSeat) {
      clearBtn.style.display = "inline-flex";
      clearBtn.textContent = `× ${focusedSeat}`;
    } else {
      clearBtn.style.display = "none";
    }
  }

  const msgs = events.slice(0, 24);
  if (!msgs.length) {
    wEl.innerHTML = `<div class="whisper-card"><div class="whisper-body" style="color:var(--meta);">No live hook events yet. Run <code>claude</code> in this workspace or click Demo Burst.</div></div>`;
    hEl.innerHTML = `<div class="hub-msg"><div class="hub-quote" style="color:var(--meta);">Hub quiet — awaiting Claude Code hooks, Codex debate turns, or experiment runs.</div></div>`;
    return;
  }

  wEl.innerHTML = msgs.slice(0, 8).map(e => `
    <div class="whisper-card">
      <div class="whisper-meta">
        <span class="whisper-route">${esc(e.agent)} &rarr; ${esc(e.tool || "hub")}</span>
        <span>${esc(relAge(e.ts))}</span>
      </div>
      <div class="whisper-body">${esc(e.task || e.detail || e.event_type)}</div>
    </div>`).join("");

  const hubEvents = focusedSeat ? events.filter(e => e.agent === focusedSeat || (focusedSeat === "critic-gate" && String(e.agent).includes("critic")) || (focusedSeat === "codex-reviewer" && String(e.agent).includes("codex"))) : msgs;

  const debCards = (!focusedSeat || focusedSeat === "critic-gate" || focusedSeat === "codex-reviewer")
    ? (deb.rounds || []).slice().reverse().map(r => {
      const isGo = /VERDICT:\s*GO\b/i.test(r.critic_preview) && !/NO-GO/i.test(r.critic_preview);
      return `
        <div class="hub-msg">
          <div class="hub-msg-head">
            <span>codex/critic-gate &rarr; ${esc(r.target)} (Round ${esc(r.round)})</span>
            <span class="hub-msg-time">${esc(r.critic_file)}</span>
          </div>
          <div class="hub-quote">&ldquo;${esc(r.critic_preview.slice(0, 220))}&rdquo;</div>
          <div class="hub-tags">
            <span class="chip ${isGo ? 'checked' : 'refuted'}">${isGo ? 'Checked · GO' : 'Refuted · NO-GO'}</span>
            ${r.rebuttal_preview ? `<span class="chip blue">Rebuttal filed</span>` : ""}
          </div>
        </div>`;
    }).join("")
    : "";

  const evCards = hubEvents.slice(0, 12).map(e => {
    const stCls = e.status === "ERROR" ? "refuted" : (e.status === "RUNNING" ? "conjecture" : "checked");
    return `
      <div class="hub-msg">
        <div class="hub-msg-head">
          <span>${esc(e.agent)} &rarr; ${esc(e.event_type)}</span>
          <span class="hub-msg-time">${esc(relAge(e.ts))}</span>
        </div>
        <div class="hub-quote">${esc([e.task, e.detail].filter(Boolean).join(" — ") || e.tool || "event")}</div>
        <div class="hub-tags">
          <span class="chip ${stCls}">${esc(e.status || "LOG")}</span>
          ${e.tool ? `<span class="chip">${esc(e.tool)}</span>` : ""}
        </div>
      </div>`;
  }).join("");

  hEl.innerHTML = (debCards + evCards) || `<div class="hub-msg"><div class="hub-quote" style="color:var(--meta);">No recent events for <code>${esc(focusedSeat)}</code>. Click card again to show all.</div></div>`;
}

function renderOrganism(snap) {
  const fleet = snap.fleet || {};
  const seats = Object.values(fleet.seats || {});
  const totalEvents = seats.reduce((acc, s) => acc + Number(s.event_count || 0), 0);
  document.getElementById("fleetUpdated").textContent = fleet.updated_at ? `updated ${relAge(fleet.updated_at)}` : "waiting for hooks";
  document.getElementById("fleetSummaryCounts").textContent = `${seats.length} orchestrator seats · ${totalEvents} events`;

  const layer = document.getElementById("seatLayer");
  layer.innerHTML = seats.slice(0, 8).map((s, idx) => {
    const color = SEAT_COLORS[s.id] || "#6B665B";
    const statusTxt = s.status === "RUNNING"
      ? `● ${s.tool || s.task || "working"}`
      : (s.status === "ERROR" ? `✕ ${s.detail || "error"}` : `idle${s.event_count ? ` · ${s.event_count} ev` : ""}`);
    const selCls = focusedSeat === s.id ? "selected" : "";
    return `
      <div class="seat-card pos-${idx} ${esc(s.status || 'IDLE')} ${selCls}" data-seat="${esc(s.id)}" onclick="toggleSeatFocus('${esc(s.id)}')">
        <div class="seat-top">
          <span class="prog-dot" style="background:${color};"></span>
          <span>${esc(s.id)}</span>
        </div>
        <div class="seat-prog">${esc(SEAT_PROGRAMS[s.id] || s.role || "")}</div>
        <div class="seat-state" title="${esc(s.detail || s.task || '')}">${esc(statusTxt)}</div>
      </div>`;
  }).join("");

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
    const active = seat.status === "RUNNING" || focusedSeat === sid;
    const sw = focusedSeat === sid ? 3.2 : (seat.status === "RUNNING" ? 2.6 : 1.25);
    const op = focusedSeat === sid ? 0.98 : (seat.status === "RUNNING" ? 0.92 : 0.42);
    out += `<line x1="${cx}" y1="${cy}" x2="${sx}" y2="${sy}" stroke="${color}" stroke-width="${sw}" stroke-opacity="${op}"/>`;
    if (active) {
      out += `<circle r="3.5" fill="${color}"><animateMotion dur="1.4s" repeatCount="indefinite" path="M${sx},${sy} L${cx},${cy}"/></circle>`;
    }
  });
  svg.innerHTML = out;
}

function renderLeaderboard(traj, st) {
  let runs = traj.filter(r => typeof r.metric_value === "number");
  if (lbMode === "keep") runs = runs.filter(r => r.decision === "KEEP");
  const dir = st.direction || "maximize";
  runs.sort((a, b) => dir === "maximize" ? b.metric_value - a.metric_value : a.metric_value - b.metric_value);

  document.getElementById("lbSubline").textContent = `${traj.length} total run(s) recorded · sorting by ${st.target_metric || "metric"} (${dir}).`;
  const box = document.getElementById("leaderboardBox");
  if (!runs.length) {
    box.innerHTML = `<div class="desk-card" style="color:var(--muted);">No numeric runs recorded yet. Run <code>bin/exp_runner.py</code> to populate leaderboard.</div>`;
    return;
  }

  const maxV = Math.max(...runs.map(r => Math.abs(r.metric_value)), 1);
  box.innerHTML = runs.slice(0, 10).map((r, i) => {
    const kept = r.decision === "KEEP";
    const bars = Array.from({length: 7}, (_, k) => {
      const h = Math.max(20, Math.min(100, Math.round((Math.abs(r.metric_value) / maxV) * (55 + (k * 7)))));
      return `<span class="spark-bar" style="height:${h}%;background:${kept ? 'var(--blue)' : 'var(--meta)'}"></span>`;
    }).join("");
    const stdTxt = typeof r.metric_std === "number" ? ` ± ${r.metric_std.toFixed(2)}` : "";
    return `
      <div class="lb-row">
        <div class="lb-rank">${i + 1}</div>
        <div>
          <div class="lb-name">${esc(r.experiment)} <span class="chip ${kept ? 'checked' : 'refuted'}" style="padding:1px 6px;font-size:0.65rem;">${esc(r.decision)}</span></div>
          <div class="lb-sub">${esc((r.hypothesis || "").slice(0, 64))} &middot; ${esc(r.wall_sec || 0)}s</div>
        </div>
        <div class="lb-spark">${bars}</div>
        <div class="lb-val">${r.metric_value}${esc(stdTxt)}</div>
      </div>`;
  }).join("");
}

function renderDesk(snap) {
  const missing = snap.missing_gates || [];
  const treeNodes = Object.values((snap.tree && snap.tree.nodes) || {});
  const st = snap.state || {};
  document.getElementById("deskQueueCount").textContent = `${missing.length} pending gate(s) · ${treeNodes.length} branch(es)`;

  const cards = [];
  missing.forEach((m, idx) => {
    cards.push(`
      <div class="desk-card">
        <div class="desk-top">
          <div class="desk-chips">
            <span class="diff-pill diff-hard">gate</span>
            <span class="chip conjecture">${esc(st.stage || "intake")}</span>
          </div>
          <span style="font-family:var(--mono);font-size:0.72rem;color:var(--amber);">blocking</span>
        </div>
        <div class="desk-title">${esc(m)}</div>
        <div class="desk-foot"><span>Gate #${idx + 1}</span><span>orchestrator.py advance</span></div>
      </div>`);
  });

  treeNodes.slice().reverse().slice(0, 6).forEach(n => {
    const dec = n.decision || "ACTIVE";
    const diffCls = dec === "KEEP" || dec === "LANDED" ? "diff-warmup" : (dec === "ACTIVE" ? "diff-solid" : "diff-hard");
    cards.push(`
      <div class="desk-card">
        <div class="desk-top">
          <div class="desk-chips">
            <span class="diff-pill ${diffCls}">${esc(dec)}</span>
            <span class="chip">${esc(n.git_branch || "main")}</span>
          </div>
          <span style="font-family:var(--mono);font-size:0.72rem;color:var(--meta);">parent: ${esc(n.parent || "root")}</span>
        </div>
        <div class="desk-title">${esc(n.name)}: ${esc(n.hypothesis || "(no hypothesis)")}</div>
        <div class="desk-foot"><span>metric=${esc(n.metric_value ?? "n/a")}</span><span>${esc(relAge(n.updated_at))}</span></div>
      </div>`);
  });

  if (!cards.length) {
    cards.push(`<div class="desk-card"><div class="desk-title" style="color:var(--checked-ink);">All exit gates satisfied for stage <code>${esc(st.stage)}</code>. Ready for <code>orchestrator.py advance</code>.</div></div>`);
  }
  document.getElementById("deskBox").innerHTML = cards.join("");
}

function renderRace(snap) {
  const st = snap.state || {};
  const curIdx = Math.max(0, STAGES.indexOf(st.stage || "intake"));
  const tracks = [
    { name: "Literature & BibTeX", minIdx: 1, total: 6, note: st.seed_paper ? "verified BibTeX" : "awaiting seed" },
    { name: "Gap deconstruction", minIdx: 2, total: 8, note: curIdx >= 2 ? "gaps mapped" : "pending" },
    { name: "Method & math proofs", minIdx: 3, total: 10, note: curIdx >= 3 ? "proposal ready" : "pending" },
    { name: "Critic gate & debate", minIdx: 4, total: 6, note: `gate ${st.gate_decision || "pending"}` },
    { name: "Baseline & GPU sweeps", minIdx: 6, total: 12, note: st.baseline_reproduced ? `best=${st.best_value}` : "baseline pending" },
    { name: "Paper & audit gate", minIdx: 8, total: 8, note: `audit ${st.audit_status || "pending"}` }
  ];

  document.getElementById("raceTracks").innerHTML = tracks.map(tr => {
    const done = curIdx > tr.minIdx || st.stage === "done";
    const active = curIdx === tr.minIdx && st.stage !== "done";
    const fillRatio = done ? 1 : (active ? 0.65 : (curIdx / Math.max(1, tr.minIdx)) * 0.35);
    const checkedCount = Math.round(fillRatio * tr.total);
    const rungs = Array.from({length: tr.total}, (_, i) => {
      if (i === tr.total - 1) return `<span class="rung target ${done ? 'reached' : (active ? 'active-front' : '')}"></span>`;
      if (active && i === checkedCount) return `<span class="rung active"></span>`;
      return `<span class="rung ${i < checkedCount ? 'checked' : ''}"></span>`;
    }).join("");
    return `
      <div class="race-row">
        <div class="race-label">${esc(tr.name)}</div>
        <div class="race-chain">
          <div class="race-line"></div>
          <div class="race-line-fill" style="width:${Math.round(fillRatio * 96)}%;"></div>
          <div class="race-dots">${rungs}</div>
        </div>
        <div class="race-meta ${done ? 'done' : ''}">${esc(tr.note)}</div>
      </div>`;
  }).join("");
}

function buildMapNodes(snap) {
  const traj = snap.trajectory || [];
  const tree = Object.values((snap.tree && snap.tree.nodes) || {});
  const seats = Object.values((snap.fleet && snap.fleet.seats) || {});
  const GOLDEN = Math.PI * (3 - Math.sqrt(5));

  const clusters = [
    { id: "lit", title: "LITERATURE", cx: 0.22, cy: 0.36, color: "#E8907A", nodes: [] },
    { id: "method", title: "METHOD & PROOFS", cx: 0.56, cy: 0.28, color: "#8FB0D6", nodes: [] },
    { id: "exp", title: "EXPERIMENTS", cx: 0.48, cy: 0.66, color: "#7FC8A0", nodes: [] },
    { id: "critic", title: "DEBATE & CRITIC", cx: 0.72, cy: 0.60, color: "#B79AE0", nodes: [] },
    { id: "paper", title: "PAPER & AUDIT", cx: 0.82, cy: 0.20, color: "#F0C978", nodes: [] }
  ];

  const st = snap.state || {};
  const stageIdx = Math.max(0, STAGES.indexOf(st.stage || "intake"));
  const artifacts = [
    { cl: 0, label: "literature/references.bib", minIdx: 1, detail: st.seed_paper || "BibTeX citations" },
    { cl: 0, label: "literature/gap_analysis.md", minIdx: 2, detail: "Gap & hypotheses taxonomy" },
    { cl: 1, label: "method/proposal.md", minIdx: 3, detail: "Problem formulation & method" },
    { cl: 1, label: "method/math_proofs.md", minIdx: 3, detail: "Convergence & bounds" },
    { cl: 1, label: "eval_guard SHA-256", minIdx: 5, detail: st.eval_locked ? "Locked" : "Unlocked" },
    { cl: 2, label: "experiments/baseline", minIdx: 6, detail: st.baseline_reproduced ? `baseline=${st.baseline_value}` : "Baseline pending" },
    { cl: 3, label: "method/critic_review.md", minIdx: 4, detail: `Gate: ${st.gate_decision || "pending"}` },
    { cl: 3, label: "codex D1-D6 rebuttal", minIdx: 4, detail: "Cross-model audit loop" },
    { cl: 4, label: "paper/main.tex", minIdx: 7, detail: "LaTeX manuscript" },
    { cl: 4, label: "paper_audit.py gate", minIdx: 8, detail: `Audit: ${st.audit_status || "pending"}` }
  ];
  artifacts.forEach(a => {
    const done = stageIdx >= a.minIdx || (a.label === "eval_guard SHA-256" && st.eval_locked);
    clusters[a.cl].nodes.push({
      label: a.label, kind: "milestone", status: done ? "DONE" : "PENDING", detail: a.detail,
      color: done ? "#FFF4D6" : "#64748B"
    });
  });

  // Populate nodes from seats + trajectory + tree
  seats.forEach(s => {
    const targetCluster = s.id.includes("lit") || s.id.includes("analyst") ? clusters[0]
      : (s.id.includes("method") ? clusters[1]
      : (s.id.includes("critic") || s.id.includes("codex") ? clusters[3]
      : (s.id.includes("paper") ? clusters[4] : clusters[2])));
    targetCluster.nodes.push({
      label: s.id, kind: "seat", status: s.status, detail: s.task || s.role,
      color: s.status === "RUNNING" ? "#5B9BFF" : targetCluster.color
    });
  });

  traj.forEach(r => {
    clusters[2].nodes.push({
      label: r.experiment, kind: "exp", status: r.decision,
      detail: `${r.metric_key}=${r.metric_value} (${r.decision})`,
      color: r.decision === "KEEP" ? "#FFF4D6" : "#C2412D",
      multiseed: Array.isArray(r.seeds) && r.seeds.length >= 2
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

  drawMiniMap(clusters);
  drawMap();
}

function drawMiniMap(clusters) {
  const c = document.getElementById("miniMap");
  if (!c) return;
  const dpr = window.devicePixelRatio || 1;
  const w = c.clientWidth || 380, h = c.clientHeight || 140;
  c.width = w * dpr; c.height = h * dpr;
  const ctx = c.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);

  clusters.forEach(cl => {
    const grad = ctx.createRadialGradient(cl.cx*w, cl.cy*h, 2, cl.cx*w, cl.cy*h, 42);
    grad.addColorStop(0, cl.color + "55");
    grad.addColorStop(1, "transparent");
    ctx.fillStyle = grad;
    ctx.beginPath(); ctx.arc(cl.cx*w, cl.cy*h, 42, 0, Math.PI*2); ctx.fill();
  });

  mapNodes.forEach(n => {
    ctx.fillStyle = n.color;
    ctx.beginPath();
    ctx.arc(n.nx * w, n.ny * h, n.kind === "exp" ? 2.6 : 2.0, 0, Math.PI * 2);
    ctx.fill();
  });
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
  ctx.save();
  ctx.translate(w/2 + mapCam.x, h/2 + mapCam.y);
  ctx.scale(mapCam.scale, mapCam.scale);
  ctx.translate(-w/2, -h/2);

  // Cluster halos & labels
  const seenCl = new Map();
  mapNodes.forEach(n => {
    if (!seenCl.has(n.cluster)) seenCl.set(n.cluster, { x: n.clx*w, y: n.cly*h, color: n.clColor });
  });
  // Cross-cluster links
  const clArr = Array.from(seenCl.values());
  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  ctx.lineWidth = 1;
  for (let i = 0; i < clArr.length - 1; i++) {
    ctx.beginPath();
    ctx.moveTo(clArr[i].x, clArr[i].y);
    ctx.lineTo(clArr[i+1].x, clArr[i+1].y);
    ctx.stroke();
  }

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
    const match = !q || n.label.toLowerCase().includes(q) || (n.detail || "").toLowerCase().includes(q);
    ctx.globalAlpha = match ? 0.95 : 0.16;

    if (n.multiseed || n.status === "RUNNING") {
      ctx.strokeStyle = "#5B9BFF";
      ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.arc(px, py, 7.5, 0, Math.PI*2); ctx.stroke();
    }
    if (n.status === "PENDING") {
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
  drawMapInset(w, h);
}

function drawMapInset(mainW, mainH) {
  const ic = document.getElementById("mapInset");
  if (!ic) return;
  const dpr = window.devicePixelRatio || 1;
  const w = ic.clientWidth || 164, h = ic.clientHeight || 94;
  ic.width = w * dpr; ic.height = h * dpr;
  const ctx = ic.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);

  (mapClusters || []).forEach(cl => {
    const grad = ctx.createRadialGradient(cl.cx*w, cl.cy*h, 1, cl.cx*w, cl.cy*h, 24);
    grad.addColorStop(0, cl.color + "44");
    grad.addColorStop(1, "transparent");
    ctx.fillStyle = grad;
    ctx.beginPath(); ctx.arc(cl.cx*w, cl.cy*h, 24, 0, Math.PI*2); ctx.fill();
  });

  mapNodes.forEach(n => {
    ctx.fillStyle = n.status === "PENDING" ? "#475569" : n.color;
    ctx.beginPath();
    ctx.arc(n.nx * w, n.ny * h, 1.5, 0, Math.PI*2);
    ctx.fill();
  });

  const vw = w / mapCam.scale;
  const vh = h / mapCam.scale;
  const vx = (w - vw) / 2 - (mapCam.x / Math.max(1, mainW * mapCam.scale)) * w;
  const vy = (h - vh) / 2 - (mapCam.y / Math.max(1, mainH * mapCam.scale)) * h;
  ctx.strokeStyle = "rgba(246, 244, 239, 0.45)";
  ctx.lineWidth = 1;
  ctx.strokeRect(Math.max(1, vx), Math.max(1, vy), Math.min(w - 2, vw), Math.min(h - 2, vh));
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
  lastSnap = snap;
  const traj = snap.trajectory || [];
  const seats = Object.values((snap.fleet && snap.fleet.seats) || {});
  const activeSeats = seats.filter(s => s.status === "RUNNING").length;
  const keptN = traj.filter(r => r.decision === "KEEP").length;
  const discN = traj.length - keptN;
  const debN = ((snap.debate && snap.debate.rounds) || []).length;

  renderTopAndHero(snap);
  renderWhispersAndHub(snap);
  renderOrganism(snap);
  renderLeaderboard(traj, snap.state || {});
  renderDesk(snap);
  renderRace(snap);
  buildMapNodes(snap);

  document.getElementById("mapHeadline").textContent =
    `${keptN} verified result(s) across ${traj.length} total run(s). ${activeSeats} active seat(s) working the open edges.`;
  document.getElementById("miniMapLabel").textContent =
    traj.length ? `${traj[traj.length-1].experiment} · ${traj[traj.length-1].decision}` : "Map ready";

  document.getElementById("sumKeep").textContent = String(keptN);
  document.getElementById("sumDiscard").textContent = String(discN);
  document.getElementById("sumDebate").textContent = String(debN);
  document.getElementById("findingsBox").textContent = snap.findings || "(empty)";

  const sel = document.getElementById("logSelect");
  const prev = sel.value;
  const expNames = [...new Set(traj.map(r => r.experiment).filter(Boolean))].reverse();
  sel.innerHTML = expNames.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  if (prev && expNames.includes(prev)) sel.value = prev;
  fetchLog();
}

function connectStream() {
  const dot = document.getElementById("liveDot");
  const lbl = document.getElementById("liveStatusLabel");
  const es = new EventSource("/api/stream");
  es.onopen = () => { dot.classList.remove("offline"); lbl.textContent = "LIVE STREAM"; };
  es.onmessage = (ev) => {
    try { renderAll(JSON.parse(ev.data)); } catch (e) { console.error(e); }
  };
  es.onerror = () => {
    dot.classList.add("offline");
    lbl.textContent = "RECONNECTING";
  };
}

initMapInteractions();
window.addEventListener("resize", () => { if (lastSnap) renderOrganism(lastSnap); });
fetch("/api/snapshot").then(r => r.json()).then(renderAll).catch(console.error);
connectStream();
</script>
</body>
</html>
"""
