#!/usr/bin/env python3
"""Programmatic, pre-rendered pages for Court Decisions Tracker (Dec 12, 2026), run by tools/sitekit.py build.
Reads the LATEST block (refreshed daily by tools/update_data.py) and the curated CASES archive in index.html.
Every opinion seen is kept in data/opinions-archive.json so pages never disappear when the 7-day feeds roll over.
Writes: cases/ (hub + one page per curated case), supreme-court/opinions/<docket>/ (slip opinions), court/<court>/ (14 hubs),
topic/<topic>/ hubs, and pre-renders the home page stats + latest lists into static HTML."""
import json, os, re, datetime
from entity_common import E, slug, trunc, page, crumbs, crumbhtml, faqld, faqhtml, table, Out, region_json, load_json, save_json, fill, set_links, fdate

SITE = "Court Decisions Tracker"
COURTS = ["Supreme Court", "1st Circuit", "2nd Circuit", "3rd Circuit", "4th Circuit", "5th Circuit", "6th Circuit", "7th Circuit", "8th Circuit",
          "9th Circuit", "10th Circuit", "11th Circuit", "D.C. Circuit", "Federal Circuit"]
CFULL = {"Supreme Court": "U.S. Supreme Court", "D.C. Circuit": "U.S. Court of Appeals for the D.C. Circuit", "Federal Circuit": "U.S. Court of Appeals for the Federal Circuit"}
def cfull(c): return CFULL.get(c, "U.S. Court of Appeals for the " + c)
def cslug(c): return "supreme-court" if c == "Supreme Court" else slug(c)

def parse_cases(h):
    i = h.index("var CASES=[") + len("var CASES="); j = h.index("\n];", i) + 2
    js = h[i:j]
    js = re.sub(r'([{,])([A-Za-z_]\w*):(?=["\d])', r'\1"\2":', js)
    return json.loads(js)

def sname(n): return re.sub(r"\s*Revisions?:.*$", "", n).strip()

def generate(root, cfg):
    p = os.path.join(root, "index.html"); h = open(p, encoding="utf-8").read()
    L = region_json(h, "LATEST"); CASES = parse_cases(h)
    rev = re.search(r'var REVIEWED="([\d-]+)"', h).group(1)
    base = cfg["site_url"].rstrip("/"); upd = L.get("updated") or rev
    # ---- archive (only grows)
    A = load_json(root, "data/opinions-archive.json", {"scotus": {}, "appeals": {}})
    for s in L.get("scotus", []):
        k = s["docket"]; x = dict(s); x["first_seen"] = A["scotus"].get(k, {}).get("first_seen", upd); A["scotus"][k] = x
    for a in L.get("appeals", []):
        k = a["url"]
        if k not in A["appeals"]: A["appeals"][k] = dict(a, first_seen=upd)
    save_json(root, "data/opinions-archive.json", A)
    scotus = sorted(A["scotus"].values(), key=lambda x: x["date"], reverse=True)
    appeals = sorted(A["appeals"].values(), key=lambda x: (x["date"], x["name"]), reverse=True)
    o = Out(root, ["cases", "court", "topic", "supreme-court"])
    for c in CASES: c["slug"] = slug(c["n"])
    def docket_of(c):
        m = re.search(r"No[s]?\.\s*([\w-]+)", c.get("meta", "")); return m.group(1) if m else None
    case_by_docket = {docket_of(c): c for c in CASES if docket_of(c)}
    src = '<p class="mut" style="font-size:13px">Plain-English summaries are our own explanations, not legal advice; always read the opinion itself. Opinion lists come from supremecourt.gov and CourtListener (Free Law Project) and refresh automatically every day. Last update %s.</p>' % E(fdate(upd))
    def case_card(c):
        return '<div class="card"><p class="mut" style="margin:0">%s \u00b7 %s \u00b7 %s \u00b7 %s</p><h3 style="margin:6px 0"><a href="/cases/%s/">%s</a></h3><p style="margin:0">%s</p></div>' % (E(c["status"]), E(c["court"]), E(c["topic"]), E(c["dlabel"]), c["slug"], E(c["n"]), E(c["plain"]))
    def oplist(rows, n=60):
        return '<ul class="plain">' + "".join('<li><a href="%s" rel="noopener" target="_blank">%s</a> <span class="mut">\u00b7 %s \u00b7 %s</span></li>' % (E(a["url"]), E(a["name"]), E(fdate(a["date"], True)), E(a["court"])) for a in rows[:n]) + "</ul>"
    # ---- curated case pages
    for c in CASES:
        decided = c["status"] != "Pending"
        title = trunc("%s (%s, %s): %s" % (c["n"], c["court"], c["date"][:4], c["status"]), 95)
        desc = trunc("%s \u2014 %s, %s. %s" % (c["n"], c["court"], c["dlabel"], c["plain"]), 158)
        q1 = ("What did the court decide in %s?" % c["n"]) if decided else ("What is %s about?" % c["n"])
        faq = [(q1, c["plain"]), ("Why does %s matter?" % c["n"], c["why"])]
        if c["status"] == "Cert denied":
            faq.append(("Does cert denied mean the Supreme Court agreed with the lower court?", "No. A denial of certiorari means the Court declined to hear the case; it is not a ruling on the merits, and the lower-court decision simply stands."))
        rel = [x for x in CASES if x is not c and (x["topic"] == c["topic"] or x["court"] == c["court"])][:6]
        items = [("Cases", "/cases/"), (c["court"], "/court/%s/" % cslug(c["court"])), (c["n"], "/cases/%s/" % c["slug"])]
        body = (crumbhtml(items) + "<h1>%s</h1>" % E(c["n"]) +
                '<p class="mut">%s \u00b7 %s \u00b7 <a href="/topic/%s/">%s</a> \u00b7 %s</p>' % (E(cfull(c["court"])), E(c["dlabel"]), slug(c["topic"]), E(c["topic"]), E(c["meta"])) +
                '<div class="card"><p class="mut" style="margin:0">Status</p><p class="big" style="font-size:28px">%s</p><p style="margin:0">%s</p></div>' % (E(c["status"]), E(c["plain"])) +
                "<h2>Why it matters</h2><p>%s</p>" % E(c["why"]) +
                '<p>Source: <a href="%s" target="_blank" rel="noopener">%s \u2197</a></p>' % (E(c["src"]), E(c["slabel"])) +
                faqhtml(faq) + ("<h2>Related cases</h2>" + "".join(case_card(x) for x in rel) if rel else "") +
                '<p><a class="btn" href="/">See all new decisions</a> <a href="/court/%s/">More from the %s</a></p>' % (cslug(c["court"]), E(c["court"])) + src)
        art = {"@context": "https://schema.org", "@type": "Article", "headline": trunc(c["n"] + ": " + c["plain"], 110), "description": desc, "dateModified": rev,
               "about": {"@type": "Thing", "name": c["n"]}, "publisher": {"@type": "Organization", "name": cfg.get("publisher", SITE)}, "mainEntityOfPage": base + "/cases/%s/" % c["slug"]}
        o.write("cases/%s/" % c["slug"], page(SITE, title, body, [art, faqld(faq), crumbs(base, items)]), desc)
    # ---- Supreme Court slip opinion pages
    for s in scotus:
        nm = sname(s["name"]); dk = slug(s["docket"]); cc = case_by_docket.get(s["docket"])
        title = trunc("%s, No. %s (U.S. Supreme Court, %s) \u2014 opinion summary" % (nm, s["docket"], fdate(s["date"], True)), 95)
        desc = trunc("%s (No. %s), decided %s%s. %s" % (nm, s["docket"], fdate(s["date"]), (" \u00b7 " + s["author"]) if s.get("author") else "", s.get("summary") or "Read the Supreme Court's slip opinion."), 158)
        faq = [("What did the Supreme Court decide in %s?" % nm, s.get("summary") or "See the Court's slip opinion linked on this page."),
               ("Who wrote the opinion in %s?" % nm, "%s, issued %s (docket No. %s%s)." % (s.get("author") or "The Court", fdate(s["date"]), s["docket"], (", " + s["cite"]) if s.get("cite") else ""))]
        items = [("Cases", "/cases/"), ("Supreme Court", "/court/supreme-court/"), (nm, "/supreme-court/opinions/%s/" % dk)]
        body = (crumbhtml(items) + "<h1>%s</h1>" % E(nm) +
                '<div class="grid"><div class="st">Decided<b>%s</b></div><div class="st">Docket<b>No. %s</b></div><div class="st">Opinion<b>%s</b></div><div class="st">Citation<b>%s</b></div></div>' % (E(fdate(s["date"])), E(s["docket"]), E(s.get("author") or "\u2014"), E(s.get("cite") or "\u2014")) +
                ('<div class="card"><p class="mut" style="margin:0">From the Court\u2019s summary</p><p style="margin:6px 0 0">%s</p></div>' % E(s["summary"]) if s.get("summary") else "") +
                ('<p>Our plain-English explainer: <a href="/cases/%s/">%s</a></p>' % (cc["slug"], E(cc["n"])) if cc else "") +
                '<p><a class="btn" href="%s" target="_blank" rel="noopener">Read the slip opinion (PDF) \u2197</a></p>' % E(s["url"]) + faqhtml(faq) +
                "<h2>Other Supreme Court opinions this term</h2><ul class=\"plain\">" + "".join('<li><a href="/supreme-court/opinions/%s/">%s</a> <span class="mut">\u00b7 %s</span></li>' % (slug(x["docket"]), E(sname(x["name"])), E(fdate(x["date"], True))) for x in scotus if x is not s) + "</ul>" + src)
        o.write("supreme-court/opinions/%s/" % dk, page(SITE, title, body, [faqld(faq), crumbs(base, items)]), desc)
    # ---- court hubs
    wk = (datetime.date.fromisoformat(upd) - datetime.timedelta(days=7)).isoformat()
    for ct in COURTS:
        cs = sorted([c for c in CASES if c["court"] == ct], key=lambda c: c["date"], reverse=True)
        ops = [a for a in appeals if a["court"] == ct]
        nwk = sum(1 for a in ops if a["date"] > wk)
        items = [("Cases", "/cases/"), (ct, "/court/%s/" % cslug(ct))]
        if ct == "Supreme Court":
            title = "Supreme Court Decisions & Opinions: Latest Rulings Explained (%s)" % fdate(upd, True)
            desc = "Latest U.S. Supreme Court opinions and orders in plain English: %d slip opinions this term, %d explained cases, pending arguments. Updated %s." % (len(scotus), len(cs), fdate(upd))
            lst = "<h2>Opinions of the Court this term</h2><ul class=\"plain\">" + "".join('<li><a href="/supreme-court/opinions/%s/">%s</a> <span class="mut">\u00b7 %s \u00b7 No. %s</span></li>' % (slug(x["docket"]), E(sname(x["name"])), E(fdate(x["date"], True)), E(x["docket"])) for x in scotus) + "</ul>"
        else:
            title = "%s Opinions: Latest Federal Appeals Decisions (%s)" % (ct, fdate(upd, True))
            desc = "New opinions from the %s: %d listed from the past 7 days, %d tracked in total, plus plain-English explainers of notable rulings. Updated %s." % (cfull(ct), nwk, len(ops), fdate(upd))
            lst = "<h2>Latest %s opinions</h2>" % E(ct) + (oplist(ops) if ops else "<p>No recent opinions listed.</p>")
        body = (crumbhtml(items) + "<h1>%s decisions</h1>" % E(cfull(ct)) +
                '<div class="grid"><div class="st">Explained here<b>%d</b><span class="mut">plain-English case pages</span></div><div class="st">%s<b>%d</b><span class="mut">%s</span></div></div>' % (len(cs), "Slip opinions" if ct == "Supreme Court" else "Past 7 days", len(scotus) if ct == "Supreme Court" else nwk, "this term" if ct == "Supreme Court" else "opinions listed") +
                ("<h2>Explained cases</h2>" + "".join(case_card(c) for c in cs) if cs else "") + lst +
                '<h2>Other courts</h2><p class="links">' + " ".join('<a href="/court/%s/">%s</a>' % (cslug(x), E(x)) for x in COURTS if x != ct) + "</p>" + src)
        o.write("court/%s/" % cslug(ct), page(SITE, title, body, [crumbs(base, items)]), desc)
    # ---- topic hubs
    topics = sorted(set(c["topic"] for c in CASES))
    for t in topics:
        cs = sorted([c for c in CASES if c["topic"] == t], key=lambda c: c["date"], reverse=True)
        items = [("Cases", "/cases/"), (t, "/topic/%s/" % slug(t))]
        title = "%s Court Decisions: Recent Rulings Explained in Plain English" % t
        desc = trunc("%d recent Supreme Court and federal appeals decisions on %s, explained in plain English: %s." % (len(cs), t.lower(), "; ".join(c["n"] for c in cs[:3])), 158)
        body = (crumbhtml(items) + "<h1>%s: recent court decisions</h1>" % E(t) + "".join(case_card(c) for c in cs) +
                '<h2>Other topics</h2><p class="links">' + " ".join('<a href="/topic/%s/">%s</a>' % (slug(x), E(x)) for x in topics if x != t) + "</p>" + src)
        o.write("topic/%s/" % slug(t), page(SITE, title, body, [crumbs(base, [items[0], items[1]])]), desc)
    # ---- hub
    allc = sorted(CASES, key=lambda c: c["date"], reverse=True)
    body = ("<h1>Court decisions explained</h1><p>%d notable Supreme Court and federal appeals cases in plain English, %d Supreme Court slip opinions this term, and %d federal appeals opinions tracked from CourtListener feeds.</p>" % (len(CASES), len(scotus), len(appeals)) +
            "<h2>By court</h2><p class=\"links\">" + " ".join('<a href="/court/%s/">%s</a>' % (cslug(x), E(x)) for x in COURTS) + "</p>" +
            "<h2>By topic</h2><p class=\"links\">" + " ".join('<a href="/topic/%s/">%s</a>' % (slug(x), E(x)) for x in topics) + "</p>" +
            "<h2>All explained cases</h2>" + table(["Case", "Court", "Date", "Status"], [['<a href="/cases/%s/">%s</a>' % (c["slug"], E(c["n"])), E(c["court"]), E(c["dlabel"]), E(c["status"])] for c in allc]) + src)
    o.write("cases/", page(SITE, "Court Decisions Explained: Supreme Court & Federal Appeals Cases (%s)" % fdate(upd, True), body, [crumbs(base, [("Cases", "/cases/")])]),
            "Browse %d Supreme Court and federal appeals decisions explained in plain English, by court and topic, plus the latest slip opinions. Updated %s." % (len(CASES), fdate(upd)))
    prerender_home(p, h, L, CASES, rev, upd, topics)
    return o.pages

def prerender_home(p, h, L, CASES, rev, upd, topics):
    sc, ap = L.get("scotus", []), L.get("appeals", [])
    alld = sorted([x["date"] for x in ap + sc])
    h = fill(h, "pUpd", "Updated " + fdate(upd)); h = fill(h, "fUpd", fdate(upd)); h = fill(h, "fRev", fdate(rev))
    h = fill(h, "pLatest", "Latest opinion: " + (fdate(alld[-1], True) if alld else "\u2014"))
    h = fill(h, "sTotal", str(len(CASES))); h = fill(h, "sOT", str(len(sc)))
    wk = (datetime.date.fromisoformat(upd) - datetime.timedelta(days=7)).isoformat()
    h = fill(h, "sWeek", str(L["week_count"] if L.get("week_count") is not None else sum(1 for a in ap if a["date"] > wk)))
    nx = sorted([c for c in CASES if c["status"] == "Pending" and c["date"] >= upd], key=lambda c: c["date"])
    if nx:
        h = fill(h, "sNext", datetime.date.fromisoformat(nx[0]["date"]).strftime("%b %-d"))
        pl = nx[0]["plain"].split(":")[0]; h = fill(h, "sNextL", "next argument tracked here: " + E(pl.lower() if len(pl) < 60 else nx[0]["n"]))
    else:
        h = fill(h, "sNext", str(len(ap))); h = fill(h, "sNextL", "recent appeals opinions listed")
    lf = lambda s: '<a href="%s" target="_blank" rel="noopener">%s</a>' % (E(s["url"]), E(s["name"]))
    h = fill(h, "scotusList", "".join('<li>%s<div class="lm">%s \u00b7 No. %s%s%s</div>%s</li>' % (lf(s), fdate(s["date"], True), E(s["docket"]), (" \u00b7 " + E(s["author"])) if s.get("author") else "", (" \u00b7 " + E(s["cite"])) if s.get("cite") else "", ('<div class="ls">From the Court\u2019s summary: ' + E(s["summary"]) + "</div>") if s.get("summary") else "") for s in sc) or "<li>No opinions of the Court yet this term.</li>")
    h = fill(h, "appList", "".join('<li>%s<div class="lm">%s \u00b7 %s</div></li>' % (lf(a), fdate(a["date"], True), E(a["court"])) for a in ap[:40]) or "<li>No recent opinions.</li>")
    h = fill(h, "grid", "".join('<article class="case"><div class="meta"><span class="tag">%s</span><span class="tag">%s</span><span class="tag">%s</span></div><h3><a href="/cases/%s/">%s</a></h3><div class="sub">%s \u00b7 %s</div><p class="plain">%s</p><p class="why"><strong>Why it matters:</strong> %s</p></article>' % (E(c["status"]), E(c["court"]), E(c["topic"]), c["slug"], E(c["n"]), E(c["dlabel"]), E(c["meta"]), E(c["plain"]), E(c["why"])) for c in CASES))
    h = fill(h, "count", "%d of %d cases shown" % (len(CASES), len(CASES)))
    links = ('<section class="panel" aria-label="Browse decisions" style="margin:22px 0"><h2>Browse decisions by court and topic</h2><p>' +
             " \u00b7 ".join('<a href="/court/%s/">%s</a>' % (cslug(x), E(x)) for x in COURTS) + "</p><p>" +
             " \u00b7 ".join('<a href="/topic/%s/">%s</a>' % (slug(x), E(x)) for x in topics) + '</p><p><a href="/cases/">All explained cases</a> \u00b7 ' +
             " \u00b7 ".join('<a href="/supreme-court/opinions/%s/">%s</a>' % (slug(s["docket"]), E(sname(s["name"]))) for s in sc) + "</p></section>")
    h = set_links(h, links, "\n<footer>Summaries are plain-English")
    open(p, "w", encoding="utf-8").write(h)
