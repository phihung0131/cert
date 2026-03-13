#!/usr/bin/env python3
"""
generate_quiz.py  —  DUMPS Quiz, multi-page HTML, NO server needed.

Output structure:
  dumps_quiz/
    index.html          ← landing page: stats + page list
    page_01.html        ← questions 1–100  (self-contained, ~400 KB)
    page_02.html        ← questions 101–200
    …

Every page embeds its own questions as inline JS data.
Progress is stored in localStorage (shared across all pages).
Pages link to each other via normal <a href>.

Usage:
    python generate_quiz.py [json_folder] [output_folder]
    Defaults: .  →  dumps_quiz/

Just open dumps_quiz/index.html in any browser. Done.
"""

import json, os, sys, glob, shutil, math, re

PAGE_SIZE = 100   # questions per HTML page


# ══════════════════════════════════════════════════
# 1. LOAD + NORMALISE
# ══════════════════════════════════════════════════

def load_all_questions(folder="."):
    pattern = os.path.join(folder, "dumps_questions_*.json")
    files = sorted(glob.glob(pattern)) or sorted(glob.glob("dumps_questions_*.json"))
    print(f"Found {len(files)} JSON files")

    raw = []
    for fp in files:
        try:
            with open(fp, encoding="utf-8") as f:
                data = json.load(f)
            qs = _extract(data)
            for q in qs:
                if isinstance(q, dict) and "question_text" in q:
                    _fix(q)
                    raw.append(q)
            print(f"  {os.path.basename(fp)}: {len(qs)} q")
        except Exception as e:
            print(f"  ✗ {fp}: {e}")

    seen, unique = set(), []
    for q in raw:
        k = q.get("id") or (q.get("question_text", "")[:80])
        if k not in seen:
            seen.add(k)
            unique.append(q)

    unique.sort(key=lambda q: int(q.get("question_id") or 0))
    print(f"Total unique questions: {len(unique)}")
    return unique


def _extract(data):
    if isinstance(data, list): return data
    if isinstance(data, dict):
        if "pageProps" in data and "questions" in data["pageProps"]:
            return data["pageProps"]["questions"]
        if "questions" in data: return data["questions"]
        for v in data.values():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return v
    return []


def _fix(q):
    for c in q.get("discussion", []):
        _fix_votes(c)


def _fix_votes(c):
    try:    c["upvote_count"] = int(c.get("upvote_count", 0))
    except: c["upvote_count"] = 0
    for s in c.get("comments", []): _fix_votes(s)


# ══════════════════════════════════════════════════
# 2. WRITE FILES
# ══════════════════════════════════════════════════

def write_all(questions, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    total      = len(questions)
    n_pages    = math.ceil(total / PAGE_SIZE)

    # Slim manifest for index page (no full question data)
    manifest = []
    for i, q in enumerate(questions):
        txt = (q.get("question_text") or "").replace("//IMG//", "").strip()
        manifest.append({
            "idx":     i,
            "qid":     q.get("question_id", i + 1),
            "preview": txt[:90],
            "has_img": bool(q.get("question_images")),
            "page":    i // PAGE_SIZE + 1,          # 1-based page number
            "answer":  (q.get("answer") or q.get("answer_ET") or "").upper(),
        })

    # ── page_XX.html files ─────────────────────────────
    page_info = []   # [{num, start, end, file}]
    for p in range(n_pages):
        start  = p * PAGE_SIZE
        end    = min(start + PAGE_SIZE, total)
        chunk  = questions[start:end]
        fname  = f"page_{p+1:02d}.html"
        fpath  = os.path.join(out_dir, fname)

        html = build_page_html(
            chunk       = chunk,
            page_num    = p + 1,
            n_pages     = n_pages,
            global_start= start,   # offset so Q# is globally correct
            total       = total,
            manifest    = manifest,
        )
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(html)

        kb = os.path.getsize(fpath) / 1024
        page_info.append({"num": p+1, "start": start+1, "end": end, "file": fname, "kb": kb})
        print(f"  {fname}  Q{start+1}–{end}  ({kb:.0f} KB)")

    # ── index.html ──────────────────────────────────────
    idx_path = os.path.join(out_dir, "index.html")
    with open(idx_path, "w", encoding="utf-8") as f:
        f.write(build_index_html(manifest, page_info, total, n_pages))

    idx_kb = os.path.getsize(idx_path) / 1024
    print(f"  index.html  ({idx_kb:.0f} KB)")
    print(f"\n✅  {out_dir}/index.html  — open in any browser, no server needed.")


# ══════════════════════════════════════════════════
# 3. HTML BUILDERS
# ══════════════════════════════════════════════════

# ── Shared CSS (inlined into every file) ──────────
CSS = """
:root{
  --bg:#0d1117;--sur:#161b22;--sur2:#1c2128;
  --bd:#30363d;--bdh:#484f58;
  --tx:#e6edf3;--mu:#7d8590;--di:#484f58;
  --ac:#58a6ff;--ac2:#1f3553;
  --gn:#3fb950;--gn2:#122a1c;
  --rd:#f85149;--rd2:#2c1515;
  --yl:#d29922;--yl2:#2a1f0a;
  --pu:#bc8cff;--pu2:#1e1433;
  --mo:'Spdumps Mono',monospdumps;--sa:'DM Sans',sans-serif;
  --r:8px;
}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html,body{min-height:100%;background:var(--bg);color:var(--tx);font-family:var(--sa);font-size:15px;line-height:1.6}
a{color:var(--ac);text-decoration:none}
a:hover{text-decoration:underline}
/* ── header ── */
.topbar{
  position:sticky;top:0;z-index:200;
  height:52px;background:var(--sur);border-bottom:1px solid var(--bd);
  display:flex;align-items:center;padding:0 20px;gap:12px;
}
.topbar .logo{font-family:var(--mo);font-size:13px;color:var(--ac);font-weight:700;white-spdumps:nowrap}
.topbar .sub{font-family:var(--mo);font-size:11px;color:var(--mu)}
.topbar .spdumpsr{flex:1}
.topbar .pbar-wrap{display:flex;align-items:center;gap:8px}
.topbar .pbar{width:120px;height:5px;background:var(--bd);border-radius:3px;overflow:hidden}
.topbar .pfill{height:100%;background:linear-gradient(90deg,var(--gn),var(--ac));border-radius:3px;transition:width .4s}
.topbar .pct{font-family:var(--mo);font-size:11px;color:var(--mu);min-width:36px;text-align:right}
/* ── layout ── */
#wrap{display:flex;max-width:1200px;margin:0 auto;padding:24px 20px;gap:24px}
/* ── sidebar ── */
#sb{
  width:260px;min-width:260px;flex-shrink:0;
  position:sticky;top:76px;    /* topbar height + gap */
  max-height:calc(100vh - 96px);
  overflow-y:auto;
  display:flex;flex-direction:column;gap:12px;
  align-self:flex-start;
}
#sb::-webkit-scrollbar{width:4px}
#sb::-webkit-scrollbar-thumb{background:var(--bd);border-radius:2px}
.sb-stats{background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);padding:14px}
.sb-stats h3{font-family:var(--mo);font-size:10px;letter-spacing:.15em;text-transform:uppercase;color:var(--mu);margin-bottom:12px}
.srow{display:flex;justify-content:spdumps-between;margin-bottom:8px;font-size:13px}
.srow .lbl{color:var(--mu)}
.srow .val{font-family:var(--mo);font-weight:700}
.srow .val.g{color:var(--gn)} .srow .val.r{color:var(--rd)} .srow .val.y{color:var(--yl)} .srow .val.b{color:var(--ac)}
.sb-pages{background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);padding:14px}
.sb-pages h3{font-family:var(--mo);font-size:10px;letter-spacing:.15em;text-transform:uppercase;color:var(--mu);margin-bottom:10px}
.plink{
  display:flex;align-items:center;gap:8px;
  padding:7px 10px;border-radius:6px;border:1px solid transparent;
  margin-bottom:4px;cursor:pointer;transition:background .12s;text-decoration:none!important;
}
.plink:hover{background:var(--sur2)}
.plink.cur{background:var(--ac2);border-color:var(--ac)}
.plink .pnum{font-family:var(--mo);font-size:11px;color:var(--mu);min-width:24px}
.plink.cur .pnum{color:var(--ac)}
.plink .prange{font-size:12px;color:var(--mu);flex:1}
.plink .pprog{font-family:var(--mo);font-size:10px;color:var(--gn)}
.sb-reset{width:100%;padding:8px;background:var(--rd2);border:1px solid var(--rd);color:var(--rd);
  border-radius:var(--r);cursor:pointer;font-family:var(--mo);font-size:10px;
  letter-spacing:.1em;text-transform:uppercase;transition:all .2s}
.sb-reset:hover{background:var(--rd);color:#fff}
/* ── question list ── */
#ql{flex:1;display:flex;flex-direction:column;gap:14px}
/* ── question card ── */
.qcard{background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);overflow:hidden}
.qcard-head{
  display:flex;align-items:center;gap:8px;flex-wrap:wrap;
  padding:12px 16px;border-bottom:1px solid var(--bd);background:var(--sur2);
}
.badge{font-family:var(--mo);font-size:10px;padding:2px 8px;border-radius:20px;border:1px solid var(--bd);color:var(--mu)}
.cbadge{font-family:var(--mo);font-size:10px;padding:2px 8px;border-radius:20px;background:var(--ac2);border:1px solid var(--ac);color:var(--ac)}
.ibadge{font-family:var(--mo);font-size:10px;padding:2px 8px;border-radius:20px;background:var(--yl2);border:1px solid var(--yl);color:var(--yl)}
.qtext{font-size:15px;font-weight:500;line-height:1.75;padding:16px 18px;border-bottom:1px solid var(--bd);border-left:3px solid var(--ac)}
.imgmark{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;background:var(--yl2);border:1px dashed var(--yl);border-radius:4px;font-size:11px;color:var(--yl);font-family:var(--mo);vertical-align:middle}
/* ── images ── */
.qimgs{padding:12px 18px 0;display:flex;flex-direction:column;gap:8px}
.qimgs img{max-width:100%;border-radius:6px;border:1px solid var(--bd);cursor:zoom-in;transition:opacity .2s}
.qimgs img:hover{opacity:.88}
.aimgs-wrap{padding:10px 18px 0}
.aimgs-lbl{font-family:var(--mo);font-size:10px;color:var(--gn);text-transform:uppercase;letter-spacing:.1em;margin-bottom:6px}
.aimgs img{max-width:100%;border-radius:6px;border:1px solid var(--gn)}
/* ── choices ── */
.choices{padding:14px 18px;display:flex;flex-direction:column;gap:8px}
.ch{
  display:flex;align-items:flex-start;gap:10px;
  padding:11px 14px;border-radius:var(--r);border:1px solid var(--bd);background:var(--bg);
  cursor:pointer;transition:all .13s;position:relative;overflow:hidden;
}
.ch::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:transparent;transition:background .15s}
.ch:hover:not(.dis){border-color:var(--ac);background:var(--ac2)}
.ch:hover:not(.dis)::before{background:var(--ac)}
.ch.sel{border-color:var(--ac);background:var(--ac2)} .ch.sel::before{background:var(--ac)}
.ch.cor{border-color:var(--gn);background:var(--gn2)} .ch.cor::before{background:var(--gn)}
.ch.wrg{border-color:var(--rd);background:var(--rd2)} .ch.wrg::before{background:var(--rd)}
.ch.rev{border-color:var(--gn);background:var(--gn2)} .ch.rev::before{background:var(--gn)}
.ch.dis{cursor:default}
.ck{font-family:var(--mo);font-size:12px;font-weight:700;min-width:20px;color:var(--mu);flex-shrink:0;padding-top:2px}
.ch.sel .ck{color:var(--ac)} .ch.cor .ck,.ch.rev .ck{color:var(--gn)} .ch.wrg .ck{color:var(--rd)}
.ct{font-size:14px;line-height:1.6;flex:1}
.ci{font-size:15px;flex-shrink:0;padding-top:2px}
/* ── answer area ── */
.ans-area{padding:0 18px 16px;display:flex;flex-direction:column;gap:10px}
.sbtn{
  width:100%;padding:11px;background:var(--ac);color:#0d1117;
  border:none;border-radius:var(--r);font-family:var(--mo);font-size:12px;
  font-weight:700;letter-spacing:.08em;cursor:pointer;text-transform:uppercase;transition:all .2s;
}
.sbtn:hover{background:#79bbff;transform:translateY(-1px);box-shadow:0 4px 16px rgba(88,166,255,.3)}
.sbtn:disabled{opacity:.4;cursor:not-allowed;transform:none;box-shadow:none}
.rbox{padding:13px 15px;border-radius:var(--r);display:flex;align-items:flex-start;gap:12px}
.rbox.ok{background:var(--gn2);border:1px solid var(--gn)}
.rbox.no{background:var(--rd2);border:1px solid var(--rd)}
.ri{font-size:19px;flex-shrink:0}
.rt{font-size:13.5px;line-height:1.6}
.rt strong{display:block;margin-bottom:3px;font-family:var(--mo);font-size:11px}
.rbox.ok .rt strong{color:var(--gn)} .rbox.no .rt strong{color:var(--rd)}
.expl{padding:12px 15px;background:var(--pu2);border:1px solid var(--pu);border-radius:var(--r);font-size:13.5px;line-height:1.6;color:var(--mu)}
.expl-lbl{font-family:var(--mo);font-size:10px;color:var(--pu);text-transform:uppercase;letter-spacing:.1em;margin-bottom:5px;display:block}
/* ── discussion ── */
.dtog{
  width:100%;padding:9px 18px;background:transparent;border:none;border-top:1px solid var(--bd);
  cursor:pointer;font-size:12px;color:var(--mu);font-family:var(--mo);
  display:flex;align-items:center;gap:8px;transition:background .12s;
}
.dtog:hover{background:var(--sur2);color:var(--tx)}
.dtog .arr{transition:transform .2s;margin-left:auto}
.dtog.open .arr{transform:rotate(90deg)}
.darea{display:none;border-top:1px solid var(--bd)}
.darea.open{display:block}
.cm{padding:11px 18px;border-bottom:1px solid var(--bd)}
.cm:last-child{border-bottom:none}
.cmh{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.cma{font-family:var(--mo);font-size:11px;color:var(--ac)}
.cmv{font-family:var(--mo);font-size:11px;color:var(--gn);margin-left:auto}
.cmv::before{content:'▲ '}
.cmt{font-size:13px;line-height:1.55;color:var(--mu);white-spdumps:pre-wrap;word-break:break-word}
.subs{padding-left:16px;border-left:2px solid var(--bd);margin-top:8px}
.scm{padding:7px 0;border-bottom:1px solid var(--bd)}
.scm:last-child{border-bottom:none}
/* ── lightbox ── */
#lb{display:none;position:fixed;inset:0;background:rgba(0,0,0,.9);z-index:2000;align-items:center;justify-content:center;cursor:zoom-out;backdrop-filter:blur(6px)}
#lb.open{display:flex}
#lb img{max-width:92vw;max-height:90vh;border-radius:var(--r)}
/* ── modal ── */
.mo{position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:1000;display:flex;align-items:center;justify-content:center;backdrop-filter:blur(4px)}
.mb{background:var(--sur);border:1px solid var(--bd);border-radius:12px;padding:24px;max-width:360px;width:90%}
.mb h3{font-family:var(--mo);font-size:13px;color:var(--rd);margin-bottom:8px}
.mb p{font-size:13.5px;color:var(--mu);margin-bottom:16px;line-height:1.6}
.mbtns{display:flex;gap:10px;justify-content:flex-end}
.mbtns button{padding:7px 14px;border-radius:var(--r);border:1px solid var(--bd);cursor:pointer;font-family:var(--mo);font-size:11px;transition:all .15s}
.bc{background:transparent;color:var(--mu)} .bc:hover{color:var(--tx);border-color:var(--bdh)}
.bx{background:var(--rd2);border-color:var(--rd);color:var(--rd)} .bx:hover{background:var(--rd);color:#fff}
/* ── index page ── */
.idx-hero{text-align:center;padding:48px 20px 32px}
.idx-hero h1{font-family:var(--mo);font-size:28px;color:var(--ac);margin-bottom:8px}
.idx-hero p{color:var(--mu);font-size:15px}
.idx-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px;max-width:1000px;margin:0 auto;padding:0 20px 48px}
.pg-card{
  background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);
  padding:18px;text-decoration:none!important;transition:all .15s;display:block;
}
.pg-card:hover{border-color:var(--ac);transform:translateY(-2px);box-shadow:0 4px 20px rgba(88,166,255,.15)}
.pg-card h3{font-family:var(--mo);font-size:13px;color:var(--ac);margin-bottom:6px}
.pg-card .range{font-size:13px;color:var(--mu);margin-bottom:12px}
.pg-pbar{height:4px;background:var(--bd);border-radius:2px;overflow:hidden;margin-bottom:8px}
.pg-pfill{height:100%;background:linear-gradient(90deg,var(--gn),var(--ac));border-radius:2px}
.pg-info{display:flex;justify-content:spdumps-between;font-family:var(--mo);font-size:10px;color:var(--mu)}
.pg-info .done{color:var(--gn)}
.idx-stats{max-width:560px;margin:0 auto 32px;display:grid;grid-template-columns:repeat(4,1fr);gap:12px;padding:0 20px}
.ist{background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);padding:16px;text-align:center}
.ist .iv{font-family:var(--mo);font-size:24px;font-weight:700;display:block;margin-bottom:4px}
.ist .il{font-size:11px;color:var(--mu);text-transform:uppercase;font-family:var(--mo);letter-spacing:.1em}
.ist .iv.g{color:var(--gn)} .ist .iv.r{color:var(--rd)} .ist .iv.y{color:var(--yl)} .ist .iv.b{color:var(--ac)}
@media(max-width:700px){
  #wrap{flex-direction:column;padding:16px}
  #sb{position:static;width:100%;max-height:none;min-width:unset}
  .idx-stats{grid-template-columns:repeat(2,1fr)}
}
"""

# ── Shared JS helpers (inlined into every page) ───
JS_HELPERS = """
const SK='dumps_v4';
function loadAns(){try{return JSON.parse(localStorage.getItem(SK)||'{}')}catch{return {}}}
function saveAns(){try{localStorage.setItem(SK,JSON.stringify(ANS))}catch{}}
let ANS=loadAns();

// ── question state ─────────────────────────────
function getAns(qid){return ANS[qid]||null}
function getCorrect(q){return(q.answer||q.answer_ET||'').trim().toUpperCase()}
function getStatus(qid,correctKey){
  const a=ANS[qid];
  if(!a)return'unanswered';
  if(a.skipped)return'skipped';
  return a.sel===correctKey?'correct':'wrong';
}

// ── escaping ───────────────────────────────────
function esc(s){
  if(s==null)return'';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function processText(t){
  if(!t)return'';
  return String(t).split('//IMG//').map((p,i,a)=>esc(p)+(i<a.length-1?'<span class="imgmark">📷 see image below</span>':'')).join('');
}
function buildImgs(imgs,cls,cb){
  if(!imgs||!imgs.length)return'';
  return`<div class="${cls}">${imgs.map(s=>`<img src="${esc(s)}" loading="lazy" alt=""${cb?` onclick="lb('${esc(s)}')"`:''} >`).join('')}</div>`;
}
function sortChoices(c){return Object.entries(c||{}).sort(([a],[b])=>a.localeCompare(b))}

// ── render a single question card ─────────────
function renderCard(q,globalIdx){
  const qid     = q.question_id ?? globalIdx;
  const answered = getAns(qid);
  const correctK = getCorrect(q);
  const choices  = sortChoices(q.choices);
  const qImgs    = q.question_images||[];
  const aImgs    = q.answer_images||[];
  const comm     = q.answers_community||[];
  const discN    = (q.discussion||[]).length;

  const choicesH=choices.map(([k,txt])=>{
    let cls='ch';let icon='';
    if(answered){
      cls+=' dis';
      if(k===correctK){cls+=answered.sel===k?' cor':' rev';icon='<span class="ci">✓</span>';}
      else if(k===answered.sel){cls+=' wrg';icon='<span class="ci">✗</span>';}
    }
    return`<div class="${cls}" data-k="${k}" data-qid="${qid}" onclick="selCh(this)"><span class="ck">${k}.</span><span class="ct">${esc(txt||'')}</span>${icon}</div>`;
  }).join('');

  let resH='';
  if(answered&&!answered.skipped){
    const ok=answered.sel===correctK;
    resH=`<div class="rbox ${ok?'ok':'no'}"><div class="ri">${ok?'🎯':'💡'}</div><div class="rt"><strong>${ok?'✓ Correct!':'✗ Incorrect'}</strong>${!ok?`Correct: <strong>${correctK}</strong> — ${esc((q.choices||{})[correctK]||'')}`:''}</div></div>`;
  }
  const explH=answered&&q.answer_description?`<div class="expl"><span class="expl-lbl">📖 Official Explanation</span>${esc(q.answer_description)}</div>`:'';
  const ansImgH=answered&&aImgs.length?`<div class="aimgs-wrap"><div class="aimgs-lbl">Answer Image</div>${buildImgs(aImgs,'aimgs','lb')}</div>`:'';
  const ctaH=answered?'':`<button class="sbtn" id="sb_${qid}" disabled onclick="submit(${qid})">Submit Answer</button>`;
  const commH=comm.map(v=>`<span class="cbadge">${esc(v)}</span>`).join('');
  const discH=discN?`<button class="dtog" id="dtog_${qid}" onclick="togDisc(${qid})">💬 Discussion (${discN})<span class="arr">▶</span></button><div class="darea" id="da_${qid}">${renderComments(q.discussion,0)}</div>`:'';

  return`<div class="qcard" id="qcard_${qid}" data-qid="${qid}">
    <div class="qcard-head">
      <span class="badge"># ${globalIdx+1}</span>
      ${q.topic?`<span class="badge">Topic ${esc(q.topic)}</span>`:''}
      ${qImgs.length?`<span class="ibadge">🖼 ${qImgs.length} img</span>`:''}
      ${commH}
    </div>
    <div class="qtext">${processText(q.question_text||'')}</div>
    ${buildImgs(qImgs,'qimgs','lb')}
    <div class="choices">${choicesH}</div>
    <div class="ans-area">${resH}${explH}${ansImgH}${ctaH}</div>
    ${discH}
  </div>`;
}

function renderComments(comments,depth){
  if(!comments?.length)return'';
  const maxN=depth===0?20:5,maxL=depth===0?600:300;
  return comments.slice(0,maxN).map(c=>{
    const v=parseInt(c.upvote_count)||0;
    const subs=renderComments(c.comments,depth+1);
    const cls=depth>0?'scm':'cm';
    return`<div class="${cls}"><div class="cmh"><span class="cma">@${esc(c.poster)}</span>${v>0?`<span class="cmv">${v}</span>`:''}</div><div class="cmt">${esc((c.content||'').slice(0,maxL))}</div>${subs?`<div class="subs">${subs}</div>`:''}</div>`;
  }).join('');
}

// ── interaction ────────────────────────────────
function selCh(el){
  if(el.classList.contains('dis'))return;
  const qid=el.dataset.qid;
  const card=document.getElementById('qcard_'+qid);
  card.querySelectorAll('.ch').forEach(c=>c.classList.toggle('sel',c===el));
  const btn=document.getElementById('sb_'+qid);
  if(btn)btn.disabled=false;
}

function submit(qid){
  const card=document.getElementById('qcard_'+qid);
  const sel=card.querySelector('.ch.sel');
  if(!sel)return;
  const q=QUESTIONS.find(q=>(q.question_id??q._gidx)===qid)||QUESTIONS[qid];
  const correctK=(q?.answer||q?.answer_ET||'').trim().toUpperCase();
  ANS[qid]={sel:sel.dataset.k,correct:sel.dataset.k===correctK,skipped:false};
  saveAns();
  // re-render just this card
  const newHtml=renderCard(q,q._gidx);
  const tmp=document.createElement('div');
  tmp.innerHTML=newHtml;
  card.replaceWith(tmp.firstElementChild);
  updateSidebar();
  updateTopbar();
}

function togDisc(qid){
  const btn=document.getElementById('dtog_'+qid);
  const area=document.getElementById('da_'+qid);
  const open=!area.classList.contains('open');
  btn.classList.toggle('open',open);
  area.classList.toggle('open',open);
}

// ── lightbox ───────────────────────────────────
function lb(src){document.getElementById('lbi').src=src;document.getElementById('lb').classList.add('open')}
document.addEventListener('DOMContentLoaded',()=>{
  document.getElementById('lb').onclick=()=>document.getElementById('lb').classList.remove('open');
});

// ── reset ──────────────────────────────────────
function doReset(){
  ANS={};saveAns();
  location.reload();
}

// ── stats helpers ─────────────────────────────
function calcStats(manifest){
  let c=0,w=0,s=0;
  manifest.forEach(m=>{
    const st=getStatus(m.qid,m.answer);
    if(st==='correct')c++;
    else if(st==='wrong')w++;
    else if(st==='skipped')s++;
  });
  return{c,w,s,t:manifest.length};
}
"""


def build_page_html(chunk, page_num, n_pages, global_start, total, manifest):
    """Build one page_XX.html with its embedded questions."""

    # Tag each question with its global index (needed in JS)
    for i, q in enumerate(chunk):
        q["_gidx"] = global_start + i

    questions_js = json.dumps(chunk, ensure_ascii=False)
    # Manifest is also embedded so the sidebar can show cross-page progress
    manifest_js  = json.dumps(manifest, ensure_ascii=False)

    page_start_1 = global_start + 1
    page_end_1   = global_start + len(chunk)

    prev_link = f'page_{page_num-1:02d}.html' if page_num > 1 else None
    next_link = f'page_{page_num+1:02d}.html' if page_num < n_pages else None

    page_links_html = ""
    for p in range(1, n_pages + 1):
        ps = (p - 1) * PAGE_SIZE + 1
        pe = min(p * PAGE_SIZE, total)
        cur = " cur" if p == page_num else ""
        page_links_html += f'<a class="plink{cur}" href="page_{p:02d}.html"><span class="pnum">P{p}</span><span class="prange">{ps}–{pe}</span><span class="pprog" id="pp_{p}"></span></a>\n'

    return f'''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DUMPS Quiz — Page {page_num} (Q{page_start_1}–{page_end_1})</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Spdumps+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>

<div class="topbar">
  <a class="logo" href="index.html">◈ DUMPS Quiz</a>
  <span class="sub">Page {page_num}/{n_pages} &nbsp;·&nbsp; Q{page_start_1}–{page_end_1} of {total}</span>
  <div class="spdumpsr"></div>
  <div class="pbar-wrap">
    <div class="pbar"><div class="pfill" id="tpf" style="width:0%"></div></div>
    <span class="pct" id="tpct">0%</span>
  </div>
</div>

<div id="wrap">
  <!-- ── Sidebar ── -->
  <aside id="sb">
    <div class="sb-stats">
      <h3>Overall Progress</h3>
      <div class="srow"><span class="lbl">✓ Correct</span><span class="val g" id="sc">–</span></div>
      <div class="srow"><span class="lbl">✗ Wrong</span><span class="val r" id="sw">–</span></div>
      <div class="srow"><span class="lbl">◯ New</span><span class="val b" id="sn">–</span></div>
      <div class="srow"><span class="lbl">Total</span><span class="val" id="st">{total}</span></div>
    </div>

    <div class="sb-pages">
      <h3>Pages</h3>
      {page_links_html}
    </div>

    <button class="sb-reset" onclick="document.getElementById('mo').style.display='flex'">⚠ Reset All Progress</button>
  </aside>

  <!-- ── Questions ── -->
  <div id="ql" id="question-list"></div>
</div>

<!-- Navigation -->
<div style="display:flex;justify-content:center;gap:12px;padding:20px 20px 48px;max-width:860px;margin:0 auto">
  {'<a href="index.html" style="padding:10px 18px;background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);color:var(--mu);font-family:var(--mo);font-size:12px">← Index</a>' if True else ''}
  {'<a href="' + prev_link + '" style="padding:10px 18px;background:var(--sur);border:1px solid var(--bd);border-radius:var(--r);color:var(--ac);font-family:var(--mo);font-size:12px">← Prev Page</a>' if prev_link else ''}
  {'<a href="' + next_link + '" style="padding:10px 18px;background:var(--ac);border:none;border-radius:var(--r);color:#0d1117;font-family:var(--mo);font-size:12px;font-weight:700">Next Page →</a>' if next_link else '<span style="padding:10px 18px;background:var(--gn2);border:1px solid var(--gn);border-radius:var(--r);color:var(--gn);font-family:var(--mo);font-size:12px">🎉 Last Page!</span>'}
</div>

<!-- Lightbox -->
<div id="lb"><img id="lbi" src="" alt=""></div>

<!-- Reset modal -->
<div class="mo" id="mo" style="display:none">
  <div class="mb">
    <h3>⚠ Reset All Progress?</h3>
    <p>Clears every answer across all pages. Cannot be undone.</p>
    <div class="mbtns">
      <button class="bc" onclick="document.getElementById('mo').style.display='none'">Cancel</button>
      <button class="bx" onclick="doReset()">Reset Everything</button>
    </div>
  </div>
</div>
<script>
{JS_HELPERS}

const QUESTIONS = {questions_js};
const MANIFEST  = {manifest_js};

// Render all questions on this page
(function(){{
  const ql=document.getElementById('ql');
  ql.innerHTML=QUESTIONS.map(q=>renderCard(q,q._gidx)).join('');
}})();

function updateSidebar(){{
  const s=calcStats(MANIFEST);
  document.getElementById('sc').textContent=s.c;
  document.getElementById('sw').textContent=s.w;
  document.getElementById('sn').textContent=s.t-s.c-s.w-s.s;
  // per-page progress badges
  for(let p=1;p<={n_pages};p++){{
    const ps=(p-1)*{PAGE_SIZE},pe=Math.min(p*{PAGE_SIZE},{total});
    const slice=MANIFEST.slice(ps,pe);
    const done=slice.filter(m=>getStatus(m.qid,m.answer)!=='unanswered').length;
    const el=document.getElementById('pp_'+p);
    if(el)el.textContent=done+'/'+slice.length;
  }}
}}

function updateTopbar(){{
  const s=calcStats(MANIFEST);
  const done=s.c+s.w+s.s;
  const pct=s.t?Math.round(done/s.t*100):0;
  document.getElementById('tpf').style.width=pct+'%';
  document.getElementById('tpct').textContent=pct+'%';
}}

// Keyboard: J/K to scroll between questions
document.addEventListener('keydown',e=>{{
  if(['INPUT','TEXTAREA'].includes(e.target.tagName))return;
  if(e.key==='j')window.scrollBy({{top:300,behavior:'smooth'}});
  if(e.key==='k')window.scrollBy({{top:-300,behavior:'smooth'}});
}});

document.addEventListener('DOMContentLoaded',()=>{{
  updateSidebar();
  updateTopbar();
}});
</script>
</body>
</html>'''


def build_index_html(manifest, page_info, total, n_pages):
    """Landing page: overall stats + cards linking to each page."""
    manifest_js = json.dumps(manifest, ensure_ascii=False)

    cards_html = ""
    for pi in page_info:
        cards_html += f'''<a class="pg-card" href="{pi['file']}">
  <h3>Page {pi['num']}</h3>
  <div class="range">Questions {pi['start']}–{pi['end']}</div>
  <div class="pg-pbar"><div class="pg-pfill" id="pf_{pi['num']}" style="width:0%"></div></div>
  <div class="pg-info"><span id="pi_{pi['num']}">– / {pi['end']-pi['start']+1}</span><span id="pa_{pi['num']}"></span></div>
</a>\n'''

    return f'''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DUMPS Quiz — {total} Questions</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Spdumps+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>

<div class="topbar">
  <span class="logo">◈ DUMPS Quiz</span>
  <div class="spdumpsr"></div>
  <div class="pbar-wrap">
    <div class="pbar"><div class="pfill" id="tpf" style="width:0%"></div></div>
    <span class="pct" id="tpct">0%</span>
  </div>
</div>

<div class="idx-hero">
  <h1>DUMPS Quiz</h1>
  <p>{total} questions across {n_pages} pages &nbsp;·&nbsp; Progress saved automatically</p>
</div>

<div class="idx-stats">
  <div class="ist"><span class="iv g" id="sc">0</span><span class="il">Correct</span></div>
  <div class="ist"><span class="iv r" id="sw">0</span><span class="il">Wrong</span></div>
  <div class="ist"><span class="iv y" id="ss">0</span><span class="il">Skipped</span></div>
  <div class="ist"><span class="iv b">{total}</span><span class="il">Total</span></div>
</div>

<div class="idx-grid">
  {cards_html}
</div>

<div style="text-align:center;padding-bottom:40px">
  <button onclick="document.getElementById('mo').style.display='flex'" style="padding:10px 20px;background:var(--rd2);border:1px solid var(--rd);color:var(--rd);border-radius:var(--r);cursor:pointer;font-family:var(--mo);font-size:11px;letter-spacing:.1em;text-transform:uppercase;transition:all .2s" onmouseover="this.style.background='var(--rd)';this.style.color='#fff'" onmouseout="this.style.background='var(--rd2)';this.style.color='var(--rd)'">⚠ Reset All Progress</button>
</div>

<div class="mo" id="mo" style="display:none">
  <div class="mb">
    <h3>⚠ Reset All Progress?</h3>
    <p>Clears every answer across all pages. Cannot be undone.</p>
    <div class="mbtns">
      <button class="bc" onclick="document.getElementById('mo').style.display='none'">Cancel</button>
      <button class="bx" onclick="doReset()">Reset Everything</button>
    </div>
  </div>
</div>

<script>
{JS_HELPERS}
const MANIFEST={manifest_js};

function updateIndex(){{
  const s=calcStats(MANIFEST);
  document.getElementById('sc').textContent=s.c;
  document.getElementById('sw').textContent=s.w;
  document.getElementById('ss').textContent=s.s;
  const done=s.c+s.w+s.s;
  const pct=s.t?Math.round(done/s.t*100):0;
  document.getElementById('tpf').style.width=pct+'%';
  document.getElementById('tpct').textContent=pct+'%';

  // per-page cards
  for(let p=1;p<={n_pages};p++){{
    const ps=(p-1)*{PAGE_SIZE},pe=Math.min(p*{PAGE_SIZE},{total});
    const slice=MANIFEST.slice(ps,pe);
    let c=0,done_=0;
    slice.forEach(m=>{{
      const st=getStatus(m.qid,m.answer);
      if(st!=='unanswered')done_++;
      if(st==='correct')c++;
    }});
    const pct_=slice.length?Math.round(done_/slice.length*100):0;
    const pf=document.getElementById('pf_'+p);
    if(pf)pf.style.width=pct_+'%';
    const pi=document.getElementById('pi_'+p);
    if(pi)pi.textContent=done_+' / '+slice.length;
    const pa=document.getElementById('pa_'+p);
    if(pa)pa.textContent=pct_+'%';
  }}
}}

document.addEventListener('DOMContentLoaded',updateIndex);
</script>
</body>
</html>'''


# ══════════════════════════════════════════════════
# 4. ENTRY POINT
# ══════════════════════════════════════════════════

if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else '.'
    out = sys.argv[2] if len(sys.argv) > 2 else 'dumps_quiz'

    questions = load_all_questions(src)
    if not questions:
        print("⚠️  No questions found.")
        print("    Pldumps dumps_questions_*.json files in the folder and re-run.")
        sys.exit(1)

    if os.path.exists(out):
        shutil.rmtree(out)

    n = math.ceil(len(questions) / PAGE_SIZE)
    print(f"\nGenerating {n} page HTML files ({PAGE_SIZE} questions/page)…")
    write_all(questions, out)