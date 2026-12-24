# Company profile: slow-changing facts, one file per company

Path: companies/profiles/<TICKER>.json (TICKER as in companies.json). Valid JSON, no comments.
Fill it from pages you actually read. Never invent a number; leave a field out if you can't find it.
Refresh it when the company reports results, changes CEO, or a rival reports; re-judge the checkpoints every week.
No links anywhere in this file except "url" fields (none are required).

```json
{
 "ticker": "NVDA",
 "as_of": "Q3 FY2027 results (19 Nov 2026)",
 "about": {
   "founded": "1993",
   "founders": "Jensen Huang, Chris Malachowsky, Curtis Priem",
   "hq": "Santa Clara, California, USA",
   "ceo": "Jensen Huang (co-founder, CEO since 1993)",
   "employees": "about 36,000 (FY2026)",
   "what": "2-3 sentences: what the company sells and to whom, in plain words.",
   "story": "3-5 sentences: where it came from and the big turns in its history."
 },
 "segments": [ {"name": "Data Center", "rev": 107.6, "op": null} ],   // $ billions, latest quarter; op = operating profit, null if not reported by segment
 "segments_note": "Q3 FY2027, $ billions. One sentence on the mix.",
 "balance": {"cash_bn": 60.6, "debt_bn": 8.5, "fcf_ttm_bn": 77.3, "source": "Company 10-Q / StockAnalysis"},
 "guidance": [ ["Q4 revenue", "$130B ±2%"], ["Q4 gross margin", "71-72%"] ],   // 0-4 rows
 "big_holder": "Jensen Huang owns about 3.5%",   // optional, one line
 "checkpoints": [                       // 3-4 things that decide whether the bull case holds; Claude's own picks
   {"name": "Data center growth stays above 50%", "status": "green|amber|red", "value": "+110% y/y in Q3", "note": "1 sentence why this colour"}
 ],
 "peers": [                             // the company itself first, then 3 main rivals; latest reported quarter each
   {"name": "Nvidia", "ticker": "NVDA", "rev": "$115.8B", "growth": 103, "gm": 74.9, "focus": "Data center $107.6B"}
 ],
 "peers_takeaway": "1-2 sentences: how it stacks up against rivals.",
 "peers_note": "Which quarter each figure is from.",
 "zh": {                                // Simplified Chinese, same order and counts
   "about": {"founders": "", "hq": "", "ceo": "", "employees": "", "what": "", "story": ""},
   "segments": [ "" ], "segments_note": "",
   "guidance": [ "" ],                  // labels only
   "big_holder": "",
   "checkpoints": [ {"name": "", "value": "", "note": ""} ],
   "peers": [ "" ],                     // focus text only
   "peers_takeaway": "", "peers_note": ""
 }
}
```
Check with: python3 -I tools/validate_profile.py companies/profiles/<TICKER>.json
