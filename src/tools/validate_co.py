"""Check a weekly company brief JSON. Usage: python3 -I validate_co.py file.json [...]"""
import json, re, sys
URL = re.compile(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s\"<>']*)?")
BAD_HOSTS = ("google.com", "bit.ly", "t.co", "lnkd.in")
VIEWS = {"Bullish", "Neutral", "Bearish"}
TONES = {"up", "down", "am", "neu"}

def ok_url(u):
    if not isinstance(u, str) or not URL.fullmatch(u):
        return False
    host = u.split("/")[2].lower()
    return not any(host == h or host.endswith("." + h) for h in BAD_HOSTS)

def check(path):
    errs = []
    d = json.load(open(path))
    tickers = {c["t"] for c in json.load(open(__file__.rsplit("/", 2)[0] + "/companies/companies.json"))}
    if d.get("ticker") not in tickers: errs.append("ticker not in companies.json")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("week_of", ""))): errs.append("week_of must be YYYY-MM-DD")
    for k in ("headline", "tldr", "short_term", "long_term", "news", "analysts", "fundamentals", "products", "catalysts", "zh"):
        if k not in d: errs.append(f"missing {k}")
    if errs: return errs
    if not isinstance(d.get("price"), (int, float)): errs.append("price must be a number")
    for k in ("short_term", "long_term"):
        if d[k].get("view") not in VIEWS: errs.append(f"{k}.view must be Bullish/Neutral/Bearish")
    if not 3 <= len(d["news"]) <= 10: errs.append("news needs 3-10 items")
    for i, n in enumerate(d["news"]):
        for k in ("tag", "tone", "title", "text", "source"):
            if not n.get(k): errs.append(f"news[{i}] missing {k}")
        if n.get("tone") not in TONES: errs.append(f"news[{i}].tone bad")
        if "url" in n and not ok_url(n["url"]): errs.append(f"news[{i}].url not a plain https article link")
        if n.get("points") is not None and not (isinstance(n["points"], list) and 2 <= len(n["points"]) <= 6): errs.append(f"news[{i}].points needs 2-6 short lines")
        zn = (d.get("zh") or {}).get("news") or []
        if n.get("points") and i < len(zn) and len(zn[i].get("points") or []) != len(n["points"]): errs.append(f"zh.news[{i}].points count differs")
    for i, u in enumerate(d.get("unconfirmed", [])):
        if "url" in u and not ok_url(u["url"]): errs.append(f"unconfirmed[{i}].url bad")
    for grp in ("on_sale", "coming"):
        for i, p in enumerate(d["products"].get(grp, [])):
            for k in ("name", "kind", "what", "date", "src"):
                if not p.get(k): errs.append(f"products.{grp}[{i}] missing {k}")
            if "url" in p and not ok_url(p["url"]): errs.append(f"products.{grp}[{i}].url bad")
    calls = (d.get("analysts") or {}).get("calls") or []
    for i, c in enumerate(calls):
        for k in ("firm", "target", "date", "why", "source"):
            if not c.get(k): errs.append(f"analysts.calls[{i}] missing {k}")
        if "url" in c and not ok_url(c["url"]): errs.append(f"analysts.calls[{i}].url bad")
    if calls and len((d.get("zh") or {}).get("analyst_calls") or []) != len(calls): errs.append("zh.analyst_calls count differs")
    if not (d.get("analysts") or {}).get("my_view"): errs.append("analysts.my_view missing (Claude's own read of the targets)")
    for r in d["fundamentals"]:
        if len(r) != 3 or r[2] not in VIEWS: errs.append(f"fundamentals row bad: {r}")
    # links only in url fields
    rest = json.loads(json.dumps(d))
    def strip(o):
        if isinstance(o, dict):
            o.pop("url", None); [strip(v) for v in o.values()]
        elif isinstance(o, list):
            [strip(v) for v in o]
    strip(rest)
    if re.search(r"https?://", json.dumps(rest)): errs.append("web link outside a url field")
    z = d["zh"]
    if len(z.get("news", [])) != len(d["news"]): errs.append("zh.news count differs")
    if len(z.get("unconfirmed", [])) != len(d.get("unconfirmed", [])): errs.append("zh.unconfirmed count differs")
    if len(z.get("fundamentals_labels", [])) != len(d["fundamentals"]): errs.append("zh.fundamentals_labels count differs")
    if len(z.get("catalysts", [])) != len(d["catalysts"]): errs.append("zh.catalysts count differs")
    for grp in ("on_sale", "coming"):
        if len(z.get("products", {}).get(grp, [])) != len(d["products"].get(grp, [])): errs.append(f"zh.products.{grp} count differs")
    for k in ("headline", "tldr", "short_term_text", "long_term_text"):
        if not z.get(k): errs.append(f"zh.{k} missing")
    return errs

bad = 0
for p in sys.argv[1:]:
    try:
        e = check(p)
    except Exception as ex:
        e = [f"cannot read: {ex}"]
    print(("OK   " if not e else "FAIL ") + p + ("" if not e else "\n  - " + "\n  - ".join(e)))
    bad += bool(e)
sys.exit(1 if bad else 0)
