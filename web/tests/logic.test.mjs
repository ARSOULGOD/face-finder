import test from "node:test";
import assert from "node:assert/strict";
import { statusLine, searchLine, clientId, deviceId, locationOf } from "../facefinder_web/static/logic.js";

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
