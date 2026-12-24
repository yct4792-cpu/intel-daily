> **Moved (24 Dec 2026):** the repo yct4792-cpu/intel-daily is now the master. Run from a clone: tools are in `src/tools/`, editions in `src/editions/`, company data in `src/companies/`. Read `src/SKILL.md` first; paths below that start with /mnt/project-files/intel-dashboard/ map to `src/` in the clone, and `tools/deploy_github.sh` is replaced by `src/tools/publish.sh` (called by update.sh and weekly.sh).

---
name: intel-daily-app
description: Update yc's Intel Daily phone app (Netlify) from the newest "Intel (INTC) brief" email, keeping every edition in a dated SQLite archive. Use for the twice-daily scheduled update, to backfill an older brief, or to change the app's look.
---

# Intel Daily app

A phone app (installable web app) that shows yc's Intel brief emails as 7 tabs:
Today (main story, 52-week position, market value, results countdown, price line across saved briefs, yc's 4 thesis checkpoints),
Chart, News, Analysts, Business (segments, scorecard, value and cash, Intel vs AMD/Nvidia/TSMC), Outlook, History (date picker + every edition).

- Live site: https://yct4792-cpu.github.io/intel-daily/ (GitHub Pages, public repo `yct4792-cpu/intel-daily`, branch main, root). Moved from Netlify on 23 Dec 2026 because Netlify's free plan (300 credits a month, 15 per deploy) can't cover twice-daily updates. The old Netlify site intel-daily-yc.netlify.app is no longer updated.
- Master copy (keep everything here, the cloud machine is wiped):
  `/mnt/project-files/intel-dashboard/`
  - `app/` the site that gets deployed (index.html, archive/, img/<id>/, intel.db, editions.json, sw.js, manifest, icons)
  - `app/intel.db` SQLite archive, table `editions` (id, date, session, price, change_pct, headline, data_json, has_charts, added_at)
  - `editions/<id>.json` the source file of each edition
  - `app/context.json` slow-changing facts (segments, thesis checkpoints, rivals, shares, cash/debt, next results date). The twice-daily run does NOT touch it
  - `tools/` ingest.py, build.py, template.html, update.sh, icons.py

The brief emails themselves are written and sent by a separate scheduled session. Never send, change or stop those emails here; this job only reads them.

## Twice-daily update (the routine's steps)

1. Find the newest brief: Gmail `search_threads` with `subject:"Intel (INTC) brief" newer_than:2d`, newest first. Subject looks like
   `Intel (INTC) brief – Wed 23 Dec 2026 · PM SGT – $56.87 (-3.9%)`. AM edition arrives about 5:46 AM, PM about 3:46 PM Malaysia time.
2. Work out the id: `YYYY-MM-DD-am` or `-pm` from the subject's date and AM/PM. If `editions/<id>.json` already exists, stop: nothing new.
3. Read it with `get_thread` and `messageFormat: FULL_CONTENT` (the plain-text body is only a 3-line summary; everything is in the HTML).
4. Download its 3 attachments with `download_gmail_attachment` (filenames `chart_30d.png`, `chart_1y.png`, `chart_targets.png`). The tool saves them under `/tmp/claude-tool-results/...`; copy them to a new folder as `chart-30d.png`, `chart-1y.png`, `chart-targets.png`.
5. Write `/home/user/new-edition.json` with the fields below (copy `editions/2026-12-23-pm.json` as the model). Put facts from the email in plain words. **No web links anywhere** (ingest refuses them); sources are names only, e.g. "ABC News".
6. Attach the repo to the session: `add_repo` (claude-code-remote) with owner `yct4792-cpu`, repo `intel-daily`, access `push`. Before any clone, run `find . -maxdepth 1 -name '*:*'` in /home/user (must print nothing).
7. Run the one command:
   ```
   bash /mnt/project-files/intel-dashboard/tools/update.sh /home/user/new-edition.json <charts_folder>
   ```
   It stores the edition in intel.db, saves the json in `editions/`, rebuilds index.html + archive pages + editions.json, and pushes to GitHub (`tools/deploy_github.sh`). It prints `pushed to yct4792-cpu/intel-daily` on success; GitHub Pages refreshes in about a minute. Use `-` as the last argument to build without publishing. Do NOT deploy to Netlify.
8. If anything fails, leave the site as it was and report which step failed. Do not email or message anyone.

## Edition fields (edition.json)

| field | example / rule |
|---|---|
| id, date, session | `2026-12-23-pm`, `2026-12-23`, `PM` |
| edition | `Wed 23 Dec 2026 · PM` |
| short_headline | under 60 chars, for the history list |
| price, change_pct | 56.87, -3.9 (the close the brief quotes) |
| close_line | `Close Tue 22 Dec 2026 · open $57.31 · range $55.44–$57.31 · vol 86M` |
| range_52w | `$34.95 – $142.35` |
| headline | the brief's top boxed story, 2–4 sentences |
| news[].points / zh.news[].points | 2–5 own-words key points per news item, shown in the pop-up (added 24 Dec); news may have 4–10 items incl. wider CEO / Customers / Rivals / Hot news from a web search |
| tldr | the TL;DR box |
| returns | `[["1 week", 11], ["1 month", 11], ["3 months", -54], ["1 year", 56]]` |
| short_term / long_term | `{"view": "Neutral"|"Bullish"|"Bearish", "text": ...}` from the Outlook section |
| levels | `{"low": 50, "high": 62, "support": [51, 55.4], "resistance": [59.3, 61.5], "support_text", "resistance_text"}`; low/high = a range a little wider than all levels and the price |
| candle_note | the "Tuesday's candle / Now / Watch" box, 1–3 sentences |
| averages | `[["5-day", 57.42], ["20-day", 56.86], ["50-day", 66.60], ["200-day", 88.70]]` |
| news | list of `{"tag", "tone": "up"|"down"|"am"|"neu", "title", "text", "source"}` from Top news |
| unconfirmed | list of `{"text", "source"}` from the "Protection zone — unconfirmed" box ([] if none) |
| targets | `[["Street high", 150], ["Consensus", 89], ["BofA", 60], ...]` from Analyst moves and the targets chart |
| ratings | `{"Strong Buy": 1, "Buy": 13, "Hold": 28, "Sell": 1}` |
| analyst_note | the Analyst moves text in your words |
| fundamentals_period, fundamentals, fundamentals_note | scorecard rows `[label, value, "Bullish"|"Neutral"|"Bearish"]` |
| catalysts | `[["28 Jan 2027", "Q4 results"], ...]` |
| sources | `ABC News, NBC News, ...` (names only) |
| news[].detail | optional, 1–2 sentences "Why it matters: ..." for Intel. Shown in the news pop-up |
| zh | **Chinese block (yc asked for EN + 中文).** Simplified Chinese for: short_headline, close_line, headline, tldr, short_term_text, long_term_text, support_text, resistance_text, candle_note, news (list of {tag, title, text, detail} in the same order as news), unconfirmed (list of strings, same order), analyst_note, fundamentals_period, fundamentals_note, catalysts (list of [when, what], same order). Copy `editions/2026-12-23-pm.json` as the model. Lists must have the same length as the English lists. Fixed words (Bullish, 1 week, Strong Buy, 5-day, scorecard labels, tags like Policy) are translated by build.py's dictionary |

If the brief changes format or leaves a section out, fill what exists, use [] or a short "Not in this edition" text for the rest, and say so in the report.

## After each earnings report (manual, about 4 times a year)

Update `app/context.json` from the official results releases: Intel segments (revenue and operating profit), guidance, `earnings_date` (next one), cash/debt/free cash flow, `shares_bn`, the 4 thesis checkpoints (status green/amber/red + value + one-line note), and the rivals' latest quarter (revenue, growth %, gross margin, data-center line). Then run `update.sh` with the newest edition and `-` to rebuild, and deploy. Read each number from the company's own release (SEC filing or investor site), not from news.

## Lessons learned (Dec 23 2026)

- **Two languages:** every text is rendered as `<span class="en">` + `<span class="zh">`, and the EN / 中文 switch in the header (top right, never bottom right) sets `html[data-lang=zh]` and remembers the choice on the phone. Without JavaScript the app shows English. build.py prints a WARNING listing editions with no `zh` block; they still build, in English.
- **News pop-ups:** each news card links to `#news-N`; the pop-up is a CSS `:target` overlay (works without JavaScript), closed by × at the top right, the Close button, a tap outside, or Escape. It sits above the tab bar (z-index 50).
- **Re-running ingest.py without a charts folder** keeps an edition's saved charts (fixed 23 Dec; before that it reset them).

- **Keep the bottom tab bar clear (yc's rule).** Netlify shows a floating toolbar in the bottom-right corner to anyone signed in to the team, and it covered the Outlook and History tabs. template.html has a script that finds anything covering the tab buttons and grows the bar's bottom padding so the buttons sit above it while the bar still reaches the bottom edge (no content showing underneath). Keep that script in any redesign, and keep the bottom-right corner free of important buttons. Full rule for every app: /mnt/project-files/skills/phone-web-app-rules/SKILL.md

- **Live quote sites are blocked** from the cloud machine (Yahoo Finance's API gives 403), so the app uses the brief's closing price; market value is estimated as price × shares.
- **The price line on Today comes from intel.db**, one point per saved brief, so it grows by itself.

- **GitHub Pages:** paths in the app are relative (`img/...`, `../img/...` on archive pages) because the site lives under `/intel-daily/`. The Pages API is blocked from here, and creating repos is refused, so yc created the repo and turned on Pages. A `.nojekyll` file is added on each push.
- **(Old) Netlify deploy from the cloud machine:** call `deploy-site` to get the `--proxy-path`, then run the npx command from a *copy* of the folder with `NODE_USE_ENV_PROXY=1 NODE_EXTRA_CA_CERTS=/root/.ccr/ca-bundle.crt` in front, or it fails on the proxy. Takes about a minute.
- **New Netlify sites on yc's team ask visitors for a Netlify team login.** Turning that off from here is refused; yc does it in Netlify under the project's visitor access settings.
- **Tabs with no JavaScript:** hidden radio inputs + `label for=` in a fixed bottom nav + `#tN:checked ~ main #pN {display:block}`. Works in the Claude artifact card (which runs no scripts) and on phones.
- **Asset paths are absolute** (`/img/<id>/...`, `/archive/<id>.html`) so archive pages and the home page share them on Netlify. They will not load from a `file://` copy.
- **The service worker is network-first** and build.py renames its cache each build, so phones show the new edition as soon as they are online, and the last one offline.
- **SQLite on `/mnt/project-files` works** for this size. Rows with `data_json` NULL would show greyed out as price-only rows. All briefs from 20 Dec PM (the first in the current email format) onward are full editions; they were backfilled from the emails on 23 Dec.
- **Backfilling an old brief** is the same as a normal update: read the email, write `editions/<id>.json`, download its 3 charts, run `ingest.py`, then `build.py` once and deploy. Briefs before 20 Dec PM use an older email format with different sections.
- **Gmail:** the brief's `plaintextBody` is a short summary; use `FULL_CONTENT` for the HTML. Attachment images come back as files under `/tmp/claude-tool-results/`.
- **Page rules:** no web links copied from the email onto the page; name sources instead. Prices are daily closes, not live, and the footer says so.
- **No headless browser** is installed on the cloud machine, so check the build by its printed summary and by grepping index.html for `{{` (build.py already fails on unfilled placeholders).

## Added 23 Dec 2026 (yc's asks): live price, live chart, links, Products tab
- **Live price and chart:** TradingView widgets load in the browser (NASDAQ:INTC, about 15 min delayed). Single quote on Today, advanced chart (drag / pinch / zoom) on the Chart tab, loaded only when that tab opens. Language follows the EN / 中文 switch at page load. Nothing to update per edition.
- **Article links:** each `news[]` and `unconfirmed[]` item takes an optional `"url"`. Take it from the brief email's link for that item and unwrap Google's redirect (`https://www.google.com/url?q=<real link>&...` → the real link, with `%3D` → `=`). Only plain https article links; ingest.py rejects redirects and any link outside these `url` fields. The pop-up shows "Read the full article ↗". Unconfirmed items now open their own pop-up (`#rumor-N`).
- **Products tab (8th tab, 🧩):** data lives in `app/context.json` → `products` {checked, on_sale[], coming[]}, each item with name, kind/kind_zh, what/what_zh, date/date_zh, status/status_zh (coming only), src, url. It is not part of the brief. Refresh it when a launch happens or the brief mentions a product date (for example after CES on 6 Jan 2027 MYT, and after each earnings call), and update `checked`.
- Lesson: never test a host with a substring match ("t.co" matched "thurrott.com"); compare the host exactly or by "." suffix.

## Weekly company briefs (21 companies, added 23 Dec 2026, yc's ask: "full brief for all them for weekly, only intel is daily")
- Companies: companies/companies.json (ticker, exchange for TradingView, English + Chinese name). Add or remove a company there; the drop-down and pages follow.
- Format: companies/BRIEF_SCHEMA.md. One JSON per company per week, written to companies/incoming/<TICKER>.json, checked with `python3 -I tools/validate_co.py <file>`.
- Weekly run (one command after the briefs are written): `bash /mnt/project-files/intel-dashboard/tools/weekly.sh`
  - stores each passing brief in app/intel.db (table company_briefs) and companies/data/<TICKER>/<week_of>.json, removes it from incoming/,
  - rebuilds Intel pages (build.py) and company pages (build_co.py → app/co/<TICKER>.html, older weeks co/<TICKER>-<week_of>.html),
  - pushes to GitHub. Success line: "weekly briefs published". A brief that fails stays in incoming/ and the rest still publish.
- Writing the 21 briefs: split into about 5 parallel helpers of 4-5 companies each; each researches with web search (news of the week, last close, 52-week range, market cap, latest quarter, analyst consensus/high/low and rating counts, products on sale and coming with dates, upcoming dates), writes the JSON with the zh block, and runs the checker. week_of = the Monday of the week covered. Never invent numbers; null if not found.
- Usage: the first full run (21 briefs) took about 1.2 million tokens across 5 helpers, about 10 minutes.
- Company pages have the same 8 tabs, live TradingView quote + chart (+ live Financials widget on Business), news/rumour pop-ups with article links, Products with dates, History of weekly briefs.
- update.sh (Intel twice-daily) also runs build_co.py so the menu stays on every page.

## Company profiles (added 23 Dec 2026, yc: company pages should have what Intel has: rivals, where the company came from, thesis checkpoints)
- One file per company: companies/profiles/<TICKER>.json, format companies/PROFILE_SCHEMA.md, check with `python3 -I tools/validate_profile.py <file>`. INTC.json holds only Intel's "about" block (Intel's other sections live in app/context.json).
- Holds slow-changing facts: about (founded, founders, HQ, CEO, employees, what it does, its story), revenue by segment, cash/debt/12-month free cash flow, guidance, big shareholder, 3-4 thesis checkpoints (Claude's own picks, coloured green/amber/red, labelled as such on the page), and the company vs 3 rivals.
- Shown on company pages: checkpoints on Today; about, segments, cash/debt/guidance and rivals on Business. Intel's Business tab shows "About the company" too.
- Weekly run: for each company, re-judge the checkpoint colours against this week's news; refresh segments, balance, guidance and rivals only when the company or a rival reported results since profile "as_of" (check the brief's catalysts/news), and update "as_of". Then run the checker. build_co.py reads profiles directly, so weekly.sh needs no change.
- Usage: the first fill of 21 profiles took about 1.0 million tokens. Weekly refreshes are much smaller (most weeks only a few companies report), roughly +10-20% on the weekly run, more in earnings season.
