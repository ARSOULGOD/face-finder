import test from "node:test";
import assert from "node:assert/strict";
import { statusLine, searchLine, clientId, deviceId, locationOf, distanceKm, nearby, alertText, shrinkSize, ago, statusPill, connection } from "../facefinder_web/static/logic.js";

test("fresh ack", () => assert.equal(statusLine(20_000, 8_000, 80, 60_000, true), "connected · last ack 12 s ago · round trip 80 ms"));
test("stale ack", () => assert.equal(statusLine(125_001, 0, 80, 60_000, true), "server not answering"));
test("disconnected", () => assert.equal(statusLine(1, 0, 80, 60_000, false), "disconnected, retrying"));
test("search line", () => {
  assert.equal(searchLine(null), "Waiting for the admin to start a search");
  assert.equal(searchLine({ id: 2, name: "Shivi" }), "Searching for Shivi");
});
test("client ids differ per page load", () => {
  assert.equal(clientId("alice", "0123456789abcdef", () => "ab12"), "alice-01234567-ab12");
  assert.notEqual(clientId("alice", "0123456789abcdef"), clientId("alice", "0123456789abcdef"));
});
test("device id is kept", () => {
  const s = new Map();
  const st = { getItem: k => s.get(k) ?? null, setItem: (k, v) => s.set(k, v) };
  assert.equal(deviceId(st), deviceId(st));
});
test("location", () => assert.deepEqual(locationOf({ coords: { latitude: 19.076, longitude: 72.8777, accuracy: 14.6 } }), { lat: 19.076, lon: 72.8777, acc: 15 }));

const MUMBAI = { lat: 19.076, lon: 72.8777 }, MUMBAI_5KM = { lat: 19.12, lon: 72.8777 }, GUWAHATI = { lat: 26.1445, lon: 91.7362 };
test("distance", () => {
  assert.ok(Math.abs(distanceKm({ lat: 19.076, lon: 72.8777 }, { lat: 18.5204, lon: 73.8567 }) - 120) < 5);
  assert.equal(distanceKm({ lat: 1, lon: 1 }, { lat: 1, lon: 1 }), 0);
});
test("nearby", () => assert.deepEqual(nearby([{ user: "m1", loc: MUMBAI }, { user: "m2", loc: MUMBAI_5KM }, { user: "a1", loc: GUWAHATI },
  { user: "x", loc: null }], "m1", 10), ["m1", "m2"]));
test("alert text", () => assert.deepEqual(alertText({ name: "Shivi", score: 0.714 }), { title: "FOUND Shivi", detail: "score 0.71" }));

test("big photos are shrunk before upload, small ones are sent as they are", () => {
  assert.equal(shrinkSize(4000, 3000, 3_000_000), null);                       // normal phone photo: untouched
  assert.deepEqual(shrinkSize(8160, 6120, 15_000_000), { w: 4096, h: 3072 });  // 50 MP: down to 4096 px
  assert.deepEqual(shrinkSize(3000, 4000, 12_000_000), { w: 3000, h: 4000 });  // over 8 MB: re-encoded, same size
});

test("ago reads like a person would say it", () => {
  assert.equal(ago(100_000, 88_000), "12 s ago");
  assert.equal(ago(1_000_000, 820_000), "3 min ago");
  assert.equal(ago(10_000_000, 2_800_000), "2 h ago");
  assert.equal(ago(5, null), "never");
});

test("each phone status has a label and a tone", () => {
  assert.deepEqual(statusPill("online"), { label: "Online", tone: "ok" });
  assert.deepEqual(statusPill("lost"), { label: "Lost", tone: "warn" });
  assert.deepEqual(statusPill("offline"), { label: "Offline", tone: "off" });
});

test("the phone's connection pill follows the same rule as its status line", () => {
  assert.deepEqual(connection(20_000, 8_000, 60_000, true), { label: "Connected", tone: "ok" });
  assert.deepEqual(connection(125_001, 0, 60_000, true), { label: "Not answering", tone: "warn" });
  assert.deepEqual(connection(1, 0, 60_000, false), { label: "Reconnecting", tone: "off" });
});
