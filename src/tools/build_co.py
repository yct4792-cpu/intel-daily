#!/usr/bin/env python3
"""Build one page per company from the weekly briefs in <app>/intel.db (table company_briefs).

Usage: python3 -I build_co.py <app_folder>

Writes  co/<TICKER>.html              newest weekly brief
        co/<TICKER>-<week_of>.html    each older weekly brief (History tab)
Uses the same look (styles), tab bar, EN/中文 switch and company menu as the Intel pages.
"""
import json, sys, re, sqlite3, pathlib, datetime

TOOLS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import build as B  # noqa: E402  (shared helpers: T, e, money, pct, tone, view_pill, link_btn, safe_url, products_block, cosel)

T, e, money, pct, tone, view_pill = B.T, B.e, B.money, B.pct, B.tone, B.view_pill
B.DICT.update({"Customers": "客户", "Rivals": "竞争对手", "Hot": "热点", "CEO": "CEO", "Deal": "交易", "Market": "市场", "People": "人事", "Analyst": "分析师", "Consensus": "共识均价",
               "Street high": "最高目标价", "Street low": "最低目标价"})
STYLES = "\n".join(re.findall(r"<style>.*?</style>", B.TEMPLATE, re.S))
COS = {c["t"]: c for c in json.loads((TOOLS.parent / "companies" / "companies.json").read_text(encoding="utf-8"))}


def wk_label(w):
    d = datetime.date.fromisoformat(w)
    return T(f"Week of {d.strftime('%d %b %Y')}", f"{d.year}年{d.month}月{d.day}日这一周")


def merge_products(d):
    pr = json.loads(json.dumps(d.get("products") or {}))
    zp = (d.get("zh") or {}).get("products") or {}
    for grp in ("on_sale", "coming"):
        for i, p in enumerate(pr.get(grp, [])):
            z = (zp.get(grp) or [{}] * 99)[i] if i < len(zp.get(grp) or []) else {}
            for k in ("kind", "what", "date", "status"):
                if z.get(k):
                    p[k + "_zh"] = z[k]
            p.setdefault("status", "")
    pr["checked"] = d.get("written", "")
    return pr


def load_profile(tk):
    p = TOOLS.parent / "companies" / "profiles" / f"{tk}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def bn(v):
    """$ billions to text; small values in millions."""
    if v is None: return "—"
    a = abs(v); s = "−" if v < 0 else ""
    return f"{s}${a:,.1f}B" if a >= 1 else f"{s}${a*1000:,.0f}M"


about_block = B.about_block


def profile_blocks(pf, tk):
    out = {"CHECK": "", "SEG": "", "VAL": "", "PEERS": "", "ABOUT": about_block(pf)}
    if not pf: return out
    z = pf.get("zh") or {}
    sc = {"green": ("var(--up)", "On track", "达标"), "amber": ("var(--amber)", "Watch", "观察"), "red": ("var(--down)", "Off track", "未达标")}
    cps = pf.get("checkpoints") or []; zc = z.get("checkpoints") or []
    if cps:
        rows = ""
        for i, x in enumerate(cps):
            q = zc[i] if i < len(zc) else {}; col, en_s, zh_s = sc.get(x["status"], sc["amber"])
            rows += (f'<div class="sp"><i style="background:{col}"></i><div><div class="spn">{T(x["name"], q.get("name"))} '
                     f'<span class="small" style="color:{col};font-weight:700">· {T(en_s, zh_s)}</span></div>'
                     f'<div class="spv">{T(x["value"], q.get("value"))}</div><div class="small">{T(x["note"], q.get("note"))}</div></div></div>')
        out["CHECK"] = (f'<div class="card"><h2>🧩 {T("Thesis checkpoints","投资论点检查点")}</h2>{rows}<div class="small" style="margin-top:8px">'
                        f'{T("These checkpoints are my picks of what decides the long-term case, coloured from the latest reported numbers. Not advice.","这些检查点是我挑选的、决定长期投资逻辑的关键，颜色依据最新公布的数字判断。不构成投资建议。")} {e(pf.get("as_of",""))}</div></div>')
    segs = pf.get("segments") or []; zs = z.get("segments") or []
    if segs:
        mx = max(x["rev"] for x in segs) or 1; seg = ""
        for i, x in enumerate(segs):
            op = x.get("op")
            pl = "" if op is None else f'<div class="small">{T("Operating profit","经营利润") if op >= 0 else T("Operating loss","经营亏损")}: <b class="{tone(op)}">{bn(op)}</b></div>'
            seg += (f'<div style="padding:8px 0;border-bottom:1px solid var(--line)"><div style="display:flex;justify-content:space-between;font-size:14px;gap:8px"><span>{T(x["name"], zs[i] if i < len(zs) else None)}</span><b>{bn(x["rev"])}</b></div>'
                    f'<div class="track" style="margin:6px 0 4px"><div class="fill" style="width:{x["rev"]/mx*100:.0f}%;background:var(--blue)"></div></div>{pl}</div>')
        out["SEG"] = f'<div class="card"><h2>🧱 {T("Where the money comes from","收入来源")}</h2>{seg}<div class="small" style="margin-top:8px">{T(pf.get("segments_note",""), z.get("segments_note"))}</div></div>'
    b = pf.get("balance") or {}; val = []
    for k, en_, zh_ in (("cash_bn","Cash","现金"), ("debt_bn","Debt","债务"), ("fcf_ttm_bn","Free cash flow, 12 months","过去12个月自由现金流")):
        if isinstance(b.get(k), (int, float)): val.append((T(en_, zh_), bn(b[k])))
    zg = z.get("guidance") or []
    for i, (x, y) in enumerate(pf.get("guidance") or []):
        val.append((T(x, zg[i] if i < len(zg) else None), e(y)))
    if pf.get("big_holder"):
        val.append((T("Big shareholder","大股东"), T(pf["big_holder"], z.get("big_holder"))))
    if val:
        out["VAL"] = (f'<div class="card"><h2>💰 {T("Cash, debt and guidance","现金、债务与指引")}</h2>' +
                      "".join(f'<div class="row"><span>{x}</span><b style="text-align:right">{y}</b></div>' for x, y in val) +
                      (f'<div class="small" style="margin-top:8px">{T("Balance source","资产负债来源")}: {e(b.get("source",""))}</div>' if b.get("source") else "") + '</div>')
    peers = pf.get("peers") or []; zp = z.get("peers") or []
    if peers:
        gms = [x["gm"] for x in peers if isinstance(x.get("gm"), (int, float))]; gmx = max(gms) if gms else 1
        pr = ""
        for i, x in enumerate(peers):
            me = x["ticker"] == tk; g = x.get("growth"); gm = x.get("gm")
            bar = f'<div class="track" style="margin:6px 0 4px"><div class="fill" style="width:{gm/gmx*100:.0f}%;background:{"var(--blue)" if me else "#8a94a6"}"></div></div>' if isinstance(gm, (int, float)) else ""
            pr += (f'<div class="peer{" me" if me else ""}"><div class="pt"><b>{e(x["name"])}</b> <span class="small">{e(x["ticker"])}</span></div>'
                   f'<div class="pg"><div><div class="label">{T("Revenue","营收")}</div><b>{e(x["rev"])}</b></div>'
                   f'<div><div class="label">{T("Growth","增长")}</div><b class="{tone(g) if isinstance(g,(int,float)) else ""}">{pct(g) if isinstance(g,(int,float)) else "—"}</b></div>'
                   f'<div><div class="label">{T("Margin","毛利率")}</div><b>{f"{gm:g}%" if isinstance(gm,(int,float)) else "—"}</b></div></div>'
                   f'{bar}<div class="small">{T(x["focus"], zp[i] if i < len(zp) else None)}</div></div>')
        out["PEERS"] = (f'<div class="card"><h2>⚔️ {T("Versus rivals","对比竞争对手")}</h2><div class="body" style="margin-bottom:8px">{T(pf.get("peers_takeaway",""), z.get("peers_takeaway"))}</div>{pr}'
                        f'<div class="small" style="margin-top:8px">{T(pf.get("peers_note",""), z.get("peers_note"))} {T("Margin = gross margin.","毛利率＝毛利率。")}</div></div>')
    return out


def page(d, weeks, cur_week):
    c = COS[d["ticker"]]; z = d.get("zh") or {}; P = "../"
    price = d.get("price"); tk = d["ticker"]; sym = f'{c["ex"]}:{tk}'
    wc = d.get("week_change_pct")
    # glance
    g = []
    r52 = d.get("range_52w")
    if r52 and price:
        lo, hi = r52; pos = max(0, min(100, (price - lo) / (hi - lo) * 100 if hi > lo else 50))
        g.append(f'<div class="card kpi"><div class="label">{T("52-week range","52周区间")}</div><div class="track" style="margin:8px 0 4px"><div class="fill" style="width:{pos:.0f}%;background:var(--blue)"></div></div><div class="small">${lo:,.2f} · <b>{pos:.0f}%</b> · ${hi:,.2f}</div></div>')
    if wc is not None:
        g.append(f'<div class="card kpi"><div class="label">{T("Past week","近一周")}</div><div class="big {tone(wc)}">{pct(wc)}</div>' + (f'<div class="small">{T("Year to date","年初至今")} {pct(d["ytd_pct"])}</div>' if d.get("ytd_pct") is not None else "") + '</div>')
    if d.get("market_cap"):
        g.append(f'<div class="card kpi"><div class="label">{T("Market value","市值")}</div><div class="big">{e(d["market_cap"])}</div></div>')
    g.append(f'<div class="card kpi"><div class="label">{T("Next results","下次财报")}</div><div class="big" style="font-size:20px">{e(d.get("next_earnings") or "—")}</div></div>')
    glance = f'<div class="grid g2">{"".join(g)}</div>'

    # news + rumours with pop-ups
    zn = z.get("news", []); news = ""; modals = ""
    for i, n in enumerate(d["news"]):
        nz = zn[i] if i < len(zn) else {}
        tag, title, text = T(n["tag"], nz.get("tag")), T(n["title"], nz.get("title")), T(n["text"], nz.get("text"))
        det = (f'<div class="mb" style="margin-top:10px">{T(n["detail"], nz.get("detail"))}</div>' if n.get("detail") else "") + B.points_html(n, nz)
        news += (f'<a class="card ncard" href="#news-{i}"><span class="pill p-{e(n.get("tone","neu"))}">{tag}</span>'
                 f'<div class="nt">{title}</div><div class="body ntext">{text}</div><div class="more">{T("Read more ›","查看详情 ›")}</div></a>')
        modals += (f'<div class="modal" id="news-{i}" role="dialog" aria-modal="true"><div class="sheet"><a class="x" href="#_" aria-label="Close">×</a>'
                   f'<span class="pill p-{e(n.get("tone","neu"))}">{tag}</span><div class="mt">{title}</div><div class="mb">{text}</div>{det}'
                   f'<div class="meta small">{T("Source","来源")}: {e(n["source"])} · {wk_label(d["week_of"])}<br>{T("Check the source before acting on it.","采取行动前请先核对原始来源。")}</div>'
                   f'<div class="mbtns">{B.link_btn(n.get("url"))}<a href="#_" class="sbtn">{T("Close","关闭")}</a></div></div></div>')
    zu = z.get("unconfirmed", []); unconf = ""
    for i, u in enumerate(d.get("unconfirmed", [])):
        ut = T(u["text"], zu[i] if i < len(zu) else None)
        unconf += f'<a class="rrow" href="#rumor-{i}"><span>• {ut}</span><span class="small">{e(u["source"])} ›</span></a>'
        modals += (f'<div class="modal" id="rumor-{i}" role="dialog" aria-modal="true"><div class="sheet"><a class="x" href="#_" aria-label="Close">×</a>'
                   f'<span class="pill p-am">🛡️ {T("Unconfirmed","未经证实")}</span><div class="mb" style="margin-top:12px">{ut}</div>'
                   f'<div class="meta small">{T("Source","来源")}: {e(u["source"])}<br>{T("Single-source or conflicting report.","单一来源或说法不一的报道。")}</div>'
                   f'<div class="mbtns">{B.link_btn(u.get("url"))}<a href="#_" class="sbtn">{T("Close","关闭")}</a></div></div></div>')
    unconf = unconf or f'<div class="small" style="margin-top:8px">{T("Nothing unconfirmed this week.","本周没有未经证实的消息。")}</div>'

    # analysts
    a = d.get("analysts") or {}
    rows = [(k, a.get(f)) for k, f in (("Street high", "high"), ("Consensus", "consensus_target"), ("Street low", "low")) if isinstance(a.get(f), (int, float))]
    tg = ""
    if rows and price:
        tmax = max([v for _, v in rows] + [price] + [x.get("target") for x in (a.get("calls") or []) if isinstance(x.get("target"), (int, float))]) * 1.07
        tg = "".join(f'<div class="tg"><span>{T(k)}</span><div class="track"><div class="fill" style="width:{v/tmax*100:.1f}%;background:var(--{tone(v-price)})"></div><i class="pm" style="left:{price/tmax*100:.1f}%"></i></div><b class="{tone(v-price)}">${v:,.0f} · {pct(round((v/price-1)*100))}</b></div>' for k, v in rows)
    calls = a.get("calls") or []; zcalls = z.get("analyst_calls") or []
    callrows = ""
    for i, x in enumerate(calls):
        v = x.get("target")
        if not isinstance(v, (int, float)) or not price: continue
        tmax = tmax if rows else max(v, price) * 1.07
        callrows += (f'<a class="tg tga" href="#call-{i}"><span>{e(x.get("firm",""))}</span><div class="track"><div class="fill" style="width:{min(v/tmax,1)*100:.1f}%;background:var(--{tone(v-price)})"></div><i class="pm" style="left:{price/tmax*100:.1f}%"></i></div><b class="{tone(v-price)}">${v:,.0f} · {pct(round((v/price-1)*100))} ›</b></a>')
        modals += B.call_modal(f"call-{i}", x, zcalls[i] if i < len(zcalls) else {}, price)
    if callrows:
        tg += (f'<div class="label" style="margin-top:12px">{T("Recent calls","近期分析师观点")}</div>{callrows}'
               f'<div class="small" style="margin-top:6px;color:var(--blue)">{T("Tap a firm to see who set the target and why.","点击机构，查看目标价出自谁、理由是什么。")}</div>')
    rt = {k: v for k, v in (a.get("ratings") or {}).items() if isinstance(v, int) and v > 0}; rtot = sum(rt.values())
    rcol = {"Strong Buy": "#0a7a33", "Buy": "var(--up)", "Hold": "#8a94a6", "Sell": "var(--down)", "Strong Sell": "#a01818"}
    rbar = "".join(f'<div style="width:{n/rtot*100:.1f}%;background:{rcol.get(k,"#8a94a6")}">{n if n/rtot>0.08 else ""}</div>' for k, n in rt.items()) if rtot else ""
    rpills = "".join(f'<span class="pill {"p-up" if "Buy" in k else ("p-down" if "Sell" in k else "p-neu")}">{n} {T(k)}</span>' for k, n in rt.items())
    ratings = (f'<div class="card"><h2>{T(f"Ratings mix ({rtot} analysts)", f"评级分布（{rtot} 位分析师）")}</h2><div class="rbar">{rbar}</div>'
               f'<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px">{rpills}</div></div>') if rtot else ""
    zf = z.get("fundamentals_labels", [])
    funds = "".join(f'<div class="row"><span>{T(x, zf[i] if i < len(zf) else None)}</span><b>{e(y)}</b>{view_pill(v)}</div>' for i, (x, y, v) in enumerate(d["fundamentals"]))
    zc = z.get("catalysts", [])
    cats = "".join(f'<div class="ev"><b>{T(x, zc[i][0] if i < len(zc) else None)}</b><br>{T(y, zc[i][1] if i < len(zc) else None)}</div>' for i, (x, y) in enumerate(d["catalysts"]))
    lv = d.get("levels") or {}
    lvl = ""
    if lv:
        lvl = (f'<div class="card"><h2>🎯 {T("Key price levels","关键价位")}</h2><div class="grid g2">'
               + (f'<div class="card kpi"><div class="label">{T("Support","支撑")}</div><div class="big down">${lv["support"]:,.2f}</div></div>' if isinstance(lv.get("support"), (int, float)) else "")
               + (f'<div class="card kpi"><div class="label">{T("Resistance","阻力")}</div><div class="big up">${lv["resistance"]:,.2f}</div></div>' if isinstance(lv.get("resistance"), (int, float)) else "")
               + f'</div><div class="body" style="margin-top:6px">{T(lv.get("text",""), z.get("levels_text"))}</div></div>')
    hist = "".join(
        (f'<div class="row cur"><span>{wk_label(w)}<br><span class="small">{T(h or "", None)}</span></span><b>{money(p) if p else ""}</b></div>' if w == cur_week else
         f'<a class="row" href="{tk}{"" if w == weeks[0][0] else "-" + w}.html"><span>{wk_label(w)}<br><span class="small">{T(h or "", None)}</span></span><b>{money(p) if p else ""}</b></a>')
        for w, p, h in weeks)
    others = "".join(f'<a class="pill p-neu" style="text-decoration:none" href="{t}.html">{e(c2["name"])}</a>' for t, c2 in COS.items() if t != tk)
    banner = "" if cur_week == weeks[0][0] else f'<a class="oldbar" href="{tk}.html">📅 {T("You are viewing an older weekly brief. Tap for the newest.","你正在查看旧的周报。点此查看最新一期。")}</a>'
    pr = B.products_block(merge_products(d))
    PB = profile_blocks(load_profile(tk), tk)
    name = T(c["name"], c["zh"] if c["zh"] != c["name"] else None)

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(c["name"])} weekly · Intel Daily</title>
<meta name="theme-color" content="#003c71">
<link rel="manifest" href="{P}manifest.json"><link rel="icon" href="{P}icon-192.png"><link rel="apple-touch-icon" href="{P}icon-180.png">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">
<script>try{{if(localStorage.getItem("intel-lang")==="zh")document.documentElement.setAttribute("data-lang","zh")}}catch(e){{}}</script>
{STYLES}
</head>
<body>
<input class="tab" type="radio" name="tab" id="t1" checked><input class="tab" type="radio" name="tab" id="t2"><input class="tab" type="radio" name="tab" id="t3"><input class="tab" type="radio" name="tab" id="t4"><input class="tab" type="radio" name="tab" id="t5"><input class="tab" type="radio" name="tab" id="t6"><input class="tab" type="radio" name="tab" id="t7"><input class="tab" type="radio" name="tab" id="t8">
<header><div style="background:linear-gradient(135deg,var(--hero1),var(--hero2));color:#fff;padding:calc(14px + env(safe-area-inset-top)) 16px 16px"><div style="max-width:760px;margin:0 auto">
<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">{B.cosel(P, tk)}<div class="langsw"><a href="#" data-l="en">EN</a><a href="#" data-l="zh">中文</a></div></div>
<div style="font-size:12px;letter-spacing:1px;opacity:.85;margin-top:8px">{e(c["name"].upper())} · {tk} · {T("WEEKLY BRIEF","周报")} · {wk_label(d["week_of"])}</div>
<div style="display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;margin-top:4px"><div style="font-size:40px;font-weight:800;line-height:1.05">{money(price) if price else "—"}</div>
{f'<div class="hchg {tone(wc)}" style="font-size:20px;font-weight:700">{"▲ " if wc > 0 else "▼ " if wc < 0 else ""}{pct(wc)} {T("this week","本周")}</div>' if wc is not None else ""}</div>
<div style="font-size:12px;opacity:.85;margin-top:4px">{T("Close","收盘")} {e(d.get("price_date",""))}</div>
</div></div></header>
<main>
{banner}
<section class="panel" id="p1">
<div class="card"><div class="label">🔴 {T("Live price (about 15 minutes delayed)","实时股价（约延迟15分钟）")}</div><div class="live" id="tvQuote"></div>
<div class="small tvnote">{T("The big price above is from the weekly brief. Live data from TradingView.","上方大字股价来自周报。实时数据来自 TradingView。")}</div></div>
<div class="card" style="border-left:5px solid var(--amber)"><div class="label" style="color:var(--amber)">⚡ {T("This week's main story","本周要闻")}</div><div class="body" style="margin-top:6px">{T(d["headline"], z.get("headline"))}</div></div>
{glance}
<div class="card"><div class="label">TL;DR</div><div class="body" style="margin-top:6px">{T(d["tldr"], z.get("tldr"))}</div>
<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px"><span class="small">{T("Short term","短期")}</span>{view_pill(d["short_term"]["view"])}<span class="small" style="margin-left:6px">{T("Long term","长期")}</span>{view_pill(d["long_term"]["view"])}</div></div>
{PB["CHECK"]}
</section>
<section class="panel" id="p2">
<div class="card"><h2>🕹️ {T("Live chart: drag, pinch or scroll to move and zoom","实时图表：可拖动、双指缩放或滚动")}</h2><div class="livechart" id="tvChart"></div></div>
{lvl}
</section>
<section class="panel" id="p3">
{news}
<div class="card" style="border-color:var(--amber)"><div class="label" style="color:var(--amber)">🛡️ {T("Unconfirmed: not used in the analysis","未经证实：未用于分析")}</div>{unconf}</div>
</section>
<section class="panel" id="p4">
{f'<div class="card"><h2>🏦 {T("Targets vs the brief price","目标价对比周报股价")}</h2>{tg}<div class="small" style="margin-top:8px">{T("Black line = the brief price.","黑线＝周报股价。")}</div></div>' if tg else ""}
{ratings}
<div class="card"><div class="body">{T(a.get("note",""), z.get("analyst_note"))}</div></div>
{B.my_view_card(a.get("my_view"), z.get("my_view"))}
</section>
<section class="panel" id="p5">
{PB["ABOUT"]}
{PB["SEG"]}
<div class="card"><h2>🏭 {T("Scorecard","业绩记分卡")} <span class="small" style="font-weight:400">{T(d.get("fundamentals_period",""), z.get("fundamentals_period"))}</span></h2>{funds}</div>
{PB["VAL"]}
{PB["PEERS"]}
<div class="card"><h2>📊 {T("Financials (live)","财务数据（实时）")}</h2><div id="tvFin" style="height:520px"></div></div>
</section>
<section class="panel" id="p8">
{pr}
</section>
<section class="panel" id="p6">
<div class="card"><div style="display:flex;justify-content:space-between;align-items:center"><h2 style="margin:0">{T("Short term","短期")}</h2>{view_pill(d["short_term"]["view"])}</div><div class="body" style="margin-top:8px">{T(d["short_term"]["text"], z.get("short_term_text"))}</div></div>
<div class="card"><div style="display:flex;justify-content:space-between;align-items:center"><h2 style="margin:0">{T("Long term","长期")}</h2>{view_pill(d["long_term"]["view"])}</div><div class="body" style="margin-top:8px">{T(d["long_term"]["text"], z.get("long_term_text"))}</div></div>
<div class="card tl2"><h2 style="margin-left:-22px">🗓️ {T("Dates to watch","关注日期")}</h2>{cats}</div>
</section>
<section class="panel" id="p7">
<div class="card"><h2>📅 {T(f"{c['name']} weekly briefs", f"{c['zh']} 周报")}</h2>{hist}</div>
<div class="card"><h2>{T("Other companies","其他公司")}</h2><div style="display:flex;flex-wrap:wrap;gap:8px"><a class="pill p-neu" style="text-decoration:none" href="{P}index.html">Intel</a>{others}</div></div>
</section>
<div class="small" style="text-align:center;margin:14px 0 6px">{name} · {T("weekly brief","周报")} · {T("written","撰写于")} {e(d.get("written",""))}<br>{T("Sources","来源")}: {e(d.get("sources",""))}<br>{T("Not financial advice. Check a live quote before trading.","不构成投资建议。交易前请查看实时报价。")}</div>
</main>
{modals}
<nav>
<label for="t1"><span class="ic">🏠</span><span class="en">Today</span><span class="zh">今日</span></label>
<label for="t2"><span class="ic">📈</span><span class="en">Chart</span><span class="zh">图表</span></label>
<label for="t3"><span class="ic">📰</span><span class="en">News</span><span class="zh">新闻</span></label>
<label for="t4"><span class="ic">🏦</span><span class="en">Analysts</span><span class="zh">分析师</span></label>
<label for="t5"><span class="ic">🏭</span><span class="en">Business</span><span class="zh">业务</span></label>
<label for="t8"><span class="ic">🧩</span><span class="en">Products</span><span class="zh">产品</span></label>
<label for="t6"><span class="ic">🔭</span><span class="en">Outlook</span><span class="zh">展望</span></label>
<label for="t7"><span class="ic">📅</span><span class="en">History</span><span class="zh">历史</span></label>
</nav>
<script>
document.querySelectorAll('nav label').forEach(function(l){{l.addEventListener('click',function(){{window.scrollTo(0,0);}});}});
document.querySelectorAll('.langsw a').forEach(function(a){{a.addEventListener('click',function(ev){{ev.preventDefault();var l=a.getAttribute('data-l');if(l==='zh'){{document.documentElement.setAttribute('data-lang','zh')}}else{{document.documentElement.removeAttribute('data-lang')}}try{{localStorage.setItem('intel-lang',l)}}catch(e){{}}}});}});
document.addEventListener('keydown',function(ev){{if(ev.key==='Escape'&&/^#(news|rumor)-/.test(location.hash)){{location.hash='_';}}}});
document.querySelectorAll('.modal').forEach(function(m){{m.addEventListener('click',function(ev){{if(ev.target===m){{location.hash='_';}}}});}});
(function(){{var nav=document.querySelector('nav');if(!nav)return;
function fix(){{nav.style.paddingBottom='';var lift=0;
nav.querySelectorAll('label').forEach(function(l){{var b=l.getBoundingClientRect();
[[b.left+b.width/2,b.top+b.height/2],[b.left+6,b.top+6],[b.right-6,b.top+6]].forEach(function(pt){{
var el=document.elementFromPoint(pt[0],pt[1]);
if(el&&!nav.contains(el)&&el!==document.body&&el!==document.documentElement){{var o=el.getBoundingClientRect();
if(o.height<window.innerHeight*0.5){{lift=Math.max(lift,window.innerHeight-o.top+8);}}}}}});}});
lift=Math.min(lift,180);if(lift){{nav.style.paddingBottom='calc('+lift+'px + env(safe-area-inset-bottom))';}}document.body.style.paddingBottom=(nav.offsetHeight+12)+'px';}}
window.addEventListener('load',fix);window.addEventListener('resize',fix);[600,1500,3000,6000].forEach(function(t){{setTimeout(fix,t);}});}})();
(function(){{
function zh(){{return document.documentElement.getAttribute('data-lang')==='zh'}}
function dark(){{return window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches}}
function tv(id,file,cfg){{var box=document.getElementById(id);if(!box||box.dataset.done)return;box.dataset.done='1';
 var w=document.createElement('div');w.className='tradingview-widget-container';w.style.height='100%';
 var inner=document.createElement('div');inner.className='tradingview-widget-container__widget';inner.style.height='100%';w.appendChild(inner);
 var sc=document.createElement('script');sc.src='https://s3.tradingview.com/external-embedding/'+file;sc.async=true;sc.text=JSON.stringify(cfg);w.appendChild(sc);box.appendChild(w);}}
var SYM={json.dumps(sym)};
tv('tvQuote','embed-widget-single-quote.js',{{symbol:SYM,width:'100%',isTransparent:true,colorTheme:dark()?'dark':'light',locale:zh()?'zh_CN':'en'}});
function chart(){{tv('tvChart','embed-widget-advanced-chart.js',{{autosize:true,symbol:SYM,interval:'D',range:'3M',timezone:'Asia/Kuala_Lumpur',theme:dark()?'dark':'light',style:'1',locale:zh()?'zh_CN':'en',allow_symbol_change:false,hide_side_toolbar:true,withdateranges:true,save_image:false,calendar:false,support_host:'https://www.tradingview.com'}});}}
function fin(){{tv('tvFin','embed-widget-financials.js',{{symbol:SYM,isTransparent:true,largeChartUrl:'',displayMode:'regular',width:'100%',height:'100%',colorTheme:dark()?'dark':'light',locale:zh()?'zh_CN':'en'}});}}
var t2=document.getElementById('t2'),t5=document.getElementById('t5');
t2.addEventListener('change',chart);t5.addEventListener('change',fin);
}})();
</script>
</body>
</html>
'''


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    app = pathlib.Path(sys.argv[1])
    db = sqlite3.connect(app / "intel.db")
    db.execute("CREATE TABLE IF NOT EXISTS company_briefs(ticker TEXT NOT NULL, week_of TEXT NOT NULL, price REAL, week_change_pct REAL, headline TEXT, data_json TEXT NOT NULL, added_at TEXT NOT NULL, PRIMARY KEY(ticker, week_of))")
    out = app / "co"; out.mkdir(exist_ok=True)
    n = 0
    for tk in COS:
        rows = db.execute("SELECT week_of, price, headline, data_json FROM company_briefs WHERE ticker=? ORDER BY week_of DESC", (tk,)).fetchall()
        if not rows:
            (out / f"{tk}.html").write_text(f'<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{tk}</title><p style="font-family:sans-serif;padding:20px">No weekly brief for {e(COS[tk]["name"])} yet. <a href="../index.html">Back to Intel</a></p>', encoding="utf-8")
            continue
        weeks = [(w, p, h) for w, p, h, _ in rows]
        for i, (w, p, h, js) in enumerate(rows):
            html_ = page(json.loads(js), weeks, w)
            assert "{{" not in html_
            (out / (f"{tk}.html" if i == 0 else f"{tk}-{w}.html")).write_text(html_, encoding="utf-8")
            n += 1
    print(f"built {n} company pages for {len(COS)} companies")


if __name__ == "__main__":
    main()
