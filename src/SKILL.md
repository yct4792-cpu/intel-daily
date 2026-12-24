# Intel Daily app: how to update it (read this first)

This repo is the whole app and its recipe. The site is the repo root (GitHub Pages, branch main, folder /):
https://yct4792-cpu.github.io/intel-daily/ . Everything a helper needs is in `src/`; nothing outside the repo is used.
(The older copy in /mnt/project-files/intel-dashboard is no longer the master. Don't edit it.)

Setup for any run:
1. `add_repo` owner `yct4792-cpu`, repo `intel-daily`, access `push`.
2. `cd /home/user && git clone https://github.com/yct4792-cpu/intel-daily intel-repo && cd intel-repo`
3. All commands below run from `/home/user/intel-repo`. Python 3 standard library only; nothing to install.

## A. Intel twice-daily brief (one edition per email)

- Email: Gmail `subject:"Intel (INTC) brief" newer_than:2d`. Subject like
  `Intel (INTC) brief – Thu 24 Dec 2026 · AM SGT – $58.00 (+2.0%)`. AM arrives about 5:46 AM, PM about 3:46 PM Malaysia time.
- **Edition id:** `YYYY-MM-DD-am` or `-pm`, from the date and AM/PM in the subject (e.g. `2026-12-24-am`).
- **Published when:** `src/editions/<id>.json` exists on branch main (public: https://raw.githubusercontent.com/yct4792-cpu/intel-daily/main/src/editions/<id>.json ). The root `editions.json` also lists it.

Steps for each missing id (oldest first):
1. `get_thread` with `messageFormat: FULL_CONTENT` (the plain text is only a summary; read the HTML).
2. `download_gmail_attachment` for `chart_30d.png`, `chart_1y.png`, `chart_targets.png`; copy them into a new folder as `chart-30d.png`, `chart-1y.png`, `chart-targets.png`.
3. Write `/home/user/new-edition.json`, using `src/editions/` newest file as the model and the field table in `src/skill/SKILL.md` ("Edition fields"). Include the full `zh` block (Simplified Chinese). News and unconfirmed items get `"url"`: the article link from the email with Google's redirect removed (`https://www.google.com/url?q=<real link>&...` → real link, `%3D` → `=`). No links anywhere else.
3b. **Wider news (yc's ask, 24 Dec: "pull more related news, any CEO related, customer related, hot news or rival related").** After the brief's own news items, add 3-5 more from a web search of the last 2-3 days (WebSearch mode "extended", read the pages): one each where there is news for **CEO** (Lip-Bu Tan, leadership), **Customers** (foundry / AI-chip / big buyers), **Rivals** (AMD, Nvidia, TSMC, Arm, Qualcomm news that affects Intel) and **Hot** (the most talked-about Intel story). Use these tags: `CEO`, `Customers`, `Foundry & customers`, `Rivals`, `Hot`. Skip a category with no real news; never repeat an item already in the brief; 4-10 news items in total.
3c. **Key points for every news item** (brief items too): `"points"`: 2-5 short lines in your own words (facts, numbers, who/when, what's confirmed), with matching `zh.news[i].points`. The pop-up shows these so yc rarely needs the browser. Never copy article text; the "Read the full article" button stays for the original.
3d. **Analyst targets (yc's ask, 24 Dec: pop-up showing who said it, a link explaining it, and "you should give your opinion as well").** For each row in `targets`, add the same-index entry in `target_notes`: `firm, analyst, rating, change, date, why[2-4 own-words reasons], note (optional), source, url` (search the web for the call; for "Consensus" and "Street high" say where the figure comes from and flag it if stale). Copy unchanged notes from the previous edition when the targets didn't change. Add `my_view`: `{text, points[3]}` — Claude's own read of the targets (labelled in the app as Claude's view, not advice). Matching `zh.target_notes` and `zh.my_view`.
4. `bash src/tools/update.sh /home/user/new-edition.json <charts_folder>`
   Success = last line `pushed to yct4792-cpu/intel-daily`. Then check the GitHub Pages run finished: `gh api repos/yct4792-cpu/intel-daily/commits/main/check-runs --jq '.check_runs[]|select(.name=="deploy")|.conclusion'` → `success` (poll up to ~3 min).
5. On failure, report the step and the error. Don't email or message anyone.

## B. Weekly company briefs (21 companies, Saturdays)

- **Week id (`week_of`):** the Monday of the trading week being summarised, `YYYY-MM-DD`. On the Saturday run that is the run date minus 5 days (Sat 26 Dec 2026 → `2026-12-21`).
- **Published when:** `src/companies/data/NVDA/<week_of>.json` exists on main (every company gets one; NVDA is the marker).

Steps:
1. For every company in `src/companies/companies.json`, research the week on the web (6-10 news items: the week's main stories plus, where there is news, one each tagged `CEO`, `Customers`, `Rivals`, `Hot`; every item with 2-5 own-words `points` and matching zh points; plus `analysts.calls` (3-6 named analyst calls with who/when/rating/target/reasons/link) and `analysts.my_view` (Claude's own read), with zh) and write `src/companies/incoming/<TICKER>.json` per `src/companies/BRIEF_SCHEMA.md` (with zh block). Split into about 5 parallel helpers of 4-5 companies. Check each: `python3 -I src/tools/validate_co.py src/companies/incoming/<TICKER>.json` → OK.
2. Profiles: for each company, re-judge the checkpoint colours in `src/companies/profiles/<TICKER>.json` against the week's news; refresh segments, balance, guidance and rivals only if the company or a rival reported results since the profile's `as_of`. Check: `python3 -I src/tools/validate_profile.py src/companies/profiles/<TICKER>.json`.
3. `bash src/tools/weekly.sh` → success line `weekly briefs published` (briefs that fail stay in incoming/ and are reported). Confirm the Pages deploy as in A.4.
4. Usage guide: about 1.2M tokens for the 21 briefs, plus 10-20% for profiles (more in earnings season).

## Rules (yc's)
- Every page keeps the bottom-right corner and the tab bar clear; no content shows under the tab bar (see `src/skill/SKILL.md`).
- English + 中文 on every page; never invent numbers (null if unknown); not financial advice.
- More detail, lessons and field tables: `src/skill/SKILL.md`.
