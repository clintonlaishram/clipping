"""CLI:  .venv/bin/python -m gtc <command>

  bot                     run the Telegram review bot
  demo                    create a fake test clip so the bot sends it for review
  add <video> --heading "..." [--streamer X] [--spice 4] [--caption "..."] [--url U]
                          add your own video file to the review queue
  sample                  render data/renders/sample.mp4 (brand check, no Telegram)
  queue | stats           print queue / stats in the terminal
  scan [--only NAME]      look for new GTA VI streams/clips now
  sources                 list sources waiting to be clipped
  youtube-login           connect your YouTube channel (opens the browser)
  meta-login              connect your Facebook Page + Instagram (uses META_* in .env)
  due                     show approved posts that are due now
  meta-pack               copy upcoming clips + IG/FB captions to data/meta_pack (manual scheduling)
  desk-footage <video> [--name N]
                          prepare a phone clip of the green-screen monitor as a "desk" room (Layout 1)
  process [--source ID] [--candidates-only]
                          find moments in the next (or given) source → clips for review
"""

from __future__ import annotations

import argparse
import sys

from . import DATA


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="gtc", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("bot")
    sub.add_parser("demo")
    sub.add_parser("sample")
    sub.add_parser("queue")
    sub.add_parser("stats")
    sub.add_parser("sources")
    sub.add_parser("youtube-login")
    sub.add_parser("meta-login")
    sub.add_parser("due")
    sub.add_parser("meta-pack")
    df = sub.add_parser("desk-footage")
    df.add_argument("video")
    df.add_argument("--name", default=None)
    pr = sub.add_parser("process")
    pr.add_argument("--source", type=int, default=None)
    pr.add_argument("--candidates-only", action="store_true",
                    help="show hype windows + transcripts, don't call Claude or make clips")
    sq = sub.add_parser("sql", help="read-only SELECT on the database (used by /claude)")
    sq.add_argument("query")
    sc = sub.add_parser("scan")
    sc.add_argument("--only", default=None)
    a = sub.add_parser("add")
    a.add_argument("video")
    a.add_argument("--heading", required=True)
    a.add_argument("--streamer", default="")
    a.add_argument("--spice", type=int, default=3)
    a.add_argument("--caption", default="")
    a.add_argument("--url", default="")
    args = p.parse_args(argv)

    if args.cmd == "bot":
        from .bot import run
        run()
        return

    if args.cmd == "sql":
        from .assistant import readonly_query
        print(readonly_query(args.query))
        return

    from .db import DB
    db = DB()

    if args.cmd in ("demo", "sample"):
        from .render import make_test_source, render_branded
        src = make_test_source(DATA / "clips" / "test_source.mp4", 12)
        if args.cmd == "sample":
            out = render_branded(src, DATA / "renders" / "sample.mp4",
                                 heading="Speed gets WANTED in 10 seconds", case_no=0,
                                 spice=5, bleeps=[[3.0, 3.6]])
            print(f"Rendered {out}")
            return
        cid = db.add_clip(
            status="rerender", streamer="TEST", raw_path=str(src),
            heading="Speed gets WANTED in 10 seconds 💀", spice=5,
            caption="Speed did NOT expect that 😭 #GTA6 #IShowSpeed (credit: @IShowSpeed)",
            bleeps_json=[[3.0, 3.6]], risk_level="low",
            checks_json={"content": {"ok": True, "note": "test clip"},
                         "quality": {"ok": True, "note": "1080×1920 · 12s"},
                         "risk": {"ok": True, "note": "test footage"}},
        )
        print(f"Demo Case #{cid} queued — the running bot will render it and send it for review.")
        return

    if args.cmd == "add":
        from pathlib import Path
        src = Path(args.video).expanduser().resolve()
        if not src.exists():
            sys.exit(f"File not found: {src}")
        cid = db.add_clip(status="rerender", streamer=args.streamer, raw_path=str(src),
                          heading=args.heading, spice=max(1, min(6, args.spice)),
                          caption=args.caption, source_url=args.url)
        print(f"Case #{cid} queued for render + review.")
        return

    if args.cmd == "scan":
        import logging
        from .sources import scan, summary_text
        logging.basicConfig(level=logging.WARNING)
        res = scan(db, only=args.only)
        print(summary_text(res, db) or "Nothing new.")
        for e in res.errors:
            print("  !", e)
        return
    if args.cmd == "youtube-login":
        from . import youtube
        print("A browser window will open — sign in with the Google account that owns your channel and click Allow.")
        print(f"✅ YouTube connected: {youtube.login()}")
        return
    if args.cmd == "meta-login":
        from . import meta
        info = meta.login()
        print(f"✅ Facebook Page: {info['page_name']} ({info['page_id']})")
        print(f"{'✅' if info.get('ig_username') else '❌'} Instagram: "
              f"{'@' + info['ig_username'] if info.get('ig_username') else 'no Instagram account linked to this Page'}")
        print("You can now delete META_USER_TOKEN from .env — a non-expiring Page token was saved.")
        return
    if args.cmd == "desk-footage":
        from .desk import prepare_footage
        print(prepare_footage(args.video, args.name))
        return
    if args.cmd == "meta-pack":
        from .db import DB
        from .publisher import meta_pack
        print(meta_pack(DB()))
        return
    if args.cmd == "due":
        from .publisher import due, texts
        rows = due(db)
        for r in rows:
            c = db.get_clip(r["clip_id"])
            print(f"Case #{c['id']} → {r['platform']}: {texts(c)[r['platform']]}")
        print(f"{len(rows)} post(s) due")
        return
    if args.cmd == "process":
        import logging
        from . import moments
        logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
        logging.getLogger("httpx").setLevel(logging.WARNING)
        row = (db.conn.execute("SELECT * FROM sources WHERE id = ?", (args.source,)).fetchone()
               if args.source else moments.next_source(db))
        if not row:
            sys.exit("No source to process (run: python -m gtc scan)")
        print(f"Source #{row['id']}: {row['streamer']} — {row['title']} ({row['kind']})")
        if args.candidates_only:
            from .config import settings
            cands = (moments.clip_candidates(row)[0] if row["kind"] == "clip"
                     else moments.vod_candidates(row, settings()["moments"]))
            for c in cands:
                print(f"\n--- candidate {c['id']} @ {c['abs_start']:.0f}s · hype {c['hype']} · {c['language']}")
                print("\n".join(c["lines"][:12]) or "(no speech)")
            return
        ids = moments.process_source(db, row)
        print(f"→ {len(ids)} clips queued for review: " + ", ".join(f"Case #{i}" for i in ids))
        return
    if args.cmd == "sources":
        from .sources import describe, pending
        rows = pending(db, 30)
        print("\n".join(describe(r) for r in rows) or "No sources yet — run: python -m gtc scan")
        return

    from . import review as rv
    print(rv.queue_text(db) if args.cmd == "queue" else rv.stats_text(db))


if __name__ == "__main__":
    main()
