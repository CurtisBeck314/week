# week

> **PUBLIC REPOSITORY.** Anyone on the internet can read every file here.
> Never commit personal data: no schedules, event titles, names, places, course names,
> notes, keys, deployment IDs, or links that contain a key. The page holds no data of its own.

A one-screen, always-current view of a week, built to open from an iPhone Action button.

## How it works

- `index.html` is the whole app: one static page, no build step, no libraries.
- On load it reads two values from the URL fragment (`#d=...&k=...`): which private data feed
  to ask, and the key that feed requires. It keeps them in the browser's own storage and
  removes them from the address bar. Fragments are never sent to GitHub or anyone else.
- It asks that private feed for the week and draws it: timed blocks, all-day chips, small
  markers, and a detail sheet for anything tapped.
- With something open, the arrows at the bottom, a sideways swipe or the arrow keys go to the
  next thing in time order, on into the next week. From a whole day they go day by day.
- A tap within a few pixels of a small block counts as a tap on it.
- The **Picture** button sends a photo to the same private feed, which files it.
- **Note** leaves a note on anything that's open, and **Take it off** crosses it out. Notes stay
  in the browser's own storage and go to the private feed as a small picture of the words, the
  same way a photo does. The page never changes the calendar itself. Notes up to the time in the
  feed's `Notes read through` setting stop showing on the week.
- Without the fragment the page shows only "Open this page from your Action button."

The feed, its key and everything it returns live in the owner's private accounts, not here.

## Changing it

The owner's private notes describe how to change what the page shows and how to edit this
file safely. Code changes here: edit `index.html`, run the test, commit, push.

    python3 test/test_page.py

The test draws the page at phone size with made-up data and fails if a long web address shows
anywhere, a tap would go to the wrong address, the page logs an error, or anything runs off the
screen. It also swipes through the week in order and leaves notes. Don't push while it fails.

**Web addresses.** All text from the feed goes on the page through `linkify` (tappable) or
`shortLinks` (not tappable). Known sites show a plain name ("Open in Uber"), any other long
address shows as "Open <site>". To name another site, add one line to `SITES` and one to the
test's `NAMES`.

GitHub Pages republishes within a minute or two.
