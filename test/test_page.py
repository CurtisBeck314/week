#!/usr/bin/env python3
"""Checks the week page with made-up data. Run it before every push:

    python3 test/test_page.py            (add a folder name to save screenshots there)

It fails if a long web address shows anywhere on the page, if a tap would go to the wrong
address, if the page logs an error, or if anything runs off a phone screen.
Needs Python's playwright with Chromium.

PUBLIC REPOSITORY: everything in this file is invented. Never add a real event title, name,
place, key, ID or link.
"""
import datetime as dt
import json
import pathlib
import re
import sys
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

PAGE = pathlib.Path(__file__).resolve().parent.parent / "index.html"
SHOTS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
X = "x1Y2z3" * 20   # makes an address long

# address -> what the page has to show for it
NAMES = [
    ("https://m.uber.com/ul/?action=setPickup&pickup=my_location&dropoff[formatted_address]=" + X, "Open in Uber"),
    ("https://www.google.com/maps/dir/?api=1&origin=A&destination=B&waypoints=C%7CD&travelmode=driving&z=" + X, "Open the route in Google Maps"),
    ("https://www.google.com/maps/dir/A/B/C/@1.0,-2.0,12z/data=" + X, "Open the route in Google Maps"),
    ("https://www.google.com/maps/place/Somewhere/@1.0,-2.0,17z/data=" + X, "Open in Google Maps"),
    ("https://www.google.com/maps/search/?api=1&query=" + X, "Open in Google Maps"),
    ("https://maps.google.com/?daddr=" + X, "Open the route in Google Maps"),
    ("https://maps.google.com/?q=" + X, "Open in Google Maps"),
    ("https://maps.app.goo.gl/AbCdEf", "Open in Google Maps"),
    ("https://maps.apple.com/?daddr=" + X, "Open the route in Apple Maps"),
    ("https://maps.apple.com/?q=" + X, "Open in Apple Maps"),
    ("https://docs.google.com/document/d/" + X + "/edit", "Open the Google Doc"),
    ("https://docs.google.com/spreadsheets/d/" + X + "/edit#gid=0", "Open the Google Sheet"),
    ("https://docs.google.com/presentation/d/" + X + "/edit", "Open the slides"),
    ("https://docs.google.com/forms/d/e/" + X + "/viewform", "Open the form"),
    ("https://forms.gle/AbCdEf", "Open the form"),
    ("https://drive.google.com/file/d/" + X + "/view", "Open in Google Drive"),
    ("https://mail.google.com/mail/u/0/#inbox/" + X, "Open in Gmail"),
    ("https://calendar.google.com/calendar/event?eid=" + X, "Open in Google Calendar"),
    ("https://meet.google.com/abc-defg-hij", "Join on Google Meet"),
    ("https://example.zoom.us/j/123?pwd=" + X, "Join on Zoom"),
    ("https://teams.microsoft.com/l/meetup-join/" + X, "Join on Teams"),
    ("https://www.youtube.com/watch?v=AbCdEf", "Watch on YouTube"),
    ("https://youtu.be/AbCdEf", "Watch on YouTube"),
    ("https://canvas.example.instructure.com/courses/1/" + X, "Open in Canvas"),
    ("https://store.steampowered.com/app/1/" + X, "Open in Steam"),
    ("https://tools.usps.com/go/TrackConfirmAction?tLabels=" + X, "Track on USPS"),
    ("https://claude.ai/artifact/" + X, "Open in Claude"),
    ("https://www.google.com/url?q=https%3A%2F%2Fm.uber.com%2Ful%2F%3Fz%3D" + X + "&sa=D", "Open in Uber"),
    # sites nobody listed still come out short
    ("https://www.example.com/a/long/way/down/" + X, "Open example.com"),
    ("https://shop.example.com:8443/cart?id=" + X, "Open shop.example.com"),
    ("https://a-very-long-machine-name.region-one.example.com/" + X, "Open region-one.example.com"),
    ("HTTPS://WWW.EXAMPLE.COM/" + X, "Open example.com"),
    # short ones show as they are
    ("https://example.com/", "example.com"),
    ("https://www.example.com/tickets", "example.com/tickets"),
    # a look-alike never gets a known site's name
    ("https://uber.com.example.net/ul/?z=" + X, "Open uber.com.example.net"),
    ("https://notuber.com/ul/?z=" + X, "Open notuber.com"),
    ("https://uber.com@example.net/ul/?z=" + X, "Open example.net"),
]
LONG = "https://www.example.com/a/long/way/down/" + X
# text -> what it reads like on the page, and where each tap goes
TEXTS = [
    ("Ride: " + LONG + ".", "Ride: Open example.com.", [LONG]),
    ("(see " + LONG + ")", "(see Open example.com)", [LONG]),
    ("https://example.com/a_(b)", "example.com/a_(b)", ["https://example.com/a_(b)"]),
    (LONG + "\n" + LONG, "Open example.com\nOpen example.com", [LONG, LONG]),
    ("https://example.com/?a=1&b=2", "example.com/?a=1&b=2", ["https://example.com/?a=1&b=2"]),
    ("www.example.com/a/long/way/down/" + X, "Open example.com", [LONG]),
    # typed without https://
    ("(direct link: photos.example.com/a/long/way/down/" + X + "). Next", "(direct link: Open photos.example.com). Next", ["https://photos.example.com/a/long/way/down/" + X]),
    ("docs.google.com/document/d/" + X, "Open the Google Doc", ["https://docs.google.com/document/d/" + X]),
    ("See example.org/tickets, then rest", "See example.org/tickets, then rest", ["https://example.org/tickets"]),
    # not addresses
    ("and/or 9:00/10:00 e.g./i.e. v1.2/3 Node.js/React a.m./p.m.", "and/or 9:00/10:00 e.g./i.e. v1.2/3 Node.js/React a.m./p.m.", []),
    ("someone@example.com or someone@example.com/x", "someone@example.com or someone@example.com/x", []),
    ("example.com", "example.com", []),
    ("no links <b>here</b> & none", "no links <b>here</b> & none", []),
    ("javascript:alert(1)", "javascript:alert(1)", []),
]
# what a calendar invite with formatted links turns into
HTML = [
    ('Go <a href="' + LONG + '">Tickets</a> now', "Go Tickets now", [LONG]),
    ('<a href="' + LONG + '">' + LONG + "</a>", "Open example.com", [LONG]),
    ("<p>One</p><p>Two <a href='https://example.com/?a=1&amp;b=2'>here</a></p>", "One\nTwo here", ["https://example.com/?a=1&b=2"]),
    ('<a href="javascript:alert(1)">Tap me</a>', "Tap me", []),
]


def feed(url, busy=True):
    """A made-up week with a long address in every field the page can show."""
    q = parse_qs(urlparse(url).query)
    start = dt.date.fromisoformat(q["from"][0])
    day = lambda i: (start + dt.timedelta(days=i)).isoformat()
    at = lambda i, t: day(i) + "T" + t + ":00"
    ev = lambda i, title, a, b, **kw: dict(dict(id="e%s%s" % (i, a), cal="must", title=title, allDay=False,
                                               start=at(i, a), end=at(i, b), location="", desc=""), **kw)
    many = "Plain words first. Bare: example.com/a/long/way/down/" + X + "\n" + "\n".join("- " + u for u, _ in NAMES)
    events = [
        ev(0, "Sample errand", "09:00", "10:30", location="1 Example St, Sampletown", desc=many),
        ev(1, "Sample call", "09:00", "10:00", location=LONG, desc="Join: " + LONG),
        ev(2, "Sample " + LONG, "09:00", "12:00", desc=HTML[0][0] + "<br>" + HTML[1][0]),
        ev(2, "Sample overlap " + LONG, "10:00", "13:00"),
        ev(3, "[Food] Sample dinner", "17:00", "19:00", cal="claude", desc=LONG),
        ev(4, "Sample class", "09:00", "10:00"),
        dict(id="all1", cal="must", title="Sample day " + LONG, allDay=True, start=day(5), end=day(6), location=LONG, desc=LONG),
    ]
    note = lambda m, d, src="Someone, " + LONG, sure="yes": {"From": "", "To": "", "Days": "", "Match": m, "Detail": d, "Source": src, "Sure": sure}
    plan = lambda t, a, b, k: {"Days": "Mon,Tue", "Start": a, "End": b, "Title": t, "Kind": k, "Where": LONG, "What": "Read " + LONG, "From": "", "To": ""}
    return {
        "ok": True, "from": day(0), "days": 7, "tz": "UTC", "now": at(0, "08:00"),
        "next": day(14), "events": events if busy else [],
        "plan": [plan("Study " + LONG, "1:00 PM", "3:00 PM", "study"), plan("wake " + LONG, "6:00 AM", "", "marker")],
        "notes": [note("Sample class", "Bring this: " + LONG), note("*", "Whole day: " + LONG), note("Sample call", LONG, sure="guess"),
                  note("Sample errand", LONG, sure="todo")],
        "labels": [{"Match": "Sample class", "Label": "Class", "Kind": "class"}],
        "settings": {"Title": "Sample term " + LONG},
    }


SCAN = """root => {
  const bad = [], w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const el = w.currentNode.parentElement, t = w.currentNode.data;
    if (!el || /^(SCRIPT|STYLE)$/.test(el.tagName)) continue;
    if (/https?:|www\\.|[\\uE000-\\uE002]/i.test(t) || /\\S{41,}/.test(t)) bad.push(t.slice(0, 90));
  }
  return bad;
}"""
WIDE = "e => e.scrollWidth - e.clientWidth"
READ = """html => { const d = document.createElement('div'); d.innerHTML = html;
  return [d.textContent, [...d.querySelectorAll('a')].map(a => a.getAttribute('href'))]; }"""

fails, checks = [], 0


def check(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def main():
    src = PAGE.read_text(encoding="utf-8")
    block = re.search(r"// ---- web addresses: start ----(.*?)// ---- web addresses: end ----", src, re.S)
    helpers = "\n".join(re.search(r"^  function %s\(.*?^  }$|^  function %s\(.*?}$" % (n, n), src, re.S | re.M).group(0) for n in ("esc", "plainText"))
    check(block, "index.html has lost the two 'web addresses' markers")
    if not block:
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        t = b.new_page()
        t.evaluate("code => { window.L = new Function(code + '; return { linkName, linkify, shortLinks, plainText };')(); }", helpers + block.group(1))
        for u, want in NAMES:
            got = t.evaluate("u => L.linkName(u)", u)
            check(got == want, "%s... shows %r, should be %r" % (u[:60], got, want))
            text, hrefs = t.evaluate("([u, r]) => eval(r)(L.linkify(u))", [u, READ])
            check(text == want and hrefs == [u], "%s... tap goes to %s" % (u[:60], hrefs))
        for raw, want, links in TEXTS + [(h, w, l) for h, w, l in HTML]:
            fn = "([x, r]) => eval(r)(L.linkify(%s))" % ("L.plainText(x)" if (raw, want, links) in HTML else "x")
            text, hrefs = t.evaluate(fn, [raw, READ])
            check(text == want, "%r reads %r, should be %r" % (raw[:60], text[:90], want))
            check(hrefs == links, "%r taps go to %s" % (raw[:60], hrefs))
            if (raw, want, links) not in HTML:
                check(t.evaluate("x => L.shortLinks(x)", raw) == want, "%r: shortLinks differs" % raw[:60])

        for scheme in ("light", "dark"):
            for busy in (True, False):
                name = "%s, %s week" % (scheme, "normal" if busy else "empty")
                ctx = b.new_context(viewport={"width": 402, "height": 720}, device_scale_factor=2, color_scheme=scheme, has_touch=True, is_mobile=True)
                pg = ctx.new_page()
                errs = []
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.route("https://script.google.com/**", lambda r: r.fulfill(
                    status=200, content_type="application/json", headers={"access-control-allow-origin": "*"},
                    body=json.dumps(feed(r.request.url, busy or r.request.url.find(empty) < 0))))
                monday = dt.date.today() - dt.timedelta(days=dt.date.today().weekday())
                empty = "from=" + monday.isoformat()
                pg.goto(PAGE.as_uri() + "#d=MADEUP&k=MADEUP")
                pg.wait_for_selector("[data-ev]")
                pg.wait_for_timeout(400)
                body = pg.locator("body")

                def look(where, root="body"):
                    e = pg.locator(root)
                    bad = e.evaluate(SCAN)
                    check(not bad, "%s, %s: long text shows: %s" % (name, where, bad[:3]))
                    check(e.evaluate(WIDE) <= 0, "%s, %s: runs off the screen" % (name, where))

                look("the week")
                if SHOTS:
                    SHOTS.mkdir(parents=True, exist_ok=True)
                    pg.screenshot(path=str(SHOTS / ("%s %s week.png" % (scheme, "normal" if busy else "empty"))))
                tapped = 0
                for sel in ("data-ev", "data-ad"):
                    for i in pg.evaluate("s => [...new Set([...document.querySelectorAll('#board [' + s + '], #allday [' + s + ']')].map(e => e.getAttribute(s)))]", sel):
                        pg.evaluate("([s, i]) => document.querySelector('[' + s + '=\"' + CSS.escape(i) + '\"]').click()", [sel, i])
                        look("details of " + i, "#sheet")
                        tapped += 1
                        if SHOTS and busy and i in ("e009:00", "e109:00", "e209:00"):
                            pg.wait_for_timeout(350)
                            pg.screenshot(path=str(SHOTS / ("%s details %s.png" % (scheme, i[1]))))
                        pg.evaluate("document.getElementById('backdrop').click()")
                check(tapped >= 7, "%s: only %d things could be tapped" % (name, tapped))
                for d in range(7):
                    pg.evaluate("d => document.querySelector('[data-day=\"' + d + '\"]').click()", d)
                    look("day %d" % d, "#sheet")
                    if SHOTS and busy and d == 1:
                        pg.wait_for_timeout(350)
                        pg.screenshot(path=str(SHOTS / ("%s day.png" % scheme)))
                    pg.evaluate("document.getElementById('backdrop').click()")
                check(not errs, "%s: the page logged %s" % (name, errs[:3]))
                ctx.close()
        b.close()


main()
if fails:
    print("FAILED: %d of %d checks" % (len(fails), checks))
    print("\n".join("- " + f for f in fails))
    sys.exit(1)
print("All %d checks passed." % checks)
