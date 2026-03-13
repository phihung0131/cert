#!/usr/bin/env python3
"""
Quiz Generator: Merges multiple dumps_*.json files into a single beautiful HTML quiz app.
Usage: python generate_quiz.py [--folder FOLDER] [--output OUTPUT]
"""

import json
import glob
import os
import argparse


def load_questions(folder: str) -> list:
    pattern = os.path.join(folder, "dumps_*.json")
    files = sorted(glob.glob(pattern))

    if not files:
        print(f"⚠️  No dumps_*.json files found in '{folder}'")
        return []

    all_questions = []
    seen_qids = set()

    for filepath in files:
        print(f"📂 Loading: {filepath}")
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                for q in data:
                    qid = q.get("qid", "")
                    if qid and qid in seen_qids:
                        print(f"   ⚠️  Duplicate qid '{qid}' skipped.")
                        continue
                    if qid:
                        seen_qids.add(qid)
                    all_questions.append(q)
                print(f"   ✅ {len(data)} questions loaded")
            else:
                print(f"   ❌ Expected a JSON array, skipping.")
        except Exception as e:
            print(f"   ❌ Error reading {filepath}: {e}")

    print(f"\n✨ Total questions merged: {len(all_questions)}")
    return all_questions


def build_html(questions: list) -> str:
    questions_json = json.dumps(questions, ensure_ascii=False)
    total = len(questions)

    return """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Quiz &middot; """ + str(total) + """ Questions</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #0d0f14;
    --surface: #161921;
    --surface2: #1e2330;
    --border: #2a3045;
    --accent: #6ee7b7;
    --accent2: #38bdf8;
    --danger: #f87171;
    --text: #e8eaf0;
    --text-dim: #7a849e;
    --correct-bg: #064e3b;
    --correct-border: #6ee7b7;
    --wrong-bg: #450a0a;
    --wrong-border: #f87171;
    --radius: 12px;
    --radius-sm: 8px;
    --sidebar-w: 260px;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  html, body {
    height: 100%;
  }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'DM Sans', sans-serif;
    font-size: 15px;
    line-height: 1.65;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  body::before {
    content: '';
    position: fixed; inset: 0; z-index: 0;
    background-image:
      linear-gradient(rgba(110,231,183,.03) 1px, transparent 1px),
      linear-gradient(90deg, rgba(110,231,183,.03) 1px, transparent 1px);
    background-size: 40px 40px;
    pointer-events: none;
  }

  /* HEADER */
  header {
    flex-shrink: 0;
    z-index: 200;
    background: rgba(13,15,20,.97);
    border-bottom: 1px solid var(--border);
    padding: 0 20px;
    display: flex; align-items: center; justify-content: space-between;
    height: 56px;
  }
  .logo {
    font-family: 'Syne', sans-serif;
    font-weight: 800; font-size: 18px;
    color: var(--accent); letter-spacing: -.02em;
  }
  .logo span { color: var(--text-dim); font-weight: 400; }

  .header-right { display: flex; align-items: center; gap: 10px; }
  .stat-pill {
    font-size: 12px; font-family: 'Syne', sans-serif; font-weight: 600;
    padding: 3px 10px; border-radius: 20px; border: 1px solid var(--border);
    background: var(--surface2);
  }
  .stat-pill.c { color: var(--accent); border-color: var(--correct-border); }
  .stat-pill.w { color: var(--danger); border-color: var(--wrong-border); }

  .btn {
    padding: 7px 14px; border-radius: var(--radius-sm);
    font-size: 12px; font-family: 'Syne', sans-serif; font-weight: 600;
    cursor: pointer; border: 1px solid transparent; transition: all .18s;
  }
  .btn-ghost { background: var(--surface2); border-color: var(--border); color: var(--text-dim); }
  .btn-ghost:hover { border-color: var(--accent2); color: var(--accent2); }
  .btn-danger { background: transparent; border-color: var(--danger); color: var(--danger); }
  .btn-danger:hover { background: var(--wrong-bg); }
  .btn-sidebar {
    background: var(--surface2); border: 1px solid var(--border);
    color: var(--text-dim); width: 34px; height: 34px; padding: 0;
    display: flex; align-items: center; justify-content: center;
    border-radius: var(--radius-sm); cursor: pointer; transition: all .18s; font-size: 16px;
  }
  .btn-sidebar:hover { border-color: var(--accent2); color: var(--accent2); }

  /* PROGRESS */
  .progress-wrap {
    height: 3px; background: var(--border); flex-shrink: 0; z-index: 199;
  }
  .progress-bar {
    height: 100%;
    background: linear-gradient(90deg, var(--accent), var(--accent2));
    transition: width .4s ease;
  }

  /* BODY LAYOUT */
  .app-body {
    display: flex; flex: 1; position: relative; z-index: 1; overflow: hidden;
  }

  /* SIDEBAR */
  .sidebar {
    width: var(--sidebar-w);
    background: var(--surface);
    border-right: 1px solid var(--border);
    display: flex; flex-direction: column;
    flex-shrink: 0;
    transition: width .25s ease;
    overflow: hidden;
  }
  .sidebar.collapsed { width: 0; border-right: none; }

  .sidebar-inner {
    width: var(--sidebar-w);
    height: 100%;
    display: flex; flex-direction: column;
    overflow: hidden;
  }
  .sidebar-head {
    padding: 14px 16px 10px;
    border-bottom: 1px solid var(--border);
    font-family: 'Syne', sans-serif; font-size: 11px; font-weight: 700;
    color: var(--text-dim); letter-spacing: .08em; text-transform: uppercase;
    display: flex; justify-content: space-between; align-items: center;
    flex-shrink: 0;
  }
  .sidebar-filter {
    padding: 10px 12px;
    border-bottom: 1px solid var(--border);
    display: flex; gap: 6px; flex-shrink: 0;
  }
  .filter-chip {
    flex: 1; padding: 5px 4px; border-radius: 6px; font-size: 11px;
    font-family: 'Syne', sans-serif; font-weight: 600;
    background: var(--surface2); border: 1px solid var(--border);
    color: var(--text-dim); cursor: pointer; text-align: center; transition: all .15s;
  }
  .filter-chip:hover { border-color: var(--accent2); color: var(--accent2); }
  .filter-chip.active { background: var(--accent); color: #0d0f14; border-color: var(--accent); }

  .sidebar-list {
    overflow-y: auto; flex: 1; padding: 8px;
    display: grid; grid-template-columns: repeat(5, 1fr); gap: 5px;
    align-content: start;
  }
  .sidebar-list::-webkit-scrollbar { width: 4px; }
  .sidebar-list::-webkit-scrollbar-track { background: transparent; }
  .sidebar-list::-webkit-scrollbar-thumb { background: var(--border); border-radius: 2px; }

  .q-dot {
    aspect-ratio: 1; border-radius: 6px; border: 1px solid var(--border);
    background: var(--surface2);
    font-family: 'Syne', sans-serif; font-size: 10px; font-weight: 700;
    color: var(--text-dim); cursor: pointer;
    display: flex; align-items: center; justify-content: center;
    transition: all .15s;
  }
  .q-dot:hover { border-color: var(--accent2); color: var(--accent2); }
  .q-dot.active { border-color: var(--accent2); color: var(--accent2); background: rgba(56,189,248,.12); }
  .q-dot.correct { background: var(--correct-bg); border-color: var(--correct-border); color: var(--accent); }
  .q-dot.wrong   { background: var(--wrong-bg);   border-color: var(--wrong-border);   color: var(--danger); }
  .q-dot.hidden  { display: none; }

  /* MAIN */
  .main-wrap {
    flex: 1; overflow-y: auto; display: flex; flex-direction: column;
  }
  .main-wrap::-webkit-scrollbar { width: 6px; }
  .main-wrap::-webkit-scrollbar-track { background: var(--bg); }
  .main-wrap::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }

  main {
    max-width: 800px; width: 100%;
    margin: 0 auto;
    padding: 32px 28px 80px;
    flex: 1;
  }

  /* QUESTION CARD */
  .q-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    overflow: hidden;
    animation: fadeUp .25s ease both;
  }
  @keyframes fadeUp {
    from { opacity:0; transform:translateY(10px); }
    to   { opacity:1; transform:translateY(0); }
  }
  .q-card.answered-correct { border-color: var(--correct-border); }
  .q-card.answered-wrong   { border-color: var(--wrong-border); }

  .q-head {
    padding: 22px 24px 16px;
    display: flex; gap: 14px; align-items: flex-start;
    border-bottom: 1px solid var(--border);
  }
  .q-num {
    flex-shrink: 0; width: 32px; height: 32px; border-radius: 50%;
    background: var(--surface2); border: 1px solid var(--border);
    display: flex; align-items: center; justify-content: center;
    font-family: 'Syne', sans-serif; font-size: 12px; font-weight: 700;
    color: var(--text-dim); transition: all .2s;
  }
  .q-card.answered-correct .q-num { background: var(--correct-bg); border-color: var(--correct-border); color: var(--accent); }
  .q-card.answered-wrong   .q-num { background: var(--wrong-bg);   border-color: var(--wrong-border);   color: var(--danger); }

  .q-text { font-size: 15px; font-weight: 500; color: var(--text); flex: 1; padding-top: 5px; }

  /* OPTIONS */
  .q-options {
    padding: 18px 24px 6px;
    display: flex; flex-direction: column; gap: 9px;
  }
  .option {
    display: flex; align-items: center; gap: 12px;
    padding: 12px 16px; border-radius: var(--radius-sm);
    border: 1px solid var(--border); background: var(--surface2);
    cursor: pointer; transition: border-color .15s, background .15s;
    user-select: none;
  }
  .option:hover:not(.locked) { border-color: var(--accent2); background: rgba(56,189,248,.07); }

  .option-dot {
    width: 18px; height: 18px; flex-shrink: 0; border-radius: 50%;
    border: 2px solid var(--border); background: transparent; transition: all .15s;
    display: flex; align-items: center; justify-content: center;
  }
  .option-dot::after {
    content: ''; width: 8px; height: 8px; border-radius: 50%;
    background: transparent; transition: background .15s;
  }

  .option.reveal-correct {
    border-color: var(--correct-border) !important;
    background: var(--correct-bg) !important;
  }
  .option.reveal-correct .option-dot { border-color: var(--accent) !important; }
  .option.reveal-correct .option-dot::after { background: var(--accent) !important; }

  .option.reveal-wrong {
    border-color: var(--wrong-border) !important;
    background: var(--wrong-bg) !important;
  }
  .option.reveal-wrong .option-dot { border-color: var(--danger) !important; }
  .option.reveal-wrong .option-dot::after { background: var(--danger) !important; }

  .option.locked { cursor: default; }
  .option-label { font-size: 14px; color: var(--text); flex: 1; }
  .option-badge {
    font-size: 11px; font-family: 'Syne', sans-serif; font-weight: 700;
    padding: 2px 8px; border-radius: 4px; flex-shrink: 0;
  }
  .badge-correct { background: var(--correct-bg); color: var(--accent); border: 1px solid var(--correct-border); }
  .badge-wrong   { background: var(--wrong-bg);   color: var(--danger); border: 1px solid var(--wrong-border); }

  /* EXPLANATION */
  .reveal-btn {
    margin: 14px 24px 0;
    background: transparent; border: 1px dashed var(--border);
    color: var(--text-dim); border-radius: var(--radius-sm);
    padding: 8px 14px; font-size: 12px; cursor: pointer;
    transition: all .15s; display: flex; align-items: center;
    justify-content: center; gap: 6px; width: calc(100% - 48px);
  }
  .reveal-btn:hover { border-color: var(--accent2); color: var(--accent2); }

  .q-answer {
    display: none;
    margin: 12px 24px 0;
    padding: 16px; border-radius: var(--radius-sm);
    background: rgba(30,35,50,.7); border: 1px solid var(--border);
    font-size: 13.5px; color: var(--text-dim); line-height: 1.75;
  }
  .q-answer.visible { display: block; animation: fadeUp .2s ease; }
  .q-answer a { color: var(--accent2); }
  .q-answer b { color: var(--text); }
  .q-answer ul { padding-left: 18px; margin-top: 6px; }
  .q-answer li { margin-bottom: 4px; }

  /* NAV */
  .q-nav {
    padding: 18px 24px 22px;
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
  }
  .nav-btn {
    padding: 9px 20px; border-radius: var(--radius-sm);
    font-family: 'Syne', sans-serif; font-size: 13px; font-weight: 600;
    cursor: pointer; border: 1px solid var(--border);
    background: var(--surface2); color: var(--text-dim);
    transition: all .18s;
  }
  .nav-btn:hover { border-color: var(--accent2); color: var(--accent2); }
  .nav-btn:disabled { opacity: .3; pointer-events: none; }
  .nav-btn.primary { background: var(--accent); color: #0d0f14; border-color: var(--accent); }
  .nav-btn.primary:hover { opacity: .85; }
  .q-counter { font-family: 'Syne', sans-serif; font-size: 13px; color: var(--text-dim); }

  /* SCORE TOAST */
  #score-toast {
    position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%);
    background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--radius); padding: 16px 28px;
    font-family: 'Syne', sans-serif; font-size: 14px;
    box-shadow: 0 8px 40px rgba(0,0,0,.6);
    display: none; z-index: 300; text-align: center; min-width: 240px;
    animation: fadeUp .3s ease;
  }
  #score-toast.visible { display: block; }
  #score-toast .score-num { font-size: 32px; font-weight: 800; color: var(--accent); }

  @media(max-width:640px) {
    .sidebar { --sidebar-w: 200px; }
    main { padding: 20px 16px 60px; }
    .q-head, .q-options, .q-nav { padding-left: 16px; padding-right: 16px; }
    .reveal-btn { margin-left: 16px; margin-right: 16px; width: calc(100% - 32px); }
    .q-answer { margin-left: 16px; margin-right: 16px; }
  }
</style>
</head>
<body>

<header>
  <div style="display:flex;align-items:center;gap:10px">
    <button class="btn-sidebar" id="toggle-sidebar" onclick="toggleSidebar()" title="Toggle sidebar">&#9776;</button>
    <div class="logo">QUIZ<span>&middot;deck</span></div>
  </div>
  <div class="header-right">
    <span class="stat-pill c" id="hd-correct">&#10003; 0</span>
    <span class="stat-pill w" id="hd-wrong">&#10007; 0</span>
    <span class="stat-pill" id="hd-done" style="color:var(--text-dim)">0 / """ + str(total) + """</span>
    <button class="btn btn-ghost" onclick="showScore()">Score</button>
    <button class="btn btn-danger" onclick="resetAll()">&#8634; Reset</button>
  </div>
</header>

<div class="progress-wrap"><div class="progress-bar" id="progress-bar" style="width:0%"></div></div>

<div class="app-body">
  <div class="sidebar" id="sidebar">
    <div class="sidebar-inner">
      <div class="sidebar-head">
        <span>Questions</span>
        <span id="sb-count" style="font-weight:400;color:var(--text)">""" + str(total) + """</span>
      </div>
      <div class="sidebar-filter">
        <div class="filter-chip active" data-filter="all" onclick="setSbFilter('all')">All</div>
        <div class="filter-chip" data-filter="unanswered" onclick="setSbFilter('unanswered')">Todo</div>
        <div class="filter-chip" data-filter="correct" onclick="setSbFilter('correct')">&#10003;</div>
        <div class="filter-chip" data-filter="wrong" onclick="setSbFilter('wrong')">&#10007;</div>
      </div>
      <div class="sidebar-list" id="sidebar-list"></div>
    </div>
  </div>

  <div class="main-wrap" id="main-wrap">
    <main id="quiz-main"></main>
  </div>
</div>

<div id="score-toast" onclick="this.classList.remove('visible')">
  <div>Your score</div>
  <div class="score-num" id="score-val">&mdash;</div>
  <div id="score-sub" style="color:var(--text-dim);font-size:12px;margin-top:6px;font-family:'DM Sans',sans-serif"></div>
  <div style="font-size:11px;color:var(--text-dim);margin-top:10px">(click to close)</div>
</div>

<script>
const QUESTIONS = """ + questions_json + """;
const STORE_KEY = 'quizdeck_v2';

let state = loadState();
let currentIdx = 0;
let sidebarOpen = true;
let sbFilter = 'all';

function loadState() {
  try { const s = localStorage.getItem(STORE_KEY); return s ? JSON.parse(s) : {}; }
  catch { return {}; }
}
function saveState() {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch {}
}
function getQid(i) { return QUESTIONS[i].qid || String(i); }
function getS(i)   { return state[getQid(i)] || {}; }

// SIDEBAR
function toggleSidebar() {
  sidebarOpen = !sidebarOpen;
  document.getElementById('sidebar').classList.toggle('collapsed', !sidebarOpen);
}

function setSbFilter(f) {
  sbFilter = f;
  document.querySelectorAll('.filter-chip').forEach(c =>
    c.classList.toggle('active', c.dataset.filter === f)
  );
  renderSidebar();
}

function renderSidebar() {
  const list = document.getElementById('sidebar-list');
  let visible = 0;
  const html = QUESTIONS.map((q, i) => {
    const s = getS(i);
    const correctIdx = q.options.findIndex(o => o.correct);
    const answered = s.selectedIndex !== undefined;
    const isCorrect = answered && s.selectedIndex === correctIdx;

    let show = true;
    if (sbFilter === 'unanswered' && answered) show = false;
    if (sbFilter === 'correct' && (!answered || !isCorrect)) show = false;
    if (sbFilter === 'wrong'   && (!answered ||  isCorrect)) show = false;
    if (show) visible++;

    let cls = 'q-dot';
    if (!show)                      cls += ' hidden';
    else if (i === currentIdx)      cls += ' active';
    else if (answered && isCorrect) cls += ' correct';
    else if (answered)              cls += ' wrong';

    return '<div class="' + cls + '" onclick="goTo(' + i + ')">' + (i+1) + '</div>';
  }).join('');

  list.innerHTML = html;
  document.getElementById('sb-count').textContent = visible;
}

// RENDER QUESTION (full render only on navigation)
function renderQuestion() {
  const i = currentIdx;
  const q = QUESTIONS[i];
  const qid = getQid(i);
  const s = state[qid] || {};
  const correctIdx = q.options.findIndex(o => o.correct);
  const answered = s.selectedIndex !== undefined;
  const isCorrect = answered && s.selectedIndex === correctIdx;
  const isRevealed = !!s.revealed;

  let cardClass = 'q-card';
  if (answered) cardClass += isCorrect ? ' answered-correct' : ' answered-wrong';

  const optHtml = q.options.map((opt, oi) => {
    let cls = 'option';
    let badge = '';
    if (answered) {
      cls += ' locked';
      if (oi === correctIdx) {
        cls += ' reveal-correct';
        badge = '<span class="option-badge badge-correct">&#10003; correct</span>';
      }
      if (oi === s.selectedIndex && oi !== correctIdx) {
        cls += ' reveal-wrong';
        badge = '<span class="option-badge badge-wrong">&#10007; your pick</span>';
      }
    }
    return '<div class="' + cls + '" data-oi="' + oi + '">' +
      '<div class="option-dot"></div>' +
      '<span class="option-label">' + esc(opt.text) + '</span>' +
      badge +
    '</div>';
  }).join('');

  const ansHtml = q.answer ? (
    '<button class="reveal-btn" id="rbtn">' +
      (isRevealed ? '&#9650; Hide explanation' : '&#9660; Show explanation') +
    '</button>' +
    '<div class="q-answer' + (isRevealed ? ' visible' : '') + '" id="ans-panel">' + q.answer + '</div>'
  ) : '';

  const isLast = i === QUESTIONS.length - 1;
  const navHtml =
    '<div class="q-nav">' +
      '<button class="nav-btn" id="btn-prev" onclick="goTo(' + (i-1) + ')"' + (i===0?' disabled':'') + '>&#8592; Prev</button>' +
      '<span class="q-counter">' + (i+1) + ' / ' + QUESTIONS.length + '</span>' +
      '<button class="nav-btn' + (isLast?' primary':'') + '" id="btn-next" onclick="goTo(' + (i+1) + ')"' + (isLast?' disabled':'') + '>' +
        (isLast ? 'Finish' : 'Next &#8594;') +
      '</button>' +
    '</div>';

  document.getElementById('quiz-main').innerHTML =
    '<div class="' + cardClass + '" id="q-card">' +
      '<div class="q-head">' +
        '<div class="q-num">' + (i+1) + '</div>' +
        '<div class="q-text">' + esc(q.query) + '</div>' +
      '</div>' +
      '<div class="q-options">' + optHtml + '</div>' +
      ansHtml +
      navHtml +
    '</div>';

  // Attach option listeners only when not answered
  if (!answered) {
    document.querySelectorAll('.option').forEach(el => {
      el.addEventListener('click', () => pickOption(i, parseInt(el.dataset.oi)));
    });
  }

  const rbtn = document.getElementById('rbtn');
  if (rbtn) rbtn.addEventListener('click', () => toggleReveal(i));

  document.getElementById('main-wrap').scrollTo({ top: 0, behavior: 'smooth' });
}

// DOM-patch after selecting an answer (no full re-render = no flicker)
function patchAfterAnswer(i) {
  const q = QUESTIONS[i];
  const s = state[getQid(i)];
  const correctIdx = q.options.findIndex(o => o.correct);
  const isCorrect = s.selectedIndex === correctIdx;

  const card = document.getElementById('q-card');
  if (!card) return;

  card.classList.toggle('answered-correct', isCorrect);
  card.classList.toggle('answered-wrong', !isCorrect);

  const qnum = card.querySelector('.q-num');
  if (qnum) {
    qnum.style.background   = isCorrect ? 'var(--correct-bg)'     : 'var(--wrong-bg)';
    qnum.style.borderColor  = isCorrect ? 'var(--correct-border)'  : 'var(--wrong-border)';
    qnum.style.color        = isCorrect ? 'var(--accent)'          : 'var(--danger)';
  }

  card.querySelectorAll('.option').forEach((el, oi) => {
    el.classList.add('locked');
    if (oi === correctIdx) {
      el.classList.add('reveal-correct');
      el.insertAdjacentHTML('beforeend', '<span class="option-badge badge-correct">&#10003; correct</span>');
    }
    if (oi === s.selectedIndex && oi !== correctIdx) {
      el.classList.add('reveal-wrong');
      el.insertAdjacentHTML('beforeend', '<span class="option-badge badge-wrong">&#10007; your pick</span>');
    }
  });
}

// INTERACTIONS
function pickOption(i, oi) {
  const qid = getQid(i);
  if ((state[qid] || {}).selectedIndex !== undefined) return;
  state[qid] = Object.assign({}, state[qid] || {}, { selectedIndex: oi });
  saveState();
  patchAfterAnswer(i);
  updateHeader();
  renderSidebar();
}

function toggleReveal(i) {
  const qid = getQid(i);
  const s = state[qid] || {};
  state[qid] = Object.assign({}, s, { revealed: !s.revealed });
  saveState();
  const panel = document.getElementById('ans-panel');
  const rbtn  = document.getElementById('rbtn');
  if (!panel || !rbtn) return;
  const now = state[qid].revealed;
  panel.classList.toggle('visible', now);
  rbtn.innerHTML = now ? '&#9650; Hide explanation' : '&#9660; Show explanation';
}

function goTo(i) {
  if (i < 0 || i >= QUESTIONS.length) return;
  currentIdx = i;
  renderQuestion();
  renderSidebar();
}

function resetAll() {
  if (!confirm('Reset all answers and progress?')) return;
  state = {};
  saveState();
  currentIdx = 0;
  sbFilter = 'all';
  document.querySelectorAll('.filter-chip').forEach(c =>
    c.classList.toggle('active', c.dataset.filter === 'all')
  );
  updateHeader();
  renderSidebar();
  renderQuestion();
}

function showScore() {
  let done = 0, correct = 0;
  QUESTIONS.forEach((q, i) => {
    const s = getS(i);
    if (s.selectedIndex !== undefined) {
      done++;
      if (s.selectedIndex === q.options.findIndex(o => o.correct)) correct++;
    }
  });
  const pct = done > 0 ? Math.round(correct / done * 100) : 0;
  document.getElementById('score-val').textContent = correct + ' / ' + done;
  document.getElementById('score-sub').textContent =
    pct + '% accuracy \u00b7 ' + (QUESTIONS.length - done) + ' unanswered';
  const t = document.getElementById('score-toast');
  t.classList.add('visible');
  setTimeout(() => t.classList.remove('visible'), 5000);
}

function updateHeader() {
  let done = 0, correct = 0;
  QUESTIONS.forEach((q, i) => {
    const s = getS(i);
    if (s.selectedIndex !== undefined) {
      done++;
      if (s.selectedIndex === q.options.findIndex(o => o.correct)) correct++;
    }
  });
  document.getElementById('hd-correct').textContent = '&#10003; ' + correct;
  document.getElementById('hd-wrong').textContent   = '&#10007; ' + (done - correct);
  document.getElementById('hd-done').textContent    = done + ' / ' + QUESTIONS.length;
  const pct = QUESTIONS.length > 0 ? (done / QUESTIONS.length * 100).toFixed(1) : 0;
  document.getElementById('progress-bar').style.width = pct + '%';
}

function esc(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// INIT
updateHeader();
renderSidebar();
renderQuestion();
</script>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(description="Generate a quiz HTML from dumps_*.json files.")
    parser.add_argument("--folder", default=".", help="Folder containing dumps_*.json files (default: current dir)")
    parser.add_argument("--output", default="quiz.html", help="Output HTML filename (default: quiz.html)")
    args = parser.parse_args()

    questions = load_questions(args.folder)
    if not questions:
        print("❌ No questions to generate HTML for.")
        return

    html = build_html(questions)
    out_path = os.path.join(args.folder, args.output)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = os.path.getsize(out_path) / 1024
    print(f"\n✅ HTML quiz saved: {out_path}  ({size_kb:.1f} KB)")
    print(f"   Open in your browser to start quizzing!")


if __name__ == "__main__":
    main()