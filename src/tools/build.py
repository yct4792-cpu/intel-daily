#!/usr/bin/env python3
"""Build the Intel Daily app (English + Chinese) from its SQLite archive.

Usage: python3 -I build.py <app_folder>

Reads <app_folder>/intel.db (+ optional context.json) and writes:
  index.html                 newest full edition
  archive/<id>.html          one page per full edition (by date)
  editions.json              list used by the date picker
and bumps the service-worker cache name so phones load the new edition.

Chinese text comes from each edition's "zh" block and context.json's "zh" fields.
Anything without Chinese falls back to English, so a missing translation never breaks a build."""
import json, sys, html, re, pathlib, datetime, sqlite3

TOOLS = pathlib.Path(__file__).resolve().parent
TEMPLATE = (TOOLS / "template.html").read_text(encoding="utf-8")
e = html.escape
MYT = datetime.timezone(datetime.timedelta(hours=8))

# Fixed words used across editions
DICT = {
    "1 week": "1周", "1 month": "1个月", "3 months": "3个月", "1 year": "1年",
    "5-day": "5日", "20-day": "20日", "50-day": "50日", "200-day": "200日",
    "Street high": "最高目标价", "Consensus": "共识均价", "Street low": "最低目标价",
    "Strong Buy": "强力买入", "Buy": "买入", "Hold": "持有", "Sell": "卖出", "Strong Sell": "强力卖出",
    "Bullish": "看涨", "Bearish": "看跌", "Neutral": "中性",
    "Q3 revenue": "第三季营收", "Adjusted EPS (guide $0.38)": "调整后每股收益（指引 $0.38）",
    "Gross margin": "毛利率", "Q4 revenue guide": "第四季营收指引", "Foundry operating loss": "代工业务经营亏损",
    "Outside foundry revenue": "外部代工营收", "18A share of PC chip revenue": "18A 占 PC 芯片营收比例",
    "Policy": "政策", "Sector": "板块", "Intel": "英特尔", "Dates": "日期", "Legal": "法律", "Foundry": "代工",
    "Packaging": "封装", "Customers": "客户", "CEO": "CEO", "Rivals": "竞争对手", "Hot": "热点", "Foundry & customers": "代工与客户", "Price": "股价", "Ownership": "股权", "Earnings": "财报", "Product": "产品",
}
WD = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

def money(v): return f"${v:,.2f}"
def pct(v):
    s = "+" if v > 0 else ("−" if v < 0 else "")
    return f"{s}{abs(v):g}%"
def tone(v): return "up" if v > 0 else ("down" if v < 0 else "neu")

def safe_url(u):
    """Only plain https article links; no redirects or credentials."""
    if not isinstance(u, str) or not u.startswith("https://") or any(c in u for c in ' "<>\\\'') or "@" in u.split("/")[2]:
        return None
    host = u.split("/")[2].lower()
    if any(host == h or host.endswith("." + h) for h in ("google.com", "bit.ly", "t.co", "lnkd.in")):
        return None
    return u


def link_btn(u):
    u = safe_url(u)
    if not u:
        return ""
    return (f'<a class="sbtn lbtn" href="{e(u)}" target="_blank" rel="noopener noreferrer">'
            f'{T("Read the full article ↗","阅读原文 ↗")}</a>')


def products_block(pr):
    if not pr:
        return '<div class="small">No product list yet.</div>'
    def card(p, coming):
        st = f'<span class="pill p-neu">{T(p["status"], p.get("status_zh"))}</span>' if coming else '<span class="pill p-up">' + T("On sale", "在售") + '</span>'
        u = safe_url(p.get("url"))
        src = (f'<a class="small" href="{e(u)}" target="_blank" rel="noopener noreferrer">{T("Source","来源")}: {e(p["src"])} ↗</a>'
               if u else f'<span class="small">{T("Source","来源")}: {e(p["src"])}</span>')
        return (f'<div class="pcard"><div class="pdate">📅 {T(p["date"], p.get("date_zh"))}</div>'
                f'<div class="pname">{e(p["name"])}</div><div class="small">{T(p["kind"], p.get("kind_zh"))} · {st}</div>'
                f'<div class="body" style="margin-top:6px">{T(p["what"], p.get("what_zh"))}</div>{src}</div>')
    up = "".join(card(p, True) for p in pr.get("coming", []))
    now = "".join(card(p, False) for p in pr.get("on_sale", []))
    return (f'<div class="card"><h2>🚀 {T("Coming next","即将推出")}</h2>{up}</div>'
            f'<div class="card"><h2>🛒 {T("On sale now","在售产品")}</h2>{now}'
            f'<div class="small" style="margin-top:8px">{T("Checked " + pr.get("checked","") + ".", "核对于 " + pr.get("checked","") + "。")} '
            f'{T("Dates are Intel\'s plans or press reports and can change.","日期来自英特尔计划或媒体报道，可能变动。")}</div></div>')


def about_block(pf):
    if not pf or not pf.get("about"): return ""
    a = pf["about"]; za = (pf.get("zh") or {}).get("about") or {}
    rows = [(T("Founded","成立"), T(a.get("founded",""))), (T("Founders","创始人"), T(a.get("founders",""), za.get("founders"))),
            (T("Headquarters","总部"), T(a.get("hq",""), za.get("hq"))), (T("CEO","首席执行官"), T(a.get("ceo",""), za.get("ceo"))),
            (T("Employees","员工"), T(a.get("employees",""), za.get("employees")))]
    rows = "".join(f'<div class="row"><span>{k}</span><b style="text-align:right">{v}</b></div>' for k, v in rows if v)
    return (f'<div class="card"><h2>🏛️ {T("About the company","公司简介")}</h2><div class="body">{T(a.get("what",""), za.get("what"))}</div>'
            f'{rows}<div class="label" style="margin-top:12px">{T("Where it came from","发展历程")}</div><div class="body" style="margin-top:4px">{T(a.get("story",""), za.get("story"))}</div></div>')


def intel_about():
    p = TOOLS.parent / "companies" / "profiles" / "INTC.json"
    if not p.exists(): return ""
    return about_block(json.loads(p.read_text(encoding="utf-8")))


def cosel(P, cur="INTC"):
    """Company drop-down shown in every page header. P = path prefix to the site root."""
    cos = json.loads((TOOLS.parent / "companies" / "companies.json").read_text(encoding="utf-8"))
    opts = [("INTC", "Intel", "英特尔", f"{P}index.html")] + [(c["t"], c["name"], c["zh"], f"{P}co/{c['t']}.html") for c in cos]
    o = "".join(f'<option value="{e(u)}"{" selected" if t == cur else ""}>{e(n)} ({t})' + ("" if n == z else f" · {e(z)}") + "</option>"
                for t, n, z, u in opts)
    return f'<select class="cosel" aria-label="Company" onchange="location.href=this.value">{o}</select>'



def points_html(n, nz):
    """Key points list for a news pop-up (own-words summary), both languages."""
    en = n.get("points") or []
    if not en: return ""
    zh = (nz or {}).get("points") or []
    li = "".join(f'<li>{T(p, zh[i] if i < len(zh) else None)}</li>' for i, p in enumerate(en))
    return (f'<div class="label" style="margin-top:12px">{T("Key points","要点")}</div>'
            f'<ul class="kp">{li}</ul>')


def call_modal(mid, c, cz, price, P=""):
    """Pop-up for one analyst call: who, when, rating, target, reasons, link. c = call dict, cz = its zh dict."""
    cz = cz or {}
    tgt = c.get("target")
    up = f' · {pct(round((tgt/price-1)*100))} {T("vs the price","较股价")}' if isinstance(tgt, (int, float)) and price else ""
    rows = [(T("Firm","机构"), T(c.get("firm",""), cz.get("firm"))), (T("Analyst","分析师"), T(c.get("analyst",""), cz.get("analyst"))),
            (T("Rating","评级"), T(c.get("rating",""), cz.get("rating"))), (T("Target","目标价"), (f"${tgt:,.0f}" if isinstance(tgt,(int,float)) else "") + up),
            (T("Change","变化"), T(c.get("change",""), cz.get("change"))), (T("Date","日期"), T(c.get("date",""), cz.get("date")))]
    rows = "".join(f'<div class="row"><span>{k}</span><b style="text-align:right">{v}</b></div>' for k, v in rows if v)
    why = c.get("why") or []; zw = cz.get("why") or []
    wl = ("<div class=\"label\" style=\"margin-top:12px\">" + T("Why they say it","理由") + "</div><ul class=\"kp\">" +
          "".join(f'<li>{T(w, zw[i] if i < len(zw) else None)}</li>' for i, w in enumerate(why)) + "</ul>") if why else ""
    note = f'<div class="mb" style="margin-top:10px">{T(c["note"], cz.get("note"))}</div>' if c.get("note") else ""
    return (f'<div class="modal" id="{mid}" role="dialog" aria-modal="true"><div class="sheet"><a class="x" href="#_" aria-label="Close">×</a>'
            f'<span class="pill p-neu">🏦 {T("Analyst call","分析师观点")}</span><div class="mt">{T(c.get("label") or c.get("firm",""), cz.get("label") or cz.get("firm"))}</div>'
            f'{rows}{note}{wl}<div class="meta small">{T("Source","来源")}: {e(c.get("source",""))}<br>{T("Check the source before acting on it.","采取行动前请先核对原始来源。")}</div>'
            f'<div class="mbtns">{link_btn(c.get("url"))}<a href="#_" class="sbtn">{T("Close","关闭")}</a></div></div></div>')


def my_view_card(v, vz):
    """Claude's own read on the analyst targets (labelled as such)."""
    if not v: return ""
    vz = vz or {}
    pts = v.get("points") or []; zp = vz.get("points") or []
    li = "".join(f'<li>{T(p, zp[i] if i < len(zp) else None)}</li>' for i, p in enumerate(pts))
    return (f'<div class="card" style="border-left:5px solid var(--blue)"><h2>🧠 {T("My view on the targets","我对目标价的看法")}</h2>'
            f'<div class="body">{T(v.get("text",""), vz.get("text"))}</div>' + (f'<ul class="kp">{li}</ul>' if li else "") +
            f'<div class="small" style="margin-top:8px">{T("This is Claude\'s own read of the analyst calls, not advice.","这是 Claude 对分析师观点的个人解读，不构成投资建议。")}</div></div>')


def T(en, zh=None):
    """Both languages; CSS shows one. Falls back to the fixed dictionary, then to English."""
    en = "" if en is None else str(en)
    if zh is None:
        zh = DICT.get(en)
    if not zh or zh == en:
        return e(en)
    return f'<span class="en">{e(en)}</span><span class="zh">{e(zh)}</span>'

def view_pill(v):
    c, a = {"Bullish": ("p-up", "▲"), "Bearish": ("p-down", "▼")}.get(v, ("p-neu", "◆"))
    return f'<span class="pill {c}">{a} {T(v)}</span>'

def label_en(date, session):
    return f'{datetime.date.fromisoformat(date).strftime("%a %d %b %Y")} · {session}'
def label_zh(date, session):
    dt = datetime.date.fromisoformat(date)
    return f'{dt.year}年{dt.month}月{dt.day}日 {WD[dt.weekday()]} · {"早报" if session.upper()=="AM" else "晚报"}'
def label(row):
    return T(label_en(row["date"], row["session"]), label_zh(row["date"], row["session"]))

def load_ctx(app):
    p = pathlib.Path(app) / "context.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def spark(rows, current):
    pts = [r for r in sorted(rows, key=lambda r: (r["date"], r["session"])) if (r["date"], r["session"]) <= (current["date"], current["session"].upper())]
    if len(pts) < 2:
        return f'<div class="small">{T("The price line grows as each brief is saved.", "每保存一期简报，股价线就会延长。")}</div>'
    W, H, P = 320, 90, 6
    ps = [r["price"] for r in pts]; lo, hi = min(ps), max(ps)
    if hi - lo < 0.01: hi += 1; lo -= 1
    xy = [(P + i * (W - 2*P) / (len(ps) - 1), P + (hi - v) * (H - 2*P) / (hi - lo)) for i, v in enumerate(ps)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    area = f"{xy[0][0]:.1f},{H} " + line + f" {xy[-1][0]:.1f},{H}"
    col = "var(--up)" if ps[-1] >= ps[0] else "var(--down)"
    chg = round((ps[-1] / ps[0] - 1) * 100, 1)
    return (f'<svg viewBox="0 0 {W} {H}" style="width:100%;height:90px;display:block" preserveAspectRatio="none">'
            f'<polygon points="{area}" fill="{col}" opacity=".12"/><polyline points="{line}" fill="none" stroke="{col}" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>'
            f'<circle cx="{xy[-1][0]:.1f}" cy="{xy[-1][1]:.1f}" r="4" fill="{col}"/></svg>'
            f'<div class="small" style="display:flex;justify-content:space-between;gap:8px"><span>{label(pts[0])}</span>'
            f'<span class="{tone(chg)}">{T(f"{pct(chg)} over {len(ps)} briefs", f"{len(ps)} 期简报 {pct(chg)}")}</span></div>')

def ctx_blocks(d, ctx):
    price = d["price"]; out = {}; cz = ctx.get("zh", {})
    nums = [float(x.replace(",", "")) for x in re.findall(r"\$([\d,.]+)", d.get("range_52w", ""))]
    glance = []
    if len(nums) == 2:
        lo52, hi52 = nums; posn = (price - lo52) / (hi52 - lo52) * 100
        glance.append(f'<div class="card kpi"><div class="label">{T("52-week range","52周区间")}</div><div class="track" style="margin:10px 0 6px"><div class="fill" style="width:{posn:.1f}%;background:var(--blue)"></div></div><div class="small">${lo52:g} · <b style="color:var(--ink)">{posn:.0f}%</b> · ${hi52:g}</div></div>')
        up = pct(round((price/lo52-1)*100))
        glance.append(f'<div class="card kpi"><div class="label">{T("From 52-week high","距52周高点")}</div><div class="big down">{pct(round((price/hi52-1)*100))}</div><div class="small">{T(f"{up} above the low", f"比低点高 {up}")}</div></div>')
    if ctx.get("shares_bn"):
        mcap = price * ctx["shares_bn"]
        glance.append(f'<div class="card kpi"><div class="label">{T("Market value","市值")}</div><div class="big">${mcap:,.0f}B</div><div class="small">{T("about, at this price","按此股价估算")}</div></div>')
    if ctx.get("earnings_date"):
        ed = datetime.date.fromisoformat(ctx["earnings_date"])
        days = (ed - datetime.date.fromisoformat(d["date"])).days
        if days >= 0:
            glance.append(f'<div class="card kpi"><div class="label">{T("Next results","下次财报")}</div><div class="big">{T(f"{days} days", f"{days} 天")}</div><div class="small">{T(ed.strftime("%d %b %Y"), f"{ed.year}年{ed.month}月{ed.day}日")}</div></div>')
    out["GLANCE"] = f'<div class="grid g2" style="margin-bottom:12px">{"".join(glance)}</div>' if glance else ""

    sc = {"green": ("var(--up)", "On track", "达标"), "amber": ("var(--amber)", "Watch", "观察"), "red": ("var(--down)", "Off track", "未达标")}
    if ctx.get("signposts"):
        zs = cz.get("signposts", [])
        rows = ""
        for i, x in enumerate(ctx["signposts"]):
            z = zs[i] if i < len(zs) else {}
            col, en_s, zh_s = sc[x["status"]]
            rows += (f'<div class="sp"><i style="background:{col}"></i><div><div class="spn">{T(x["name"], z.get("name"))} '
                     f'<span class="small" style="color:{col};font-weight:700">· {T(en_s, zh_s)}</span></div>'
                     f'<div class="spv">{T(x["value"], z.get("value"))}</div><div class="small">{T(x["note"], z.get("note"))}</div></div></div>')
        out["THESIS"] = f'<div class="card"><h2>🧩 {T("Your thesis checkpoints","你的投资论点检查点")}</h2>{rows}<div class="small" style="margin-top:8px">{T(ctx.get("signposts_note",""), cz.get("signposts_note"))}</div></div>'
    else:
        out["THESIS"] = ""

    if ctx.get("segments"):
        mx = max(x["rev"] for x in ctx["segments"]); zseg = cz.get("segments", [])
        seg = ""
        for i, x in enumerate(ctx["segments"]):
            zn = zseg[i] if i < len(zseg) else None
            pl = T("Operating profit", "经营利润") if x["op"] >= 0 else T("Operating loss", "经营亏损")
            seg += (f'<div style="padding:8px 0;border-bottom:1px solid var(--line)"><div style="display:flex;justify-content:space-between;font-size:14px;gap:8px"><span>{T(x["name"], zn)}</span><b>${x["rev"]:.1f}B</b></div>'
                    f'<div class="track" style="margin:6px 0 4px"><div class="fill" style="width:{x["rev"]/mx*100:.0f}%;background:var(--blue)"></div></div>'
                    f'<div class="small">{pl}: <b class="{tone(x["op"])}">{"−" if x["op"]<0 else ""}${abs(x["op"]):.2f}B</b></div></div>')
        out["SEGMENTS"] = f'<div class="card"><h2>🧱 {T("Where the money comes from","收入来源")}</h2>{seg}<div class="small" style="margin-top:8px">{T(ctx.get("segments_note",""), cz.get("segments_note"))}</div></div>'
    else:
        out["SEGMENTS"] = ""

    val = []
    if ctx.get("shares_bn"):
        mcap = price * ctx["shares_bn"]
        val.append((T("Market value (est.)", "市值（估算）"), f"${mcap:,.0f}B"))
        if ctx.get("cash_bn") is not None and ctx.get("debt_bn") is not None:
            val += [(T("Cash", "现金"), f'${ctx["cash_bn"]:.1f}B'), (T("Debt", "债务"), f'${ctx["debt_bn"]:.1f}B'),
                    (T("Enterprise value (est.)", "企业价值（估算）"), f'${mcap + ctx["debt_bn"] - ctx["cash_bn"]:,.0f}B')]
        if ctx.get("fcf_ttm_bn"):
            val.append((T("Free cash flow, 12 months", "过去12个月自由现金流"), f'${ctx["fcf_ttm_bn"]:.1f}B'))
            val.append((T("Free cash flow yield (est.)", "自由现金流收益率（估算）"), f'{ctx["fcf_ttm_bn"]/mcap*100:.1f}%'))
    zg = cz.get("guidance", [])
    for i, (a, b) in enumerate(ctx.get("guidance", [])):
        val.append((T(a, zg[i] if i < len(zg) else None), e(b)))
    if ctx.get("gov_stake"):
        val.append((T("Big shareholder", "大股东"), T(ctx["gov_stake"], cz.get("gov_stake"))))
    if val:
        sh = ctx.get("shares_bn", 0)
        foot = T(f'Estimates use {sh}B shares and the brief\'s price. Cash and debt: {ctx.get("balance_source","")}.',
                 f'估算按 {sh*10:g} 亿股和简报股价计算。现金与债务：{cz.get("balance_source", ctx.get("balance_source",""))}。')
        out["VALUATION"] = (f'<div class="card"><h2>💰 {T("Value and cash","估值与现金")}</h2>' +
                            "".join(f'<div class="row"><span>{a}</span><b>{b}</b></div>' for a, b in val) +
                            f'<div class="small" style="margin-top:8px">{foot}</div></div>')
    else:
        out["VALUATION"] = ""

    if ctx.get("peers"):
        gmx = max(x["gm"] for x in ctx["peers"]); zp = cz.get("peers", [])
        pr = ""
        for i, x in enumerate(ctx["peers"]):
            zf = zp[i] if i < len(zp) else None
            pr += (f'<div class="peer{" me" if x["ticker"]=="INTC" else ""}"><div class="pt"><b>{T(x["name"])}</b> <span class="small">{e(x["ticker"])}</span></div>'
                   f'<div class="pg"><div><div class="label">{T("Revenue","营收")}</div><b>{e(x["rev"])}</b></div><div><div class="label">{T("Growth","增长")}</div><b class="{tone(x["growth"])}">{pct(x["growth"])}</b></div><div><div class="label">{T("Margin","毛利率")}</div><b>{x["gm"]:g}%</b></div></div>'
                   f'<div class="track" style="margin:6px 0 4px"><div class="fill" style="width:{x["gm"]/gmx*100:.0f}%;background:{"var(--blue)" if x["ticker"]=="INTC" else "#8a94a6"}"></div></div><div class="small">{T(x["focus"], zf)}</div></div>')
        out["PEERS"] = (f'<div class="card"><h2>⚔️ {T("Intel vs rivals","英特尔对比竞争对手")}</h2><div class="body" style="margin-bottom:8px">{T(ctx.get("peers_takeaway",""), cz.get("peers_takeaway"))}</div>{pr}'
                        f'<div class="small" style="margin-top:8px">{T(ctx.get("peers_note",""), cz.get("peers_note"))}</div></div>')
    else:
        out["PEERS"] = ""
    return out

def render(d, rows, current_id, has_charts, built, ctx=None, P=""):
    # P = path prefix to the app root: "" for index.html, "../" for archive pages (works on GitHub Pages project sites and Netlify)
    z = d.get("zh") or {}
    price = d["price"]; chg = d["change_pct"]
    lv = d["levels"]; lo, hi = lv["low"], lv["high"]
    pos = lambda x: max(0, min(100, (x - lo) / (hi - lo) * 100))
    marks = ""
    for x in lv["support"]:
        marks += f'<i class="tick" style="left:{pos(x):.1f}%;background:var(--down)"></i><b class="tl down" style="left:{pos(x):.1f}%">${x:g}</b>'
    for x in lv["resistance"]:
        marks += f'<i class="tick" style="left:{pos(x):.1f}%;background:var(--up)"></i><b class="tl up" style="left:{pos(x):.1f}%">${x:g}</b>'
    marks += f'<div class="now" style="left:{pos(price):.1f}%"><span>{T("NOW","现价")} {money(price)}</span><i></i></div>'
    returns = "".join(f'<div class="card kpi"><div class="label">{T(k)}</div><div class="big {tone(v)}">{pct(v)}</div></div>' for k, v in d["returns"])
    amax = max(v for _, v in d["averages"])
    avgs = "".join(
        f'<div class="ma"><span class="small">{T(k + " avg", DICT.get(k, k) + "均线")}</span><div class="track"><div class="fill" style="width:{v/amax*100:.1f}%;background:var(--{"up" if price>=v else "down"})"></div></div><b>{money(v)}</b><span class="pill {"p-up" if price>=v else "p-down"}">{T("above","高于") if price>=v else T("below","低于")}</span></div>'
        for k, v in d["averages"])

    zn = z.get("news", [])
    news = ""; modals = ""
    for i, n in enumerate(d["news"]):
        nz = zn[i] if i < len(zn) else {}
        tag = T(n["tag"], nz.get("tag"))
        title = T(n["title"], nz.get("title"))
        text = T(n["text"], nz.get("text"))
        detail = n.get("detail")
        news += (f'<a class="card ncard" href="#news-{i}"><span class="pill p-{e(n.get("tone","neu"))}">{tag}</span>'
                 f'<div class="nt">{title}</div><div class="body ntext">{text}</div>'
                 f'<div class="more">{T("Read more ›","查看详情 ›")}</div></a>')
        extra = (f'<div class="mb" style="margin-top:10px">{T(detail, nz.get("detail"))}</div>' if detail else "") + points_html(n, nz)
        modals += (f'<div class="modal" id="news-{i}" role="dialog" aria-modal="true"><div class="sheet">'
                   f'<a class="x" href="#_" aria-label="Close">×</a><span class="pill p-{e(n.get("tone","neu"))}">{tag}</span>'
                   f'<div class="mt">{title}</div><div class="mb">{text}</div>{extra}'
                   f'<div class="meta small">{T("Source","来源")}: {e(n["source"])} · {label({"date": d["date"], "session": d["session"]})}<br>'
                   f'{T("Check the source before acting on it.","采取行动前请先核对原始来源。")}</div>'
                   f'<div class="mbtns">{link_btn(n.get("url"))}<a href="#_" class="sbtn">{T("Close","关闭")}</a></div></div></div>')
    zu = z.get("unconfirmed", [])
    unconf = ""
    for i, u in enumerate(d["unconfirmed"]):
        ut = T(u["text"], zu[i] if i < len(zu) else None)
        unconf += (f'<a class="rrow" href="#rumor-{i}"><span>• {ut}</span><span class="small">{e(u["source"])} ›</span></a>')
        modals += (f'<div class="modal" id="rumor-{i}" role="dialog" aria-modal="true"><div class="sheet">'
                   f'<a class="x" href="#_" aria-label="Close">×</a><span class="pill p-am">🛡️ {T("Unconfirmed","未经证实")}</span>'
                   f'<div class="mb" style="margin-top:12px">{ut}</div>'
                   f'<div class="meta small">{T("Source","来源")}: {e(u["source"])} · {label({"date": d["date"], "session": d["session"]})}<br>'
                   f'{T("Single-source or conflicting report. Not used in the analysis.","单一来源或说法不一的报道，未用于分析。")}</div>'
                   f'<div class="mbtns">{link_btn(u.get("url"))}<a href="#_" class="sbtn">{T("Close","关闭")}</a></div></div></div>')
    unconf = unconf or f'<div class="small" style="margin-top:8px">{T("Nothing unconfirmed in this edition.","本期没有未经证实的消息。")}</div>'
    tmax = max(max(v for _, v in d["targets"]), price) * 1.07
    tnotes = d.get("target_notes") or []; ztn = z.get("target_notes") or []
    targets = ""
    for i, (k, v) in enumerate(d["targets"]):
        row = (f'<span>{T(k)}</span><div class="track"><div class="fill" style="width:{v/tmax*100:.1f}%;background:var(--{tone(v-price)})"></div><i class="pm" style="left:{price/tmax*100:.1f}%"></i></div><b class="{tone(v-price)}">${v:g} · {pct(round((v/price-1)*100))}{" ›" if i < len(tnotes) and tnotes[i] else ""}</b>')
        if i < len(tnotes) and tnotes[i]:
            c = dict(tnotes[i]); c.setdefault("target", v); c.setdefault("label", k)
            targets += f'<a class="tg tga" href="#tgt-{i}">{row}</a>'
            modals += call_modal(f"tgt-{i}", c, ztn[i] if i < len(ztn) else {}, price)
        else:
            targets += f'<div class="tg">{row}</div>'
    if tnotes:
        targets += f'<div class="small" style="margin-top:6px;color:var(--blue)">{T("Tap a row to see who set the target and why.","点击任意一行，查看目标价出自谁、理由是什么。")}</div>'
    rt = d["ratings"]; rtot = sum(rt.values()) or 1
    rcol = {"Strong Buy": "#0a7a33", "Buy": "var(--up)", "Hold": "#8a94a6", "Sell": "var(--down)", "Strong Sell": "#a01818"}
    rbar = "".join(f'<div style="width:{n/rtot*100:.1f}%;background:{rcol.get(k,"#8a94a6")}">{n if n/rtot>0.08 else ""}</div>' for k, n in rt.items() if n)
    rpills = "".join(f'<span class="pill {"p-up" if "Buy" in k else ("p-down" if "Sell" in k else "p-neu")}">{n} {T(k)}</span>' for k, n in rt.items())
    zf = z.get("fundamentals_labels", [])
    funds = "".join(f'<div class="row"><span>{T(a, zf[i] if i < len(zf) else None)}</span><b>{e(b)}</b>{view_pill(c)}</div>' for i, (a, b, c) in enumerate(d["fundamentals"]))
    zc = z.get("catalysts", [])
    cats = "".join(f'<div class="ev"><b>{T(a, zc[i][0] if i < len(zc) else None)}</b><br>{T(b, zc[i][1] if i < len(zc) else None)}</div>' for i, (a, b) in enumerate(d["catalysts"]))

    def hist_row(r):
        inner = (f'<span>{label(r)}<br><span class="small">{T(r["headline"] or "", r.get("headline_zh"))}</span></span>'
                 f'<b>{money(r["price"])}</b><span class="pill p-{tone(r["change_pct"])}">{pct(r["change_pct"])}</span>')
        if r["id"] == current_id:
            return f'<div class="row cur">{inner}</div>'
        if r["full"]:
            return f'<a class="row" href="{P}archive/{r["id"]}.html">{inner}</a>'
        return f'<div class="row dim">{inner}</div>'
    hist = "".join(hist_row(r) for r in rows[:6])
    archive = "".join(hist_row(r) for r in rows)

    is_latest = rows and rows[0]["id"] == current_id
    banner = "" if is_latest else f'<a class="oldbar" href="{P}index.html">📅 {T("You are viewing an older edition. Tap to go to the newest.","你正在查看旧的简报。点此回到最新一期。")}</a>'
    def chart(n, alt):
        return f'<img class="chart" src="{P}img/{current_id}/{n}" alt="{e(alt)}">' if has_charts else f'<div class="small">{T("Charts were not saved for this edition.","本期没有保存图表。")}</div>'

    repl = {
        "EDITION": T(d["edition"], label_zh(d["date"], d["session"])), "PRICE": money(price),
        "CHG": ("▲ " if chg > 0 else "▼ " if chg < 0 else "") + pct(chg),
        "CHGTONE": tone(chg), "CLOSE": T(d["close_line"], z.get("close_line")), "R52": e(d["range_52w"]),
        "HEADLINE": T(d["headline"], z.get("headline")), "TLDR": T(d["tldr"], z.get("tldr")), "RETURNS": returns,
        "ST_PILL": view_pill(d["short_term"]["view"]), "ST_TEXT": T(d["short_term"]["text"], z.get("short_term_text")),
        "LT_PILL": view_pill(d["long_term"]["view"]), "LT_TEXT": T(d["long_term"]["text"], z.get("long_term_text")), "MARKS": marks,
        "SUP_TEXT": T(lv["support_text"], z.get("support_text")), "RES_TEXT": T(lv["resistance_text"], z.get("resistance_text")),
        "CANDLE": T(d["candle_note"], z.get("candle_note")), "AVGS": avgs,
        "NEWS": news, "MODALS": modals, "UNCONF": unconf, "TARGETS": targets, "RBAR": rbar, "RPILLS": rpills, "RTOT": str(rtot),
        "ANOTE": T(d["analyst_note"], z.get("analyst_note")), "MYVIEW": my_view_card(d.get("my_view"), z.get("my_view")), "FPERIOD": T(d["fundamentals_period"], z.get("fundamentals_period")),
        "FUNDS": funds, "FNOTE": T(d["fundamentals_note"], z.get("fundamentals_note")),
        "CATS": cats, "HIST": hist, "ARCHIVE": archive, "COUNT": str(len(rows)), "SOURCES": e(d["sources"]), "BUILT": built,
        "BANNER": banner, "CUR_ID": e(current_id), "P": P, "COSEL": cosel(P), "ABOUT": intel_about(),
        "SPARK": spark(rows, next(r for r in rows if r["id"] == current_id)),
        "CH30": chart("chart-30d.png", "Intel daily candles for the last 30 trading days"),
        "CH1Y": chart("chart-1y.png", "Intel one-year price with 50-day and 200-day averages"),
        "CHT": chart("chart-targets.png", "Analyst price targets compared with the price"),
        **ctx_blocks(d, ctx or {}),
        "PRODUCTS": products_block((ctx or {}).get("products")),
    }
    page = TEMPLATE
    for k, v in repl.items():
        page = page.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_0-9]+\}\}", page)
    if left:
        sys.exit(f"unfilled placeholders: {left}")
    return page

def main():
    app = pathlib.Path(sys.argv[1])
    con = sqlite3.connect(str(app / "intel.db")); con.row_factory = sqlite3.Row
    rows = []
    for r in con.execute("SELECT * FROM editions ORDER BY date DESC, session DESC"):
        r = dict(r); r["full"] = r["data_json"] is not None
        r["headline_zh"] = (json.loads(r["data_json"]).get("zh") or {}).get("short_headline") if r["full"] else None
        rows.append(r)
    full = [r for r in rows if r["full"]]
    if not full:
        sys.exit("no full edition in intel.db yet; run ingest.py first")
    ctx = load_ctx(app)
    built = datetime.datetime.now(MYT).strftime("%d %b %Y, %I:%M %p")
    (app / "archive").mkdir(exist_ok=True)
    missing_zh = []
    for r in full:
        d = json.loads(r["data_json"])
        if not d.get("zh"):
            missing_zh.append(r["id"])
        (app / "archive" / f'{r["id"]}.html').write_text(render(d, rows, r["id"], bool(r["has_charts"]), built, ctx, "../"), encoding="utf-8")
    newest = full[0]
    (app / "index.html").write_text(render(json.loads(newest["data_json"]), rows, newest["id"], bool(newest["has_charts"]), built, ctx), encoding="utf-8")
    (app / "editions.json").write_text(json.dumps(
        [{"id": r["id"], "date": r["date"], "session": r["session"], "price": r["price"],
          "change_pct": r["change_pct"], "full": r["full"]} for r in rows], indent=1), encoding="utf-8")
    sw = app / "sw.js"
    if sw.exists():
        s = re.sub(r"intel-daily-[0-9a-z-]+", "intel-daily-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M"), sw.read_text(encoding="utf-8"))
        sw.write_text(s, encoding="utf-8")
    print(f"built index.html ({newest['id']}) and {len(full)} archive pages; {len(rows)} editions listed")
    if missing_zh:
        print("WARNING: no Chinese (zh) block in: " + ", ".join(missing_zh) + " (shown in English)")

if __name__ == "__main__":
    main()
