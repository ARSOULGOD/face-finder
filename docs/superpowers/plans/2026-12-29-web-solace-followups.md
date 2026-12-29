# Web + Solace build: rulings and follow-ups

Collected from the build ledger on 2026-12-29 (the ledger itself is git-ignored scratch). Rulings are calls made on the user's behalf while they were in a meeting; deferred minors are review findings left for later.

## Rulings

- User is in a meeting and delegated all decisions (2026-12-29). Rulings below are made on their behalf; decision.md gets the user-visible ones.
- Ruling R1: LoginThrottle's default clock is its own ms clock in users.py, not engine.now_ms — T3 precedes T4 — cost if wrong: none (same behaviour).
- Ruling R2: GET /api/search "faces" are `/api/searches/{id}/photos/{i}?kind=face` — reuses the history photo route — cost if wrong: a URL rename.
- Ruling R3: steps needing real phones, a classmate or a domain (T6 S7, T9 S6, T10 S5, T11 S1–2, T12) are replaced by the closest laptop-only check (a Python MQTT client acting as a phone through the website, the built-in browser for pages) and listed as pending for the user; T12 waits for a domain — cost if wrong: iPhone/Android-specific problems surface later.
- Ruling R4: server binds 127.0.0.1 by default; `--host` exists for development only and run.sh never passes another host — cost if wrong: none.
- Task 1: Ruling R5: broker stays at 100 connections (brief's fallback) — 1,000 needs 5.51 GiB and Docker Desktop has 4.22 GiB; changing Docker Desktop's memory is the user's setting, not mine — cost if wrong: about 97 phones max until the user raises Docker memory to ≥6 GiB and recreates the container with 1000
- Task 3: Ruling: username rule is the whole string — use fullmatch; plan's regex text is kept, only the matching mode changes — cost if wrong: none
- Task 6: Ruling R6: JS test command is `node --test tests/*.test.mjs` (Node 24 rejects a bare directory) — plan/CLAUDE.md say `node --test tests/`; README and CLAUDE.md get the working command in Task 11 — cost if wrong: none
- Task 6: Ruling R7: phone page already subscribes ff/alert with banner + beep (Task 10's scope, built early); accepted — Task 10 adds alertText/vibrate and tests on top — cost if wrong: Task 10 reviewer sees less new code
- Ruling R8: to meet the deadline, Task 7 runs in parallel with Task 6's fix round (disjoint files: facemath/matcher/tests data vs phone.js/app.py/test_proxy.py); each commits only its own paths with `git commit -- <paths>` — cost if wrong: an index race, caught by checking each commit's stat
- Ruling R9: Task 10 (phone alerts) is folded into Task 9's dispatch, and Task 11's README runs alongside Task 9 (disjoint files); Task 12 waits for the user's domain — cost if wrong: larger Task 9 review
- Ruling R10: Task 8 starts now while Task 6/7 re-reviews run (deadline); Task 8 files (engine.py, tracker.py, __main__.py, tests) are disjoint from any likely Task 6/7 fix — cost if wrong: a later fix round touching __main__.py would need a rebase-free follow-up commit
- Task 11: Ruling R11: Task 11's docs are reviewed in the final whole-branch review (deadline), which must check README wording against the landed admin page — cost if wrong: a doc mismatch caught late
- Task 8: Ruling R12: fix round 1 is routed to the Task 9+10 implementer, which has uncommitted edits in engine.py — two writers on one file would mix commits — as its own separate commit — cost if wrong: none
- Final: Ruling R13: re-graded by effect on a demo user — ticker dying silently (M1), any geolocation error stopping a streaming phone (M2), Start stuck if AudioContext throws (M3), frames never resuming (M4), bogus tunnel link (M10), heartbeat unit mismatch (M9), admin picker closing every 5 s, docs (M12 + README lines for M6/M8), and the unverified client-ID takeover (server knocked off by a phone using id ff-server) enter the single fix wave with Important 1 — cost if wrong: a slightly larger fix wave
- Final: parked — first location fix never settles after a non-denial geolocation error (Start stays disabled, no message) — Ruling: real and small, but the process allows one fix wave; watch for it in the real-phone test (reload fixes it), fix right after — cost if wrong: a stuck Start on a phone indoors until reloaded

## Pending for the user

- Task 6: pending for user: real-phone check (iPhone + Android, camera/location permissions, one on mobile data) — R3
- Task 11: pending for user: Step 1 live test with a classmate, Step 2 threshold re-tune
- Task 12: pending for user (needs a domain on Cloudflare)

## Deferred minors

- Final: minor (deferred): broker_admin _acl_profile only creates missing ACL entries; drifted/removed exceptions not repaired
- Final: minor (deferred): broker_admin _send r.json() on non-JSON error body raises JSONDecodeError instead of RuntimeError
- Final: minor (deferred): broker.sh passes admin password via docker --env / curl -u (visible in ps/docker inspect)
- Final: minor (deferred): broker.sh uses `from facefinder_web.config import *`
- Final: minor (deferred): tests/conftest users fixture lacks try/finally cleanup on partial creation
- Final: minor (deferred): negative ACL tests use fixed sleep(1) waits
- Task 2: minor (deferred): phones.py blank-record dict literal repeated (phones.py:187,202)
- Task 2: minor (deferred): PhoneRegistry.frame lets lastFrameSeq move backwards on out-of-order frames
- Task 3: minor (deferred): LoginThrottle not thread-safe; unbounded memory; failures during a block extend it
- Task 3: minor (deferred): Database leaves a pre-existing file's mode alone; no close()
- Task 3: minor (deferred): no schema-level guard for one running search (start_search guards it)
- Task 3: minor (deferred): UserStore.remove leaves the name in search_phones (carry to Task 8/9: removing a phone user should drop it from the running search)
- Task 3: minor (deferred): hash_password raises UnicodeEncodeError on lone surrogates (carry to Task 5: login handler must not 500)
- Task 4: minor (deferred): engine runs phone_users() SQLite query per message incl. frames (carry to Task 8: consider caching)
- Task 4: minor (deferred): late last-will from a closed tab marks phone offline until next heartbeat; PhoneRegistry.frame doesn't clear offline
- Task 4: minor (deferred): tick() log line and _stats accounting untested
- Task 4: minor (deferred): test_bus.py cramped one-liners / holder dict
- Task 4: minor (deferred): first tick() always publishes ff/admin/phones
- Task 5: minor (deferred): unencodable-password test monkeypatches store.check; comment overstates reachability
- Task 5: minor (deferred): no app-level test that throttle blocks only the target name / success resets
- Task 5: minor (deferred): current_user raises HTTPException(303) with JSON body instead of RedirectResponse
- Task 5: minor (deferred): manage create-user doesn't create broker account until server start (document in README)
- Task 5: minor (deferred): a blocked real username skips scrypt, so it answers faster than an unknown name (small existence side channel)
- Task 5: minor (deferred): attacker can lock out a known username with 5 failures per 5 min (inherent to per-username throttling)
- Task 6: minor (deferred): run.sh link grep can match https://api.trycloudflare.com
- Task 6: minor (deferred): __main__ 5 s ticker thread has no try/except — one tick() exception stops offline detection
- Task 6: minor (deferred): phone.js schedule() restarts all timers on every ack
- Task 6: minor (deferred): phone.js FileReader error never resets `sending` — frames stop permanently
- Task 6: minor (deferred): frames can be sent blank before video has data (check readyState)
- Task 6: minor (deferred): stale data/public_url.txt after `local`
- Task 6: minor (deferred): stopAll leaves video.srcObject/search; new AudioContext per Start never closed
- Task 6: minor (deferred): JS tests skip locationOf with accuracy null
- Task 6: minor (deferred): proxy relay tasks not cancelled if the handler itself is cancelled
- Task 7: minor (deferred): broker tests share fixed t-* usernames, so two concurrent suite runs collide (seen during parallel tasks)
- Task 7: minor (deferred): annotate label background lost when face box starts left of the image (negative x)
- Task 7: minor (deferred): crop width int(right)-int(left) vs Kotlin (right-left).toInt(); scaled_size round-half-even vs roundToInt
- Task 7: minor (deferred): FaceHit.box holds np.float32 (not JSON-serialisable)
- Task 7: minor (deferred): annotate test only checks JPEG magic; no multi-face / downscale fixture
- Task 6: minor (deferred): the app.py gather fix itself has no test that fails without it; close test accepts CLOSING
- Task 8: minor (deferred): _phone_set cache tuple written without the lock from several threads
- Task 8: minor (deferred): no test for Engine.start()/_work, tracker reset on stop/set_phones, or the discarded mid-match branch
- Task 8: minor (deferred): start() can be called twice (two workers)
- Task 8: minor (deferred): search_for under lock may refresh phone_users from SQLite (≤1/s)
- Task 8: minor (deferred): stale/out-of-scope dropped frames are not counted or logged
- Task 9: minor (deferred): commits carry the implementer model's trailer (Claude Sonnet 5.5) instead of CLAUDE.md's Opus 5.5 line — accurate attribution, left as is
- Task 10: minor (deferred): alertText has no guard for missing name/score; beep has no gain envelope; banner timer untested
- Task 8: minor (deferred): _record now refreshes phone_users under the engine lock (≤1/s)
- Task 9: minor (deferred): upload cap only limits memory (Starlette spools the body first)
- Task 9: minor (deferred): {"username": null} becomes "none"; non-dict JSON gives 422 not 400 {"error"}
- Task 9: minor (deferred): admin picker rebuilt every 5 s closes an open dropdown
- Task 9: minor (deferred): start-search note shown in red error style
- Task 9: minor (deferred): /api/searches/{sid}/alerts loads every search to find a name
- Task 9: minor (deferred): remove user deletes from DB before broker.delete_user (failure leaves broker access + 500)
- Task 9: minor (deferred): live alert can duplicate one fetched by loadAlerts at page load
- Final: minor (deferred): starlette TestClient deprecation warning (needs httpx2 package; not installed)
- Final: minor (deferred): mqtt.js queues QoS-0 while offline (stale heartbeats flush after reconnect) — queueQoSZero:false changes publish-callback behaviour, left for after the phone test
- Final: minor (deferred): website/broker drift if SEMP fails on add/remove; sync_broker never prunes
- Final: minor (deferred): settings are in memory only (reset to defaults on restart) — README sentence added in fix wave
- Final: minor (deferred): JPEG declared dimensions not checked before decode (logged-in users only)
