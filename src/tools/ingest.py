#!/usr/bin/env python3
"""Add (or replace) one brief edition in the app's SQLite archive.

Usage: python3 -I ingest.py <app_folder> <edition.json> [<folder_with_3_charts>]

edition.json must hold the fields listed in SKILL.md (id, date, session, price, ...).
Charts (chart-30d.png, chart-1y.png, chart-targets.png) are copied into
<app_folder>/img/<id>/ so each dated page keeps its own charts.
Re-running for the same id replaces that edition (safe to retry)."""
import json, sqlite3, sys, shutil, pathlib, re, datetime

REQUIRED = ["id", "date", "session", "edition", "price", "change_pct", "close_line", "range_52w",
            "headline", "tldr", "returns", "short_term", "long_term", "levels", "candle_note",
            "averages", "news", "unconfirmed", "targets", "ratings", "analyst_note",
            "fundamentals_period", "fundamentals", "fundamentals_note", "catalysts", "sources"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS editions(
  id TEXT PRIMARY KEY,          -- e.g. 2026-12-23-pm
  date TEXT NOT NULL,           -- YYYY-MM-DD (Malaysia date of the brief)
  session TEXT NOT NULL,        -- AM or PM
  price REAL, change_pct REAL,
  headline TEXT,                -- one line for lists
  data_json TEXT,               -- full edition; NULL = summary row only
  has_charts INTEGER DEFAULT 0,
  added_at TEXT
);"""

def db_connect(app):
    con = sqlite3.connect(str(pathlib.Path(app) / "intel.db"))
    con.execute(SCHEMA)
    return con

def main():
    app = pathlib.Path(sys.argv[1]); src = pathlib.Path(sys.argv[2])
    charts = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
    d = json.loads(src.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if k not in d]
    if missing:
        sys.exit(f"edition.json is missing: {missing}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-(am|pm)", d["id"]):
        sys.exit("id must look like 2026-12-23-pm")
    # Links are allowed only as the "url" of a news or unconfirmed item: plain https, no redirect.
    def ok_url(u):
        return (isinstance(u, str) and re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s\"<>']*)?", u)
                and not re.search(r"(^|\.)(google\.com|bit\.ly|t\.co|lnkd\.in)$", u.split("/")[2]))
    for key in ("news", "unconfirmed", "target_notes"):
        for it in d.get(key, []):
            if "url" in it and not ok_url(it["url"]):
                sys.exit(f"bad url in {key}: use the article's own https link (no Google redirect)")
    rest = json.loads(json.dumps(d))
    for key in ("news", "unconfirmed", "target_notes"):
        for it in rest.get(key, []):
            it.pop("url", None)
    if re.search(r"https?://", json.dumps(rest)):
        sys.exit("edition.json holds a web link outside news/unconfirmed/target_notes url fields")
    has = 0
    if charts:
        dest = app / "img" / d["id"]; dest.mkdir(parents=True, exist_ok=True)
        for n in ("chart-30d.png", "chart-1y.png", "chart-targets.png"):
            p = charts / n
            if p.exists() and p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n":
                if p.resolve() != (dest / n).resolve():
                    shutil.copyfile(p, dest / n)
                has += 1
        has = 1 if has == 3 else 0
    if not has:
        dest = app / "img" / d["id"]
        has = 1 if all((dest / n).exists() for n in ("chart-30d.png", "chart-1y.png", "chart-targets.png")) else 0
    con = db_connect(app)
    con.execute("INSERT OR REPLACE INTO editions VALUES(?,?,?,?,?,?,?,?,?)",
                (d["id"], d["date"], d["session"].upper(), d["price"], d["change_pct"],
                 d.get("short_headline") or d["headline"][:110], json.dumps(d, ensure_ascii=False), has,
                 datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")))
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM editions").fetchone()[0]
    print(f"stored {d['id']} (charts: {'yes' if has else 'no'}); archive now has {n} editions")

if __name__ == "__main__":
    main()
