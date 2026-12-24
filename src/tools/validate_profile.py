"""Check a company profile JSON. Usage: python3 -I validate_profile.py file.json [...]"""
import json, re, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
TICKERS = {c["t"] for c in json.load(open(ROOT / "companies" / "companies.json"))} | {"INTC"}

def check(p):
    d = json.load(open(p)); E = []
    if d.get("ticker") not in TICKERS: E.append("ticker unknown")
    a = d.get("about") or {}
    for k in ("founded", "hq", "ceo", "what", "story"):
        if not a.get(k): E.append(f"about.{k} missing")
    if d.get("ticker") != "INTC":
        cps = d.get("checkpoints") or []
        if not 3 <= len(cps) <= 4: E.append("checkpoints needs 3-4")
        for i, c in enumerate(cps):
            if c.get("status") not in ("green", "amber", "red"): E.append(f"checkpoints[{i}].status bad")
            for k in ("name", "value", "note"):
                if not c.get(k): E.append(f"checkpoints[{i}].{k} missing")
        pe = d.get("peers") or []
        if not 2 <= len(pe) <= 5: E.append("peers needs 2-5")
        elif pe[0].get("ticker") != d.get("ticker"): E.append("peers[0] must be the company itself")
        for i, x in enumerate(pe):
            for k in ("name", "ticker", "rev", "focus"):
                if not x.get(k): E.append(f"peers[{i}].{k} missing")
            for k in ("growth", "gm"):
                if x.get(k) is not None and not isinstance(x[k], (int, float)): E.append(f"peers[{i}].{k} must be a number or null")
        for i, s in enumerate(d.get("segments") or []):
            if not isinstance(s.get("rev"), (int, float)): E.append(f"segments[{i}].rev must be a number")
            if s.get("op") is not None and not isinstance(s["op"], (int, float)): E.append(f"segments[{i}].op must be a number or null")
    z = d.get("zh") or {}
    za = z.get("about") or {}
    for k in ("what", "story"):
        if not za.get(k): E.append(f"zh.about.{k} missing")
    for k in ("segments", "guidance", "checkpoints", "peers"):
        if len(z.get(k) or []) != len(d.get(k) or []): E.append(f"zh.{k} count differs")
    blob = json.loads(json.dumps(d))
    if re.search(r"https?://", json.dumps(blob)): E.append("no links allowed in profiles")
    return E

bad = 0
for p in sys.argv[1:]:
    try: e = check(p)
    except Exception as ex: e = [f"cannot read: {ex}"]
    print(("OK   " if not e else "FAIL ") + p + ("" if not e else "\n  - " + "\n  - ".join(e))); bad += bool(e)
sys.exit(1 if bad else 0)
