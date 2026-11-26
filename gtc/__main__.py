"""CLI:  .venv/bin/python -m gtc <command>

  bot                     run the Telegram review bot
  demo                    create a fake test clip so the bot sends it for review
  add <video> --heading "..." [--streamer X] [--spice 4] [--caption "..."] [--url U]
                          add your own video file to the review queue
  sample                  render data/renders/sample.mp4 (brand check, no Telegram)
  queue | stats           print queue / stats in the terminal
  scan [--only NAME]      look for new GTA VI streams/clips now
  sources                 list sources waiting to be clipped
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
    pr = sub.add_parser("process")
    pr.add_argument("--source", type=int, default=None)
    pr.add_argument("--candidates-only", action="store_true",
                    help="show hype windows + transcripts, don't call Claude or make clips")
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
