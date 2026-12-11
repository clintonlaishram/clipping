"""The Planner page of the local dashboard (http://127.0.0.1:8787/planner): the content plan from
CONTENT_PLAN.md day by day, joined with the bot's cases, with a full-quality player and
Approve / Reject — so reviewing doesn't have to happen in Telegram.

Data: parse_plan() reads the day tables; planner() matches every slot to the case booked at that
time (scheduled_at), and lists anything else waiting for review. Video: serve_video() streams the
case's final.mp4 with HTTP range requests (seeking works). Actions: approve() / reject() go through
gtc.review like Telegram, and tick the plan's checkboxes.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import date, datetime
from pathlib import Path

from . import DATA
from .db import DB

ROOT = DATA.parent
PLAN = ROOT / "CONTENT_PLAN.md"
MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
LIVE = ("held", "ready", "in_review", "scheduled", "posted", "rerender")


def _year(month: int) -> int:
    return 2026 if month >= 11 else 2027


def parse_plan(text: str | None = None) -> list[dict]:
    """[{date, label, slots: [{time, layout, title, source, notes, made, approved}]}] from CONTENT_PLAN.md."""
    text = text if text is not None else PLAN.read_text()
    sec = text[text.index("## Day by day"):text.index("## Layout 7 series tracker")] if "## Day by day" in text else text
    days: list[dict] = []
    for ln in sec.splitlines():
        m = re.match(r"^### (\w{3}) (\d{2}) (\w{3})", ln)
        if m:
            mon = MONTHS[m.group(3)]
            d = date(_year(mon), mon, int(m.group(2)))
            days.append({"date": d.isoformat(), "label": f"{m.group(1)} {int(m.group(2))} {m.group(3)}", "slots": []})
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")] if ln.startswith("| ") else []
        if days and len(cells) == 7 and cells[0] not in ("Time", "—") and not set(cells[0]) <= set("-"):
            t, lay, title, src, notes, made, ok = cells
            title = re.sub(r"\*\*(case #\d+)\*\*", r"\1", title)
            days[-1]["slots"].append({
                "time": t.split("·")[0].strip(), "times": t, "layout": lay, "title": title.replace("*", "").strip(),
                "source": src, "notes": re.sub(r"\*\*", "", notes).strip(),
                "made": made == "[x]", "approved": ok == "[x]"})
    return days


def _case_view(c) -> dict:
    vid = Path(c["video_path"]) if c["video_path"] else None
    return {"id": c["id"], "status": c["status"], "heading": c["heading"] or "", "caption": c["caption"] or "",
            "streamer": c["streamer"] or "", "source_url": c["source_url"] or "",
            "scheduled_at": c["scheduled_at"], "layout": (json.loads(c["layout_json"] or "{}") or {}).get("type", ""),
            "has_video": bool(vid and vid.exists()), "file": str(vid) if vid else "", "platforms": c["platforms"] or ""}


def planner(db: DB | None = None) -> dict:
    db = db or DB()
    days = parse_plan()
    rows = db.conn.execute(f"SELECT * FROM clips WHERE status IN ({','.join('?' * len(LIVE))})", LIVE).fetchall()
    by_slot: dict[str, list] = {}
    for c in rows:
        if c["scheduled_at"]:
            t = datetime.fromisoformat(c["scheduled_at"])
            by_slot.setdefault(f"{t.date().isoformat()} {t.strftime('%H:%M')}", []).append(c)
    placed = set()
    for d in days:
        for s in d["slots"]:
            cases = by_slot.get(f"{d['date']} {s['time']}", [])
            cases.sort(key=lambda c: ("held", "ready", "in_review", "scheduled", "posted", "rerender").index(c["status"]))
            s["case"] = _case_view(cases[0]) if cases else None
            placed.update(c["id"] for c in cases)
    waiting = [_case_view(c) for c in rows if c["id"] not in placed and c["status"] in ("in_review", "ready", "held")]
    flat = [s for d in days for s in d["slots"]]
    stats = {"slots": len(flat), "made": sum(1 for s in flat if s["case"] and s["case"]["has_video"]),
             "review": sum(1 for s in flat if s["case"] and s["case"]["status"] in ("in_review", "ready", "held")) + len(waiting),
             "approved": sum(1 for s in flat if s["case"] and s["case"]["status"] == "scheduled"),
             "posted": sum(1 for s in flat if s["case"] and s["case"]["status"] == "posted")}
    return {"days": days, "waiting": waiting, "stats": stats, "today": date.today().isoformat()}


# ---------- actions -----------------------------------------------------------------------

def _tick_plan(case_id: int, approved: bool) -> None:
    """Ticks (or clears) the Approved box on the plan row that names this case."""
    if not PLAN.exists():
        return
    s = PLAN.read_text()
    pat = re.compile(rf"^(\|[^\n]*case #{case_id}\b[^\n]*\| \[[ x]\] \| )\[[ x]\]( \|)$", re.M)
    s2 = pat.sub(lambda m: m.group(1) + ("[x]" if approved else "[ ]") + m.group(2), s)
    if s2 != s:
        PLAN.write_text(s2)


def approve(case_id: int, db: DB | None = None) -> str:
    from . import review
    from .config import settings
    db = db or DB()
    c = db.get_clip(case_id)
    if c["status"] == "held":
        db.update_clip(case_id, status="in_review")
    plats = [p for p in (c["platforms"] or ",".join(settings().get("platforms", ["yt"]))).split(",") if p]
    msg = review.approve(db, case_id, plats or ["yt"], confirm=True)
    _tick_plan(case_id, True)
    return msg


def reject(case_id: int, reason: str, db: DB | None = None) -> str:
    from . import review
    db = db or DB()
    if db.get_clip(case_id)["status"] == "held":
        db.update_clip(case_id, status="in_review")
    msg = review.reject(db, case_id, reason or "rejected in the dashboard")
    _tick_plan(case_id, False)
    return msg


# ---------- media -------------------------------------------------------------------------

def video_path(case_id: int, db: DB | None = None) -> Path | None:
    c = (db or DB()).get_clip(case_id)
    p = Path(c["video_path"]) if c and c["video_path"] else None
    return p if p and p.exists() else None


def thumb_path(case_id: int, db: DB | None = None) -> Path | None:
    """A still from the video (made once, kept in the case's .thumbs/ folder)."""
    v = video_path(case_id, db)
    if not v:
        return None
    t = v.parent / ".thumbs" / "thumb.jpg"
    if not t.exists() or t.stat().st_mtime < v.stat().st_mtime:
        t.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "4", "-i", str(v), "-frames:v", "1",
                        "-vf", "scale=360:-2", "-q:v", "4", str(t)], check=False, stdin=subprocess.DEVNULL)
    return t if t.exists() else None


def serve_file(handler, path: Path, ctype: str) -> None:
    """Sends a file, honouring a Range header (so the player can seek)."""
    size = path.stat().st_size
    rng = handler.headers.get("Range")
    start, end = 0, size - 1
    if rng and rng.startswith("bytes="):
        a, _, b = rng[6:].partition("-")
        if a:
            start = int(a)
            end = int(b) if b else size - 1
        elif b:
            start = max(0, size - int(b))
        end = min(end, size - 1)
        handler.send_response(206)
        handler.send_header("Content-Range", f"bytes {start}-{end}/{size}")
    else:
        handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Accept-Ranges", "bytes")
    handler.send_header("Content-Length", str(end - start + 1))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    with open(path, "rb") as f:
        f.seek(start)
        left = end - start + 1
        while left > 0:
            chunk = f.read(min(1 << 20, left))
            if not chunk:
                break
            try:
                handler.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                return
            left -= len(chunk)


PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Planner · Grand Theft Clipper</title>
<style>
:root{--bg:#07070c;--panel:rgba(255,255,255,.035);--panel2:rgba(255,255,255,.06);--line:rgba(255,255,255,.08);
--txt:#ecebf5;--mut:#8b8aa3;--pink:#ff3d8b;--cyan:#22d3ee;--yel:#ffd23f;--grn:#34d399;--red:#f87171;--vio:#a78bfa}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--txt);font:14px/1.45 -apple-system,BlinkMacSystemFont,"SF Pro Text","Inter",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
body:before{content:"";position:fixed;inset:-20% -10% auto;height:60vh;background:radial-gradient(60% 60% at 20% 20%,rgba(255,61,139,.18),transparent 60%),radial-gradient(50% 60% at 85% 0%,rgba(34,211,238,.14),transparent 60%);pointer-events:none;z-index:0}
a{color:inherit}
header{position:sticky;top:0;z-index:20;display:flex;flex-wrap:wrap;align-items:center;gap:12px 18px;padding:14px 28px;background:rgba(7,7,12,.72);backdrop-filter:blur(18px) saturate(140%);border-bottom:1px solid var(--line)}
.logo{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.2px}
.logo i{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-size:11px;font-weight:800;color:var(--cyan);background:#141423;box-shadow:inset 0 0 0 2px var(--pink),0 0 24px rgba(255,61,139,.35)}
.logo small{display:block;color:var(--mut);font-weight:500;font-size:12px}
.stats{display:flex;gap:10px;margin-left:12px}
.stat{padding:7px 12px;border-radius:12px;background:var(--panel);border:1px solid var(--line);font-size:12px;color:var(--mut)}
.stat b{color:var(--txt);font-size:15px;margin-right:4px}
.stat.hot{border-color:rgba(255,210,63,.45);box-shadow:0 0 0 3px rgba(255,210,63,.08)} .stat.hot b{color:var(--yel)}
.seg{margin-left:auto;display:flex;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:3px}
.seg button{all:unset;cursor:pointer;padding:7px 13px;border-radius:9px;color:var(--mut);font-size:12.5px;font-weight:600}
.seg button.on{background:var(--panel2);color:var(--txt);box-shadow:0 1px 0 rgba(255,255,255,.06) inset}
.navlink{color:var(--mut);text-decoration:none;font-size:12.5px;padding:7px 10px;border-radius:9px;border:1px solid var(--line)}
.wrap{position:relative;z-index:1;display:grid;grid-template-columns:200px 1fr;gap:24px;padding:22px 28px 80px}
.rail{position:sticky;top:78px;align-self:start;max-height:calc(100vh - 100px);overflow:auto;padding-right:6px}
.rail a{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border-radius:10px;text-decoration:none;color:var(--mut);font-size:12.5px}
.rail a:hover{background:var(--panel)} .rail a.today{color:var(--txt);background:var(--panel2)}
.dots{display:flex;gap:3px}.dot{width:7px;height:7px;border-radius:50%;background:#2a2a3a}
.s-planned{background:#2a2a3a}.s-made{background:var(--vio)}.s-review{background:var(--yel)}.s-ok{background:var(--grn)}.s-posted{background:var(--cyan)}.s-off{background:#3a2430}
.tray{margin-bottom:26px;padding:16px;border-radius:18px;background:linear-gradient(180deg,rgba(255,210,63,.07),rgba(255,210,63,.02));border:1px solid rgba(255,210,63,.22)}
.tray h3{font-size:13px;color:var(--yel);margin-bottom:12px;letter-spacing:.3px}
.day{margin-bottom:30px;scroll-margin-top:90px}
.dayhead{display:flex;align-items:baseline;gap:12px;margin-bottom:12px}
.dayhead h2{font-size:18px;font-weight:700;letter-spacing:-.2px}
.dayhead span{color:var(--mut);font-size:12.5px}
.dayhead .tag{font-size:11px;padding:3px 8px;border-radius:999px;background:rgba(34,211,238,.12);color:var(--cyan)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:14px}
.card{position:relative;border-radius:18px;background:var(--panel);border:1px solid var(--line);overflow:hidden;transition:transform .18s ease,border-color .18s,box-shadow .18s;cursor:default}
.card.play{cursor:pointer}.card.play:hover{transform:translateY(-3px);border-color:rgba(255,255,255,.18);box-shadow:0 14px 40px rgba(0,0,0,.45)}
.thumb{position:relative;aspect-ratio:9/16;max-height:300px;width:100%;background:#0f0f19;overflow:hidden}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.thumb .empty{position:absolute;inset:0;display:grid;place-items:center;text-align:center;color:#55546c;font-size:12px;background:repeating-linear-gradient(135deg,#0f0f19 0 12px,#12121e 12px 24px)}
.thumb .pbtn{position:absolute;inset:auto 12px 12px auto;width:42px;height:42px;border-radius:50%;display:grid;place-items:center;background:rgba(0,0,0,.55);backdrop-filter:blur(8px);border:1px solid rgba(255,255,255,.2);opacity:0;transition:.18s}
.card.play:hover .pbtn{opacity:1}
.time{position:absolute;top:10px;left:10px;padding:4px 9px;border-radius:999px;background:rgba(0,0,0,.55);backdrop-filter:blur(8px);font-weight:700;font-size:12px}
.chip{position:absolute;top:10px;right:10px;padding:4px 9px;border-radius:999px;font-size:11px;font-weight:700;backdrop-filter:blur(8px)}
.c-planned{background:rgba(255,255,255,.08);color:var(--mut)}.c-made{background:rgba(167,139,250,.18);color:var(--vio)}
.c-review{background:rgba(255,210,63,.18);color:var(--yel)}.c-ok{background:rgba(52,211,153,.18);color:var(--grn)}.c-posted{background:rgba(34,211,238,.18);color:var(--cyan)}
.meta{padding:12px 13px 13px}
.lay{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.3px;color:var(--pink);margin-bottom:5px;text-transform:uppercase}
.title{font-weight:650;font-size:13.5px;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.sub{color:var(--mut);font-size:11.5px;margin-top:6px;display:flex;justify-content:space-between;gap:6px}
.plats{display:flex;gap:5px}
.pf{display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:800;letter-spacing:.2px;padding:3px 8px;border-radius:7px;color:#fff}
.pf-YT{background:#ff0033}.pf-FB{background:#1877f2}.pf-IG{background:linear-gradient(45deg,#f58529,#dd2a7b 55%,#8134af)}
.pf svg{width:11px;height:11px;fill:#fff}
/* player */
.modal{position:fixed;inset:0;z-index:50;display:none;align-items:center;justify-content:center;background:rgba(3,3,8,.78);backdrop-filter:blur(14px)}
.modal.on{display:flex}
.pl{display:grid;grid-template-columns:auto 380px;gap:28px;align-items:center;max-width:94vw}
.phone{height:min(86vh,900px);aspect-ratio:9/16;border-radius:34px;padding:10px;background:#111;box-shadow:0 0 0 1px rgba(255,255,255,.08),0 40px 120px rgba(0,0,0,.7),0 0 80px rgba(255,61,139,.12)}
.phone video{width:100%;height:100%;border-radius:26px;background:#000;object-fit:cover;display:block}
.side{width:380px;max-height:86vh;overflow:auto;padding:24px;border-radius:24px;background:rgba(20,20,32,.82);border:1px solid var(--line)}
.side .k{color:var(--mut);font-size:11.5px;text-transform:uppercase;letter-spacing:.6px;margin-top:16px;margin-bottom:5px}
.side h1{font-size:20px;line-height:1.3;letter-spacing:-.2px}
.side .cap{white-space:pre-wrap;color:#cfcde0;font-size:13px;background:var(--panel);border:1px solid var(--line);padding:11px 12px;border-radius:12px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.pill{padding:4px 10px;border-radius:999px;background:var(--panel2);font-size:12px}
.btns{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:22px}
.btn{all:unset;cursor:pointer;text-align:center;padding:13px 10px;border-radius:14px;font-weight:700;font-size:14px;transition:.15s}
.ok{background:linear-gradient(180deg,#3ee6a8,#1fb886);color:#052016}.ok:hover{filter:brightness(1.08)}
.no{background:rgba(248,113,113,.12);color:var(--red);border:1px solid rgba(248,113,113,.35)}.no:hover{background:rgba(248,113,113,.2)}
.ghost{background:var(--panel);border:1px solid var(--line);color:var(--txt);font-weight:600;font-size:13px;padding:10px}
.reason{display:none;margin-top:12px}.reason.on{display:block}
.reason textarea{width:100%;min-height:70px;resize:vertical;background:#0d0d17;border:1px solid var(--line);border-radius:12px;color:var(--txt);padding:10px;font:inherit}
.keys{color:var(--mut);font-size:11.5px;margin-top:16px}.keys kbd{font:11px ui-monospace,monospace;padding:2px 6px;border-radius:6px;background:var(--panel2);border:1px solid var(--line);color:var(--txt)}
.x{position:fixed;top:18px;right:22px;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:var(--panel2);border:1px solid var(--line);cursor:pointer;font-size:18px}
.nav{position:fixed;top:50%;width:46px;height:46px;border-radius:50%;display:grid;place-items:center;background:var(--panel2);border:1px solid var(--line);cursor:pointer;font-size:20px}
.nav.l{left:22px}.nav.r{right:22px}
.toast{position:fixed;left:50%;bottom:26px;transform:translate(-50%,30px);opacity:0;transition:.25s;z-index:80;padding:12px 18px;border-radius:14px;background:#151524;border:1px solid var(--line);box-shadow:0 20px 60px rgba(0,0,0,.5);font-weight:600}
.toast.on{opacity:1;transform:translate(-50%,0)}
.empty-day{color:var(--mut);font-size:12.5px;padding:14px;border:1px dashed var(--line);border-radius:14px}
@media (max-width:1150px){.stats{order:3;width:100%;margin-left:0}.seg{margin-left:auto}}
@media (max-width:900px){.wrap{grid-template-columns:1fr}.rail{display:none}.pl{grid-template-columns:1fr}.side{width:auto}}
</style></head><body>
<header>
 <div class="logo"><i>GTC</i><div>Planner<small>Grand Theft Clipper · local</small></div></div>
 <div class="stats" id="stats"></div>
 <div class="seg" id="seg"><button data-f="all" class="on">All</button><button data-f="review">To review</button><button data-f="ok">Approved</button><button data-f="todo">Not made</button></div>
 <a class="navlink" href="/">Bot status ↗</a>
</header>
<div class="wrap"><nav class="rail" id="rail"></nav><main id="main"></main></div>
<div class="modal" id="modal">
 <div class="x" id="close">✕</div><div class="nav l" id="prev">‹</div><div class="nav r" id="next">›</div>
 <div class="pl"><div class="phone"><video id="vid" controls autoplay loop playsinline></video></div>
 <aside class="side" id="side"></aside></div>
</div>
<div class="toast" id="toast"></div>
<script>
const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let D=null, F='all', LIST=[], CUR=-1;
const ST={planned:['Planned','planned'],made:['Made','made'],review:['To review','review'],ok:['Approved','ok'],posted:['Posted','posted']};
function state(s){const c=s.case; if(!c) return 'planned'; if(c.status==='posted') return 'posted'; if(c.status==='scheduled') return 'ok';
 if(['in_review','ready','held'].includes(c.status)) return 'review'; return c.has_video?'made':'planned'}
const PN={yt:'YT',fb:'FB',ig:'IG'};
function plats(s){if(s.case&&s.case.platforms) return s.case.platforms.split(',').filter(Boolean).map(p=>PN[p]||p.toUpperCase());
 return /9 Streamer/.test(s.layout)?['YT','FB']:['YT','FB','IG']}
const clean=t=>String(t??'').replace(/\*/g,'');
const ICON={YT:'<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>',FB:'<svg viewBox="0 0 24 24"><path d="M14 8h3V4h-3c-2.8 0-4 1.7-4 4.3V10H7v4h3v8h4v-8h3l1-4h-4V8.6c0-.4.3-.6.6-.6z"/></svg>',
 IG:'<svg viewBox="0 0 24 24"><path d="M7 2h10a5 5 0 015 5v10a5 5 0 01-5 5H7a5 5 0 01-5-5V7a5 5 0 015-5zm5 5a5 5 0 100 10 5 5 0 000-10zm0 2a3 3 0 110 6 3 3 0 010-6zm5.5-3a1.2 1.2 0 100 2.4 1.2 1.2 0 000-2.4z"/></svg>'};
const tag=p=>`<span class="pf pf-${p}">${ICON[p]||''}${p}</span>`;
function keep(s){const st=state(s); return F==='all'||(F==='review'&&st==='review')||(F==='ok'&&(st==='ok'||st==='posted'))||(F==='todo'&&st==='planned')}
function card(s,day){const st=state(s), c=s.case, play=c&&c.has_video, i=play?LIST.push({s,day})-1:-1;
 return `<div class="card ${play?'play':''}" ${play?`data-i="${i}"`:''}>
  <div class="thumb">${play?`<img loading="lazy" src="/media/${c.id}/thumb.jpg?v=${encodeURIComponent(c.scheduled_at||'')}${c.status}">`:`<div class="empty">${c?'Rendering…':'Not made yet'}</div>`}
  <span class="time">${esc(s.time)}</span><span class="chip c-${ST[st][1]}">${ST[st][0]}${c?` · #${c.id}`:''}</span>${play?'<div class="pbtn">▶</div>':''}</div>
  <div class="meta"><div class="lay">${esc(s.layout)}</div><div class="title">${esc(clean(c&&c.heading?c.heading:s.title))}</div>
  <div class="sub"><span>${esc(s.source||'')}</span><span class="plats">${plats(s).map(tag).join('')}</span></div></div></div>`}
function render(){LIST=[]; const S=D.stats;
 $('stats').innerHTML=`<div class="stat ${S.review?'hot':''}"><b>${S.review}</b>to review</div><div class="stat"><b>${S.approved}</b>approved</div><div class="stat"><b>${S.made}</b>/ ${S.slots} made</div><div class="stat"><b>${S.posted}</b>posted</div>`;
 let html='';
 if(D.waiting.length && (F==='all'||F==='review')){html+=`<section class="tray"><h3>⏳ WAITING FOR REVIEW (no slot yet)</h3><div class="grid">${D.waiting.map(c=>card({time:'—',layout:c.layout||'streamer',title:c.heading,source:c.streamer,notes:'',case:c},null)).join('')}</div></section>`}
 for(const d of D.days){const slots=d.slots.filter(keep); if(F!=='all'&&!slots.length) continue;
  const today=d.date===D.today?'<span class="tag">Today</span>':'';
  html+=`<section class="day" id="d-${d.date}"><div class="dayhead"><h2>${esc(d.label)}</h2><span>${d.slots.length} posts</span>${today}</div>
   ${slots.length?`<div class="grid">${slots.map(s=>card(s,d)).join('')}</div>`:'<div class="empty-day">Nothing here for this filter.</div>'}</section>`}
 $('main').innerHTML=html;
 $('rail').innerHTML=D.days.map(d=>`<a href="#d-${d.date}" class="${d.date===D.today?'today':''}"><span>${esc(d.label)}</span><span class="dots">${d.slots.map(s=>`<i class="dot s-${ST[state(s)][1]}"></i>`).join('')}</span></a>`).join('');
 document.querySelectorAll('.card.play').forEach(el=>el.onclick=()=>open(+el.dataset.i));}
async function load(keepOpen){D=await (await fetch('/api/planner',{cache:'no-store'})).json(); render();
 if(keepOpen!=null){const i=LIST.findIndex(x=>x.s.case&&x.s.case.id===keepOpen); if(i>=0) open(i,true)}}
function open(i,quiet){if(i<0||i>=LIST.length) return; CUR=i; const {s,day}=LIST[i], c=s.case, st=state(s);
 const v=$('vid'); const src=`/media/${c.id}/video.mp4?v=${encodeURIComponent(c.status+(c.scheduled_at||''))}`;
 if(!v.src.endsWith(src)){v.src=src; v.play().catch(()=>{})}
 const when=c.scheduled_at?new Date(c.scheduled_at).toLocaleString([], {weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'not scheduled';
 const can=['in_review','ready','held'].includes(c.status), ok=c.status==='scheduled';
 $('side').innerHTML=`<div class="row"><span class="chip c-${ST[st][1]}" style="position:static">${ST[st][0]}</span><span class="pill">Case #${c.id}</span><span class="pill">${esc(s.layout)}</span></div>
  <div class="k">Title</div><h1>${esc(clean(c.heading||s.title))}</h1>
  <div class="k">Planned</div><div class="row"><span class="pill">🕒 ${esc(when)}</span>${plats(s).map(tag).join('')}</div>
  <div class="k">Caption</div><div class="cap">${esc(c.caption||'—')}</div>
  <div class="k">Source</div><div class="row"><span class="pill">${esc(s.source||c.streamer)}</span>${c.source_url?`<a class="pill" target="_blank" href="${esc(c.source_url)}">Open ↗</a>`:''}</div>
  <div class="k">Upload file (full quality)</div><div class="row"><span class="pill" style="font:11.5px ui-monospace,monospace;word-break:break-all">${esc(c.file.replace(/^.*\/data\//,'data/'))}</span><button class="btn ghost" id="copy">Copy path</button></div>
  ${can?`<div class="btns"><button class="btn ok" id="ap">✓ Approve</button><button class="btn no" id="rj">✕ Reject</button></div>
  <div class="reason" id="rs"><textarea id="why" placeholder="Why? (e.g. boring start, watermark showing)"></textarea><div class="btns"><button class="btn no" id="rjgo">Reject case #${c.id}</button><button class="btn ghost" id="rjx">Cancel</button></div></div>`:
  ok?`<div class="btns"><button class="btn no" id="rj">✕ Take back & reject</button><span></span></div><div class="reason" id="rs"><textarea id="why" placeholder="Why?"></textarea><div class="btns"><button class="btn no" id="rjgo">Reject case #${c.id}</button><button class="btn ghost" id="rjx">Cancel</button></div></div>`:''}
  <div class="keys"><kbd>←</kbd> <kbd>→</kbd> move · <kbd>A</kbd> approve · <kbd>R</kbd> reject · <kbd>Space</kbd> play · <kbd>Esc</kbd> close</div>`;
 $('modal').classList.add('on');
 $('copy').onclick=()=>{navigator.clipboard.writeText(c.file); toast('Path copied')};
 if($('ap')) $('ap').onclick=()=>act(c.id,'approve');
 if($('rj')) $('rj').onclick=()=>{$('rs').classList.add('on'); $('why').focus()};
 if($('rjx')) $('rjx').onclick=()=>$('rs').classList.remove('on');
 if($('rjgo')) $('rjgo').onclick=()=>act(c.id,'reject',$('why').value);}
async function act(id,what,reason){const r=await fetch(`/api/case/${id}/${what}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason:reason||''})});
 const j=await r.json(); toast(j.message||j.error||'Done'); await load(id);}
function toast(t){const e=$('toast'); e.textContent=t; e.classList.add('on'); clearTimeout(e._t); e._t=setTimeout(()=>e.classList.remove('on'),2600)}
function close(){$('modal').classList.remove('on'); $('vid').pause(); CUR=-1}
$('close').onclick=close; $('prev').onclick=()=>open(CUR-1); $('next').onclick=()=>open(CUR+1);
$('modal').onclick=e=>{if(e.target.id==='modal') close()};
document.addEventListener('keydown',e=>{if(!$('modal').classList.contains('on')||e.target.tagName==='TEXTAREA') return;
 if(e.key==='Escape') close(); else if(e.key==='ArrowLeft') open(CUR-1); else if(e.key==='ArrowRight') open(CUR+1);
 else if(e.key===' '){e.preventDefault(); const v=$('vid'); v.paused?v.play():v.pause()}
 else if(e.key.toLowerCase()==='a'&&$('ap')) $('ap').click(); else if(e.key.toLowerCase()==='r'&&$('rj')) $('rj').click();});
$('seg').onclick=e=>{if(e.target.dataset.f){F=e.target.dataset.f; document.querySelectorAll('#seg button').forEach(b=>b.classList.toggle('on',b===e.target)); render()}};
load(); setInterval(()=>{if(!$('modal').classList.contains('on')) load()},20000);
</script></body></html>'''
