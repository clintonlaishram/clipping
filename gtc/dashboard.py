"""Live status page, served by the bot at http://127.0.0.1:8787 — what the bot is doing,
which clips are being made / rendered / reviewed / scheduled / posted, the mission
research, the upcoming slots and what still has to be made to fill them.

The status page is read-only (database + the bot's job flags). The Planner (/planner, gtc/planner_web.py)
also plays each case's final.mp4 and can approve / reject cases."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import settings
from .db import DB

log = logging.getLogger("gtc.dashboard")

PORT = 8787
STARTED = time.time()
# Jobs set these while they run, e.g. STATE["process"] = {"since": ..., "what": ...}
STATE: dict[str, dict] = {}


def mark(job: str, what: str | None) -> None:
    """Called by the bot's jobs: what="…" when a job starts, None when it ends."""
    if what is None:
        STATE.pop(job, None)
    else:
        STATE[job] = {"what": what, "since": time.time()}


def _rows(db: DB, sql: str, args=()) -> list[dict]:
    return [dict(r) for r in db.conn.execute(sql, args).fetchall()]


def _ago(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        s = (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds()
    except ValueError:
        return ""
    if s < 0:
        return "in " + _span(-s)
    return _span(s) + " ago"


def _span(s: float) -> str:
    s = int(s)
    if s < 90:
        return f"{s}s"
    if s < 5400:
        return f"{s // 60}m"
    if s < 172800:
        return f"{s // 3600}h {s % 3600 // 60}m"
    return f"{s // 86400}d"


def snapshot() -> dict:
    from . import mission as ms
    from .bot import backlog_full, making_hours
    from .review import audience_of, is_paused, slots_for, tz

    db = DB()
    now_l = datetime.now(tz())
    clip_cols = "id, status, streamer, heading, format, lang, scheduled_at, updated_at, created_at, " \
                "reject_reason, moment_json, layout_json"

    def clip_view(r: dict) -> dict:
        m = json.loads(r.get("moment_json") or "{}") if r.get("moment_json") else {}
        lay = json.loads(r.get("layout_json") or "{}") if r.get("layout_json") else {}
        kind = (f"🎭 {m.get('mission', '').title()} {m.get('kind', '')}" if r["format"] == "compare" else
                "🎮 gameplay meme" if lay.get("type") in ("gameplay", "bubble") or m.get("style") == "gameplay" else
                "🎙️ reaction")
        return {"id": r["id"], "status": r["status"], "streamer": r["streamer"], "heading": r["heading"],
                "kind": kind, "lang": r["lang"], "updated": _ago(r["updated_at"]),
                "when": (datetime.fromisoformat(r["scheduled_at"]).astimezone(tz()).strftime("%a %d %b %H:%M")
                         if r.get("scheduled_at") else ""),
                "note": r.get("reject_reason") or ""}

    pipeline = {}
    for st in ("rerender", "ready", "in_review"):
        pipeline[st] = [clip_view(r) for r in _rows(db, f"SELECT {clip_cols} FROM clips WHERE status=? "
                                                        "ORDER BY id", (st,))]
    counts = {r["status"]: r["n"] for r in _rows(db, "SELECT status, COUNT(*) n FROM clips GROUP BY status")}

    processing = _rows(db, "SELECT id, streamer, lang, title, updated_at FROM sources WHERE status='picked'")
    for p in processing:
        p["since"] = _ago(p.pop("updated_at"))
    queue = _rows(db, "SELECT id, streamer, lang, title, priority FROM sources WHERE status='new' AND "
                      "COALESCE(attempts,0) < 3 ORDER BY priority DESC, first_seen DESC LIMIT 10")
    src_counts = {r["status"]: r["n"] for r in _rows(db, "SELECT status, COUNT(*) n FROM sources GROUP BY status")}

    # ---- upcoming slots (next 3 days) and what's missing
    taken = {}
    for r in db.booked():
        if r["scheduled_at"]:
            taken[datetime.fromisoformat(r["scheduled_at"]).astimezone(tz()).strftime("%Y-%m-%d %H:%M")] = r
    days, need = [], {"india": 0, "global": 0}
    for d in range(0, 3):
        date = (now_l + timedelta(days=d)).date()
        slots = []
        for aud in ("global", "india"):
            for s in slots_for(aud):
                h, m = map(int, s.split(":"))
                t = datetime(date.year, date.month, date.day, h, m, tzinfo=tz())
                key = t.strftime("%Y-%m-%d %H:%M")
                c = taken.get(key)
                past = t <= now_l
                if not c and not past:
                    need[aud] += 1
                slots.append({"time": s, "aud": aud, "past": past,
                              "clip": clip_view(dict(c)) if c else None})
        slots.sort(key=lambda x: x["time"])
        days.append({"date": date.strftime("%a %d %b"), "slots": slots})

    # ---- research: missions
    missions = []
    for name in ms.active():
        c = ms.cfg(name)
        hits = _rows(db, "SELECT streamer, used, used_single, method, at FROM mission_hits WHERE mission=? "
                         "ORDER BY streamer", (name,))
        scans = _rows(db, "SELECT streamer, status, method, at FROM mission_scans WHERE mission=? "
                          "ORDER BY at DESC LIMIT 5", (name,))
        for s in scans:
            s["at"] = _ago(s["at"])
        missions.append({"name": name, "title": c.get("title", name),
                         "found": [h["streamer"] for h in hits],
                         "today": {k: f"{ms.built_today(db, name, k)}/{ms.daily_target(name, k)}"
                                   for k in ms.KINDS},
                         "scans": scans})

    events = _rows(db, "SELECT clip_id, kind, detail, at FROM events ORDER BY id DESC LIMIT 25")
    for e in events:
        e["at"] = _ago(e["at"])
    posted = [clip_view(r) for r in _rows(db, f"SELECT {clip_cols} FROM clips WHERE status='posted' "
                                              "ORDER BY updated_at DESC LIMIT 8")]
    fails = _rows(db, "SELECT p.clip_id, p.platform, p.status, p.error, p.next_try FROM posts p "
                      "WHERE p.status IN ('retry','failed') ORDER BY p.id DESC LIMIT 6")
    for f in fails:
        f["next_try"] = _ago(f["next_try"])
        f["error"] = (f["error"] or "")[:110]

    jobs = {k: {"what": v["what"], "for": _span(time.time() - v["since"])} for k, v in STATE.items()}
    return {
        "now": now_l.strftime("%a %d %b %H:%M:%S"),
        "bot": {"pid": os.getpid(), "uptime": _span(time.time() - STARTED), "paused": is_paused(db),
                "backlog_full": backlog_full(db), "jobs": jobs,
                "night_only": not making_hours(),
                "make_hours": settings()["moments"].get("make_hours")},
        "processing": processing, "queue": queue, "src_counts": src_counts,
        "pipeline": pipeline, "counts": counts,
        "days": days, "need": need, "missions": missions,
        "events": events, "posted": posted, "fails": fails,
    }


PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Clipper Dashboard</title>
<style>
:root{--bg:#0e0f13;--card:#171922;--line:#262935;--tx:#e9eaf0;--mut:#8b8fa3;--pink:#ff3d8b;--cy:#38d6f5;
--gr:#3ddc84;--yl:#ffd23d;--rd:#ff5a5a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:14px/1.45 -apple-system,system-ui,sans-serif}
header{display:flex;gap:12px;align-items:center;padding:14px 18px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}
h1{font-size:18px;margin:0}h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:0 0 10px}
.wrap{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px;padding:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;min-width:0}
.wide{grid-column:1/-1}.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;background:#262935;color:var(--mut)}
.ok{background:#14361f;color:var(--gr)}.warn{background:#3a2f0c;color:var(--yl)}.bad{background:#3a1414;color:var(--rd)}.live{background:#0d3240;color:var(--cy)}
.row{display:flex;gap:8px;align-items:baseline;padding:6px 0;border-top:1px solid var(--line)}.row:first-of-type{border-top:0}
.id{color:var(--pink);font-weight:700;min-width:38px}.mut{color:var(--mut)}.grow{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis}
.stats{display:flex;gap:8px;flex-wrap:wrap}.stat{background:#1f2230;border-radius:10px;padding:8px 12px;min-width:84px}
.stat b{display:block;font-size:20px}.days{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.slot{display:flex;gap:8px;padding:5px 0;border-top:1px solid var(--line);align-items:baseline}
.slot .t{min-width:46px;font-variant-numeric:tabular-nums}.empty{color:var(--yl)}.past{opacity:.4}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;background:var(--gr);margin-right:6px;animation:p 1.4s infinite}
@keyframes p{50%{opacity:.25}}small{color:var(--mut)}
</style></head><body>
<header><h1>🎬 Grand Theft Clipper</h1><span id="bot"></span><span class="grow"></span><a href="/planner" style="margin-right:14px;padding:6px 12px;border-radius:10px;background:#ff3d8b;color:#fff;text-decoration:none;font-weight:700">📅 Planner</a><small id="now"></small></header>
<div class="wrap">
 <div class="card wide"><h2>Overview</h2><div class="stats" id="stats"></div></div>
 <div class="card"><h2>Running now</h2><div id="running"></div></div>
 <div class="card"><h2>Clip pipeline</h2><div id="pipe"></div></div>
 <div class="card"><h2>Streams queued to make clips from</h2><div id="queue"></div></div>
 <div class="card wide"><h2>Upcoming schedule &amp; plan</h2><div id="plan"></div><div class="days" id="days"></div></div>
 <div class="card"><h2>Research — story missions</h2><div id="missions"></div></div>
 <div class="card"><h2>Recently posted</h2><div id="posted"></div></div>
 <div class="card"><h2>Upload retries</h2><div id="fails"></div></div>
 <div class="card wide"><h2>Activity log</h2><div id="events"></div></div>
</div>
<script>
const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const LBL={rerender:['🛠️ Rendering','live'],ready:['📤 Sending to Telegram','warn'],in_review:['👀 Waiting for your review','warn']};
const clipRow=c=>`<div class="row"><span class="id">#${c.id}</span><span class="grow">${esc(c.heading)}<br><small>${esc(c.streamer)} · ${esc(c.kind)}${c.when?' · '+esc(c.when):''}</small></span><small>${esc(c.updated)}</small></div>`;
async function load(){
 let d; try{d=await (await fetch('api')).json()}catch(e){$('bot').innerHTML='<span class="pill bad">bot offline</span>';return}
 $('now').textContent=d.now+' IST';
 const b=d.bot; $('bot').innerHTML=`<span class="pill ok"><span class="dot"></span>bot running · up ${b.uptime}</span> `+
  (b.paused?'<span class="pill bad">paused</span> ':'')+(b.night_only?'<span class="pill warn">clip-making waits until '+b.make_hours[0]+' IST (night only)</span>':b.backlog_full?'<span class="pill warn">clip-making paused: a day\'s worth is waiting</span>':'<span class="pill live">making clips</span>');
 const c=d.counts, s=d.src_counts;
 $('stats').innerHTML=[['Rendering',c.rerender],['To Telegram',c.ready],['In review',c.in_review],['Scheduled',c.scheduled],['Posted',c.posted],['Rejected',c.rejected],['Streams queued',s.new],['Streams done',s.done]]
  .map(([k,v])=>`<div class="stat"><b>${v||0}</b><small>${k}</small></div>`).join('');
 let r=''; for(const [k,v] of Object.entries(b.jobs)) r+=`<div class="row"><span class="pill live">${esc(k)}</span><span class="grow">${esc(v.what)}</span><small>${v.for}</small></div>`;
 for(const p of d.processing) r+=`<div class="row"><span class="pill live">making clips</span><span class="grow">${esc(p.streamer)} — ${esc(p.title)}</span><small>${esc(p.since)}</small></div>`;
 $('running').innerHTML=r||'<small>Idle — next check within 10 min.</small>';
 let pp=''; for(const st of ['rerender','ready','in_review']){ for(const x of d.pipeline[st]) pp+=clipRow(x).replace('<small>','<small><span class="pill '+LBL[st][1]+'">'+LBL[st][0]+'</span> ') }
 $('pipe').innerHTML=pp||'<small>Nothing in progress.</small>';
 $('queue').innerHTML=d.queue.map(q=>`<div class="row"><span class="id">${q.lang==='hi'?'🇮🇳':'🌍'}</span><span class="grow">${esc(q.streamer)} — ${esc(q.title)}</span><small>${Math.round(q.priority)}</small></div>`).join('')||'<small>Queue empty — next scan adds new streams.</small>';
 $('plan').innerHTML=`<p>Empty slots in the next 3 days: <b>${d.need.india}</b> 🇮🇳 India · <b>${d.need.global}</b> 🌍 global — the bot makes clips until these are filled.</p>`;
 $('days').innerHTML=d.days.map(day=>`<div><b>${day.date}</b>`+day.slots.map(sl=>`<div class="slot ${sl.past?'past':''}"><span class="t">${sl.time}</span><span>${sl.aud==='india'?'🇮🇳':'🌍'}</span>`+
   (sl.clip?`<span class="grow"><span class="id">#${sl.clip.id}</span> ${esc(sl.clip.heading)}<br><small>${esc(sl.clip.streamer)} · ${esc(sl.clip.kind)}</small></span>`:`<span class="grow ${sl.past?'':'empty'}">${sl.past?'—':'empty — to make'}</span>`)+`</div>`).join('')+`</div>`).join('');
 $('missions').innerHTML=d.missions.map(m=>`<div class="row"><span class="grow"><b>${esc(m.title)}</b><br><small>Today: comparison ${m.today.compare} · single ${m.today.single}<br>Scene found in ${m.found.length}: ${esc(m.found.join(', ')||'none yet')}</small>`+
   m.scans.map(s=>`<br><small>${s.status==='found'?'✅':s.status==='error'?'⚠️':'·'} ${esc(s.streamer)} (${esc(s.method||'')}) ${esc(s.at)}</small>`).join('')+`</span></div>`).join('');
 $('posted').innerHTML=d.posted.map(clipRow).join('')||'<small>None yet.</small>';
 $('fails').innerHTML=d.fails.map(f=>`<div class="row"><span class="id">#${f.clip_id}</span><span class="grow">${esc(f.platform)} — ${esc(f.error)}</span><small>${f.status} ${esc(f.next_try)}</small></div>`).join('')||'<small>No failed uploads.</small>';
 $('events').innerHTML=d.events.map(e=>`<div class="row"><span class="id">${e.clip_id?'#'+e.clip_id:''}</span><span class="pill">${esc(e.kind)}</span><span class="grow">${esc(e.detail)}</span><small>${esc(e.at)}</small></div>`).join('');
}
load(); setInterval(load,10000);
</script></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    def _json(self, obj, code: int = 200) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _planner_get(self) -> bool:
        """The Planner page, its data and the case media. True when handled."""
        import re
        from . import planner_web as pw
        path = self.path.split("?")[0]
        if path in ("/planner", "/planner/"):
            body = pw.PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return True
        if path == "/api/planner":
            try:
                self._json(pw.planner())
            except Exception as e:  # noqa: BLE001
                log.exception("planner data failed")
                self._json({"error": str(e)}, 500)
            return True
        m = re.match(r"^/media/(\d+)/(video\.mp4|thumb\.jpg)$", path)
        if m:
            cid = int(m.group(1))
            f = pw.video_path(cid) if m.group(2) == "video.mp4" else pw.thumb_path(cid)
            if not f:
                self.send_response(404)
                self.end_headers()
                return True
            pw.serve_file(self, f, "video/mp4" if m.group(2) == "video.mp4" else "image/jpeg")
            return True
        return False

    def do_POST(self):  # noqa: N802
        import re
        from . import planner_web as pw
        m = re.match(r"^/api/case/(\d+)/(approve|reject)$", self.path.split("?")[0])
        if not m:
            self._json({"error": "not found"}, 404)
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}") if n else {}
            cid = int(m.group(1))
            msg = pw.approve(cid) if m.group(2) == "approve" else pw.reject(cid, data.get("reason", ""))
            self._json({"ok": True, "message": msg})
        except Exception as e:  # noqa: BLE001
            self._json({"ok": False, "error": str(e)}, 400)

    def do_GET(self):  # noqa: N802
        if self._planner_get():
            return
        if self.path.startswith("/api"):
            try:
                body, ctype, code = json.dumps(snapshot()).encode(), "application/json", 200
            except Exception as e:  # noqa: BLE001
                log.exception("dashboard snapshot failed")
                body, ctype, code = json.dumps({"error": str(e)}).encode(), "application/json", 500
        elif self.path in ("/", "/index.html"):
            body, ctype, code = PAGE.encode(), "text/html; charset=utf-8", 200
        else:
            body, ctype, code = b"not found", "text/plain", 404
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # keep the bot log clean
        pass


def start(port: int | None = None) -> None:
    """Runs the page in a background thread (localhost only)."""
    port = port or int(settings().get("dashboard", {}).get("port", PORT))
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    except OSError as e:
        log.warning("dashboard not started (%s)", e)
        return
    threading.Thread(target=srv.serve_forever, daemon=True, name="dashboard").start()
    log.info("dashboard on http://127.0.0.1:%d", port)
