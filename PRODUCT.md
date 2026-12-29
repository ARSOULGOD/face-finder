# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Admin:** runs FaceFinder from the laptop (or the public link). Starts a search for one person (a
  name and up to 5 photos), picks which phones take part, then watches phones, locations and alerts
  as they arrive. Usually the person running the demo, at a desk, with several tabs open.
- **Phone user ("User" in the site):** someone who has agreed to take part. Opens a link on their own
  iPhone or Android phone, logs in, taps Start, allows camera and location, and points the camera
  around. They see only the searched person's name and get a FOUND screen if their camera saw them.
  They are outdoors or moving, holding the phone in one hand.
- **Future customers:** open. The user wants to develop FaceFinder as a product after the college
  demo; who would buy or run it is not decided yet.

## Product Purpose

FaceFinder finds one chosen person using many phone cameras at once. Any phone's browser becomes a
camera; one server matches faces and alerts only the phone that saw the person, plus the admin.

It began as a college demo (a remote Delhi–Mumbai demo is planned) and may continue as a product.
Success today: in a live demo, the right phone and the admin get a FOUND alert for the chosen person,
and nobody else gets one.

## Positioning

- No app to install: a link in any phone browser turns it into a camera, so iPhones and Android
  phones both work.
- Matching happens on one server, not on the phones. Phones never receive the photos, only the name.
- The admin chooses exactly which phones search (all of them, or chosen ones, helped by "within N km
  of a phone"). Phones outside a search never learn it exists.
- Every alert says which phone saw the person, when, where, and how close the match was.

## Operating Context

- Phones stream frames and location over MQTT (through a Solace broker) to a Python server on the
  laptop. The site is reached through a Cloudflare tunnel; the link changes every run until a fixed
  domain is set up.
- Phones have weak or changing signal; a phone that drops is marked lost, then offline.
- The admin works on a laptop screen, often with the phones page and alerts open side by side.
- Designed for around 100 phones; one laptop can only match a few phones' video at a time, so searches
  go to nearby phones.

## Capabilities and Constraints

- Two roles, admin and phone user, enforced by the site and by the broker.
- Admin tabs: Search, Alerts, Phones, History, Users, Settings. Phone tabs: Camera, Help.
- One search at a time. Up to 5 photos per search; the best-matching photo wins.
- A face must match in 3 of its last 5 frames before an alert. The match threshold (0.50) was tuned
  on one wrong person only and needs re-tuning on real classmates.
- Every phone shares its location from Start; no location, no start.
- Frames are never stored. Searches, photos, alerts with snapshots and the location log live only in
  the laptop's database until the admin deletes them.
- The site is public through the tunnel, so logins are throttled.
- The Android app (Kotlin, on-device matching) is an older sibling in the same repo. It stays as it
  is and is not what this file describes.
- Open: who the product is for beyond the demo, hosting beyond one laptop, the fixed domain.

## Brand Commitments

- Name: **FaceFinder** (one word in the product; older docs write "Face Finder").
- Roles are labelled "Admin" and "User".
- The user's quality bar: the site must look deliberate and designed, "not vibe coded".
- Copy is plain and literal: short labels (Start, Search, Phones), no jargon for phone users.

## Evidence on Hand

- A working site with tests (Python, JS, and an end-to-end run with fake phones) and a working
  Android app.
- Measured match scores from the phone test: wrong person ≤ 0.27, right person ≈ 0.70 (one wrong
  person measured).
- Design mockups in `docs/mockups/`; decisions and their reasons in `decision.md`.
- Absent, do not invent: real users or customers, testimonials, pricing, accuracy benchmarks beyond
  the one phone test, any check on real phones since the redesign.

## Product Principles

1. **Consent comes first.** Only people who have agreed are ever on camera. Nothing in the product
   should make scanning strangers easier.
2. **Keep the least data, for the shortest time.** Frames are never stored; phones see only a name;
   the admin decides when records are deleted.
3. **Any phone, no install.** The browser link is the whole client; if it doesn't work on an iPhone,
   it doesn't work.
4. **Tell only who needs to know.** An alert goes to the phone that saw the person and to the admin,
   no one else.
5. **Grow past the demo without breaking it.** Choices should leave room for a real product, but the
   live demo has to work first.
