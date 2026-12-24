# Weekly company brief: one JSON file per company per week

Path while writing: companies/incoming/<TICKER>.json (TICKER as in companies.json).
Write in plain everyday English, short sentences, investor-useful, no hype, not advice.
Every fact must come from a page you actually read this week (web search + the page). Never invent a number; leave a field out or use null if you can't find it.
Links: only the article's own https URL as the search result listed it (no google.com/url redirects, no tracking ? query unless the page needs it). Only in "url" fields.

```json
{
 "ticker": "NVDA",
 "week_of": "2026-12-21",            // Monday of the week covered
 "written": "2026-12-23",
 "price": 123.45,                     // last close you found (number, USD)
 "price_date": "22 Dec 2026",
 "week_change_pct": -2.1,             // % change over the past 5 trading days, null if unknown
 "ytd_pct": 35.0,                     // null if unknown
 "range_52w": [86.6, 212.2],          // [low, high], null if unknown
 "market_cap": "$4.4T",
 "next_earnings": "25 Feb 2027",      // text, or null if not announced
 "headline": "One or two sentences: the main story of the week.",
 "tldr": "3-4 sentences: price, what moved it, what to watch, key levels.",
 "short_term": {"view": "Bullish|Neutral|Bearish", "text": "1-3 sentences, weeks ahead"},
 "long_term":  {"view": "Bullish|Neutral|Bearish", "text": "1-3 sentences, 1-3 years"},
 "levels": {"support": 110, "resistance": 130, "text": "One sentence on the key levels."},
 "news": [                            // 6 to 10 items, most important first; cover CEO, Customers, Rivals and Hot news where there is any
   {"tag": "Earnings|Product|Deal|Policy|Legal|Market|CEO|Customers|Rivals|Hot|Analyst",
    "tone": "up|down|am|neu",          // up = good for the stock, down = bad, am = mixed/watch, neu = neutral
    "title": "Short title", "text": "1-2 sentences", "detail": "Why it matters: 1-2 sentences",
    "source": "Reuters", "url": "https://...",
    "points": ["2-5 short lines in your own words: key facts, numbers, who/when, what is confirmed"]}
 ],
 "unconfirmed": [ {"text": "Single-source rumour, 1 sentence", "source": "Site", "url": "https://..."} ],  // 0 to 3
 "analysts": {"consensus_target": 250.0, "high": 350.0, "low": 150.0,
              "ratings": {"Strong Buy": 0, "Buy": 50, "Hold": 5, "Sell": 1},   // counts, any keys of Strong Buy/Buy/Hold/Sell/Strong Sell
              "note": "1-2 sentences on recent rating/target changes, with firm names.",
              "calls": [                // 3-6 named analyst calls, newest first; each opens a pop-up in the app
                {"firm": "Wells Fargo", "analyst": "Name or null", "rating": "Overweight", "target": 250.0,
                 "change": "Raised to $250 from $220", "date": "18 Dec 2026",
                 "why": ["2-4 short own-words reasons the firm gave"], "source": "Site", "url": "https://..."}
              ],
              "my_view": {"text": "2-3 sentences: Claude's own read of what the targets and recent calls say (labelled in the app as Claude's view, not advice)",
                          "points": ["what could push targets up", "what could push them down", "what to expect meanwhile"]}},
 "fundamentals_period": "Q3 FY2027 (reported 19 Nov 2026)",
 "fundamentals": [ ["Revenue", "$57.0B (+62% y/y)", "Bullish"], ["Gross margin", "73.6%", "Neutral"] ],  // 4 to 6 rows
 "products": {
   "on_sale": [ {"name": "Blackwell Ultra (GB300)", "kind": "Data center AI GPU", "what": "1 sentence", "date": "Shipping since Q3 2025", "src": "Site", "url": "https://..."} ],   // 2 to 4
   "coming":  [ {"name": "Rubin", "kind": "Data center AI GPU", "status": "Announced|Expected|Sampling|Rumoured|Confirmed", "what": "1 sentence", "date": "2H 2026", "src": "Site", "url": "https://..."} ]  // 2 to 4
 },
 "catalysts": [ ["6 Jan 2027", "CES keynote"], ["25 Feb 2027", "Q4 results"] ],   // 2 to 5, soonest first
 "sources": "Reuters, CNBC, Company IR",
 "zh": {                               // Simplified Chinese, same order and count as the English lists
   "headline": "", "tldr": "", "short_term_text": "", "long_term_text": "", "levels_text": "",
   "news": [ {"tag": "", "title": "", "text": "", "detail": "", "points": [""]} ],
   "unconfirmed": [ "" ],
   "analyst_note": "", "analyst_calls": [ {"firm": "", "rating": "", "change": "", "date": "", "why": [""], "note": ""} ],
   "my_view": {"text": "", "points": [""]},
   "fundamentals_period": "", "fundamentals_labels": [ "" ],
   "products": {"on_sale": [ {"kind": "", "what": "", "date": ""} ], "coming": [ {"kind": "", "status": "", "what": "", "date": ""} ]},
   "catalysts": [ ["", ""] ]
 }
}
```
(No // comments in the real file; it must be valid JSON.)
Check it with: python3 -I tools/validate_co.py companies/incoming/<TICKER>.json
