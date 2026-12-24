#!/usr/bin/env python3
"""Store weekly company briefs in the app's SQLite archive.

Usage: python3 -I ingest_co.py <app_folder> <brief.json> [<brief.json> ...]

Each file is checked with validate_co.py first. A brief that fails is skipped
(and the script exits 1 at the end), so one bad company never blocks the rest.
Stored in <app>/intel.db, table company_briefs (ticker, week_of) -> data_json,
and copied to companies/data/<TICKER>/<week_of>.json as the readable source copy.
"""
import json, sys, sqlite3, pathlib, datetime, subprocess

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    app = pathlib.Path(sys.argv[1])
    db = sqlite3.connect(app / "intel.db")
    db.execute("""CREATE TABLE IF NOT EXISTS company_briefs(
        ticker TEXT NOT NULL, week_of TEXT NOT NULL, price REAL, week_change_pct REAL,
        headline TEXT, data_json TEXT NOT NULL, added_at TEXT NOT NULL,
        PRIMARY KEY(ticker, week_of))""")
    bad = 0
    for f in sys.argv[2:]:
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "validate_co.py"), f], capture_output=True, text=True)
        if r.returncode:
            print(r.stdout.strip()); bad += 1; continue
        d = json.load(open(f, encoding="utf-8"))
        db.execute("INSERT OR REPLACE INTO company_briefs VALUES (?,?,?,?,?,?,?)",
                   (d["ticker"], d["week_of"], d.get("price"), d.get("week_change_pct"), d.get("headline"),
                    json.dumps(d, ensure_ascii=False), datetime.datetime.now(datetime.timezone.utc).isoformat()))
        out = ROOT / "companies" / "data" / d["ticker"]
        out.mkdir(parents=True, exist_ok=True)
        (out / f'{d["week_of"]}.json').write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f'stored {d["ticker"]} week of {d["week_of"]}')
    db.commit()
    n = db.execute("SELECT COUNT(*) FROM company_briefs").fetchone()[0]
    print(f"company briefs in archive: {n}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
