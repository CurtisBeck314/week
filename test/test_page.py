#!/usr/bin/env python3
"""Checks the week page with made-up data. Run it before every push:

    python3 test/test_page.py            (add a folder name to save screenshots there)

It fails if a long web address shows anywhere on the page, if a tap would go to the wrong
address, if the page logs an error, or if anything runs off a phone screen. It also swipes
through the week in order, taps next to a small block, and leaves notes.
Needs Python's playwright with Chromium.

PUBLIC REPOSITORY: everything in this file is invented. Never add a real event title, name,
place, key, ID or link.
"""
import base64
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
        ev(4, "Sample tiny", "12:00", "12:10"),
        ev(4, "Sample big", "12:10", "15:00"),
        ev(1, "Sample repeat", "17:00", "18:00", id="same"),   # one series: both days share an id
        ev(3, "Sample repeat", "12:00", "13:00", id="same"),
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
        "settings": dict({"Title": "Sample term " + LONG}, **SETTINGS),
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

SETTINGS = {}
fails, checks = [], 0


def check(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def swipes_and_notes(b):
    """Going through the week in order, small blocks, and notes left on things."""
    ctx = b.new_context(viewport={"width": 402, "height": 720}, device_scale_factor=2, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    errs, sent, online = [], [], [True]
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def answer(r):
        if r.request.method == "POST":
            if not online[0]:
                return r.abort()
            sent.append(json.loads(r.request.post_data))
            body = {"ok": True, "id": "madeup"}
        else:
            body = feed(r.request.url)
        r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(body))

    pg.route("https://script.google.com/**", answer)
    pg.goto(PAGE.as_uri() + "#d=MADEUP&k=MADEUP")
    pg.wait_for_selector("[data-ev]")
    pg.wait_for_timeout(500)
    keys = "() => [...document.querySelectorAll('#board [data-key]')].map(e => e.dataset.key)"
    here = lambda: pg.evaluate("() => (document.querySelector('#board .sel') || {dataset: {}}).dataset.key || ''")
    head = lambda: pg.locator("#card .h").inner_text()
    shown = lambda: pg.evaluate("() => document.getElementById('sheet').classList.contains('on')")
    week = lambda: pg.locator("#range").inner_text()
    open_ = lambda k: pg.evaluate("k => [...document.querySelectorAll('#board [data-key]')].find(e => e.dataset.key === k).click()", k)
    title = lambda t: pg.evaluate("t => [...document.querySelectorAll('#board [data-key]')].find(e => e.textContent.includes(t)).dataset.key", t)
    shut = lambda: pg.evaluate("document.getElementById('backdrop').click()")

    def drag(x0, y0, x1, y1):
        cdp = ctx.new_cdp_session(pg)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0}]})
        for i in range(1, 7):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + (x1 - x0) * i / 6, "y": y0 + (y1 - y0) * i / 6}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        pg.wait_for_timeout(350)

    # every block once, in time order, then on into the next week and back
    every, first = pg.evaluate(keys), title("Sample errand")
    open_(first)
    seen, start = [here()], week()
    while len(seen) < 60:
        pg.click("#shNext")
        pg.wait_for_timeout(60)
        if week() != start:
            break
        seen.append(here())
    check(sorted(seen) == sorted(every), "the arrows showed %d of %d things" % (len(set(seen)), len(set(every))))
    days = [int(k.rsplit("|", 1)[1]) if not k.endswith("all") else 5 for k in seen]
    check(days == sorted(days), "the arrows go out of order: %s" % days)
    check(week() != start and shown() and here(), "after the last thing it should open the next week's first")
    pg.click("#shPrev")
    pg.wait_for_timeout(200)
    check(week() == start and here() == seen[-1], "back from the next week should land on this week's last thing")

    # the same with a finger, and with the keyboard
    open_(seen[1])
    pg.wait_for_timeout(350)
    drag(330, 560, 90, 566)
    check(here() == seen[2], "a swipe left should go to the next thing")
    drag(90, 560, 330, 566)
    check(here() == seen[1], "a swipe right should go back one")
    pg.keyboard.press("ArrowRight")
    check(here() == seen[2], "the right arrow key should go to the next thing")
    pg.wait_for_timeout(350)
    box = pg.locator("#sheet").bounding_box()
    drag(200, box["y"] + 12, 204, box["y"] + 190)
    check(not shown() and not here(), "pulling the sheet down should close it")

    # whole days, and Back
    pg.evaluate("document.querySelector('[data-day=\"6\"]').click()")
    pg.click("#shNext")
    pg.wait_for_timeout(200)
    check(week() != start and "Monday" in head(), "the day after Sunday should be the next Monday, not %r" % head())
    pg.click("#shPrev")
    pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('[data-day=\"1\"]').click()")
    pg.locator("#card .row[data-key]").first.click()
    pg.click("#shNext")
    pg.click("#sheetBack")
    check("Tuesday" in head(), "Back should go to the day it was opened from")
    shut()

    # two days of one series open their own day
    for k in [k for k in every if k.startswith("same|")]:
        open_(k)
        check(here() == k, "a repeating event opened the wrong day")
        shut()

    # small blocks
    pg.wait_for_timeout(350)
    q = pg.evaluate("k => { const r = [...document.querySelectorAll('#board [data-key]')].find(e => e.dataset.key === k).getBoundingClientRect(); return [r.left + r.width / 2, r.top, r.bottom]; }", title("Sample tiny"))
    pg.touchscreen.tap(q[0], q[2] + 6)
    pg.wait_for_timeout(100)
    check(head() == "Sample tiny", "a tap just under a small block opened %r" % head())
    shut()
    pg.wait_for_timeout(350)
    pg.touchscreen.tap(q[0], q[2] + 40)
    pg.wait_for_timeout(100)
    check(head() == "Sample big", "a tap in the middle of a big block opened %r" % head())
    shut()

    # notes: written, sent as a picture, shown on the week, kept when offline
    look = lambda: pg.evaluate("t => { const e = [...document.querySelectorAll('#board [data-key]')].find(e => e.textContent.includes(t)); return [e.textContent.includes('\u270e'), e.classList.contains('off')]; }", "Sample big")
    open_(title("Sample big"))
    pg.click("#shNote")
    pg.click("#nbS")
    check(not sent, "an empty note should not be sent")
    pg.fill("#nbT", "Can this move to later? " + "word " * 40)
    shut()
    open_(title("Sample big"))
    pg.click("#shNote")
    check(pg.input_value("#nbT").startswith("Can this move"), "a note closed by accident should still be there")
    if SHOTS:
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(SHOTS / "note being written.png"))
    pg.click("#nbS")
    pg.wait_for_timeout(300)
    check(len(sent) == 1 and sent[0]["a"] == "snap" and sent[0]["mime"] == "image/jpeg" and re.fullmatch(r"Snap [\d-]{10} \d\d\.\d\d\.\d\d note", sent[0]["name"]),
          "a note should go out once, the way a picture does")
    pic = base64.b64decode(sent[0]["b64"]) if sent else b""
    check(pic[:3] == b"\xff\xd8\xff" and len(pic) > 5000, "the note's picture is empty")
    if SHOTS:
        (SHOTS / "note as sent.jpg").write_bytes(pic)
        pg.screenshot(path=str(SHOTS / "note saved.png"))
    check("Can this move to later?" in pg.locator("#card").inner_text() and "Sent." in pg.locator("#card").inner_text(), "the note should show on the thing it's about")
    check(look() == [True, False], "a note should show a pencil on the week")
    online[0] = False
    pg.click("#shNote")
    pg.click("#nbX")
    pg.wait_for_timeout(300)
    check(look() == [True, True], "'Take it off' should cross it out")
    check(len(sent) == 1 and "Not sent yet" in pg.locator("#card").inner_text(), "a note written offline should say so")
    shut()
    if SHOTS:
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(SHOTS / "week with notes.png"))
    online[0] = True
    SETTINGS["Notes read through"] = (dt.datetime.now().astimezone() + dt.timedelta(minutes=1)).isoformat()
    pg.reload()
    pg.wait_for_selector("[data-ev]")
    pg.wait_for_timeout(600)
    check(len(sent) == 2, "a note written offline should go out by itself later")
    check(look() == [False, False], "notes Claude has read should stop showing on the week")
    open_(title("Sample big"))
    check("Claude has read it" in pg.locator("#card").inner_text(), "a read note should say so")
    check(pg.locator("#sheet").evaluate(WIDE) <= 0, "the sheet runs off the screen")
    SETTINGS.clear()
    check(not errs, "swipes and notes: the page logged %s" % errs[:3])
    ctx.close()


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
        swipes_and_notes(b)
        b.close()


main()
if fails:
    print("FAILED: %d of %d checks" % (len(fails), checks))
    print("\n".join("- " + f for f in fails))
    sys.exit(1)
print("All %d checks passed." % checks)
