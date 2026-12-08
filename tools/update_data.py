#!/usr/bin/env python3
"""Refresh the "Latest opinions" lists baked into index.html (keyless, public domain sources):
- Supreme Court: the current term's slip opinions page on supremecourt.gov (case name, date, docket, author, citation, and the
  Court's own one-line summary from the page).
- Federal appeals courts: CourtListener (Free Law Project) RSS/Atom feeds for the 13 circuits (case name, court, date, link).
The curated plain-English case archive is edited by hand. Optional COURTLISTENER_TOKEN is not needed for the feeds."""
import datetime, html, re, xml.etree.ElementTree as ET
from datautil import fetch, read, write, region, js_var, set_data_date, status, warn

CIRCUITS = [("ca1", "1st Circuit"), ("ca2", "2nd Circuit"), ("ca3", "3rd Circuit"), ("ca4", "4th Circuit"), ("ca5", "5th Circuit"), ("ca6", "6th Circuit"),
            ("ca7", "7th Circuit"), ("ca8", "8th Circuit"), ("ca9", "9th Circuit"), ("ca10", "10th Circuit"), ("ca11", "11th Circuit"),
            ("cadc", "D.C. Circuit"), ("cafc", "Federal Circuit")]
JUSTICES = {"R": "Chief Justice Roberts", "T": "Justice Thomas", "A": "Justice Alito", "S": "Justice Sotomayor", "K": "Justice Kagan", "G": "Justice Gorsuch",
            "B": "Justice Kavanaugh", "AB": "Justice Barrett", "KBJ": "Justice Jackson", "PC": "Per curiam", "D": "Decree"}
A = "{http://www.w3.org/2005/Atom}"

def term_now():
    d = datetime.date.today()
    return (d.year if d.month >= 10 else d.year - 1) % 100

def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()

def scotus(term):
    url = f"https://www.supremecourt.gov/opinions/slipopinion/{term:02d}"
    h = fetch(url); out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 5: continue
        c = [clean(x) for x in cells]
        try: d = datetime.datetime.strptime(c[1], "%m/%d/%y").date()
        except ValueError: continue
        link = re.search(r"href=['\"]([^'\"]+\.pdf)['\"]", cells[3])
        summ = re.search(r"title=\"([^\"]*)\"", cells[3]) or re.search(r"title='([^']*)'", cells[3])
        s = clean(summ.group(1)) if summ else ""
        if len(s) > 400: s = s[:400].rsplit(" ", 1)[0] + "…"
        out.append({"name": c[3], "date": d.isoformat(), "docket": c[2], "author": JUSTICES.get(c[4], c[4]),
                    "cite": c[5] if len(c) > 5 else "", "summary": s,
                    "url": ("https://www.supremecourt.gov" + link.group(1)) if link and link.group(1).startswith("/") else (link.group(1) if link else url)})
    out.sort(key=lambda x: x["date"], reverse=True)
    return out

def appeals():
    out, ok = [], 0
    for slug, name in CIRCUITS:
        try:
            root = ET.fromstring(fetch(f"https://www.courtlistener.com/feed/court/{slug}/").encode())
            ok += 1
        except Exception as e:
            warn(f"CourtListener feed {slug} unavailable: {e}"); continue
        for e in root.findall(A + "entry"):
            t = clean(e.findtext(A + "title")); p = (e.findtext(A + "published") or "")[:10]
            l = e.find(A + "link")
            if t and p and l is not None:
                out.append({"name": t, "court": name, "date": p, "url": l.get("href")})
    seen, uniq = set(), []
    for x in sorted(out, key=lambda x: (x["date"], x["name"]), reverse=True):
        if x["url"] in seen: continue
        seen.add(x["url"]); uniq.append(x)
    return uniq, ok

def main():
    old = region(read(), "LATEST")
    import json
    try: prev = json.loads(old.split("=", 1)[1].strip().rstrip(";"))
    except Exception: prev = {}
    L = {"updated": datetime.datetime.now(datetime.timezone.utc).date().isoformat()}
    try: L["scotus"] = scotus(term_now())
    except Exception as e: warn(f"supremecourt.gov unavailable, keeping previous list: {e}"); L["scotus"] = prev.get("scotus", [])
    app, ok = appeals()
    if ok < 7:
        warn(f"only {ok}/13 CourtListener feeds loaded; keeping previous appeals list"); app = prev.get("appeals", app)
    wk = (datetime.date.fromisoformat(L["updated"]) - datetime.timedelta(days=7)).isoformat()
    L["week_count"] = sum(1 for a in app if a["date"] > wk)
    per = {}; kept = []
    for a in app:
        per[a["court"]] = per.get(a["court"], 0) + 1
        if per[a["court"]] <= 15: kept.append(a)
    L["appeals"] = kept
    if not L["scotus"] and not L["appeals"]:
        status(result="skipped", reason="no sources"); return
    write(region(read(), "LATEST", js_var("LATEST", L)))
    set_data_date(L["updated"])
    status(result="updated", scotus=len(L["scotus"]), appeals=len(L["appeals"]), feeds_ok=ok)

if __name__ == "__main__":
    main()
