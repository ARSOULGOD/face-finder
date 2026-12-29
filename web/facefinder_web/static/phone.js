import { statusLine, searchLine, clientId, deviceId, locationOf, alertText, connection } from "/static/logic.js";

const $ = id => document.getElementById(id);
const video = $("video");
let settings = { frameMs: 500, hbMs: 60000, jpegQuality: 0.7 };
let search = null, position = null, client = null, audio = null, wakeLock = null;
let stream = null, watchId = null, timers = [];
let seq = 0, sentAt = new Map(), lastAck = 0, rtt = 0, sending = false, user = "", device = "";

function showError(text) { $("error").textContent = text; $("error").hidden = !text; }
function showSearch() { $("search").textContent = searchLine(search); }

function showConnection(c) { $("conn").textContent = c.label; $("conn").className = `pill ${c.tone}`; }

function stopAll(message) {
  timers.forEach(clearInterval); timers = [];
  if (client) { client.end(true); client = null; }
  if (stream) stream.getTracks().forEach(t => t.stop());
  if (watchId != null) navigator.geolocation.clearWatch(watchId);
  stream = watchId = position = null;
  sending = false;
  $("start").disabled = false;
  $("status").textContent = "";
  showConnection({ label: "Not started", tone: "off" });
  showError(message || "");
}

async function wake() {
  try { wakeLock = await navigator.wakeLock.request("screen"); } catch { /* not supported or refused */ }
}
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && client) wake(); });

function beep() {
  if (!audio) return;
  const o = audio.createOscillator();
  o.frequency.value = 880;
  o.connect(audio.destination);
  o.start(); o.stop(audio.currentTime + 0.3);
}

let hideTimer = null;
function hideFound() { clearTimeout(hideTimer); $("found").hidden = true; }
function showFound(m) {
  const t = alertText(m);
  $("foundTitle").textContent = t.title;
  $("foundDetail").textContent = t.detail;
  $("found").hidden = false;
  clearTimeout(hideTimer);
  hideTimer = setTimeout(hideFound, 5000);
  beep();
  navigator.vibrate?.([300, 100, 300]);
}
$("found").addEventListener("click", hideFound);

function onSearch(s) { search = s; showSearch(); }

function onMessage(topic, payload) {
  let m;
  try { m = JSON.parse(payload.toString()); } catch { return; }
  if (topic.startsWith("ff/ack/")) {
    lastAck = Date.now();
    if (m.seq != null && sentAt.has(m.seq)) { rtt = lastAck - sentAt.get(m.seq); sentAt.delete(m.seq); }
    if (m.settings) { settings = m.settings; schedule(); }
    onSearch(m.search ?? null);
  } else if (topic.startsWith("ff/search/")) {
    onSearch(m.search ?? null);
  } else if (topic.startsWith("ff/alert/")) {
    showFound(m);
  }
}

function heartbeat() {
  if (!client || !position) return;
  const n = ++seq;
  sentAt.set(n, Date.now());
  if (sentAt.size > 50) sentAt.delete(sentAt.keys().next().value);
  client.publish(`ff/hb/${user}`, JSON.stringify({ device, seq: n, t: Date.now(), loc: locationOf(position) }));
}

function sendFrame() {
  if (!client || !position || !search || sending) return;
  sending = true;
  const w = 640, h = Math.round(w * video.videoHeight / video.videoWidth) || 480;
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  canvas.getContext("2d").drawImage(video, 0, 0, w, h);
  canvas.toBlob(blob => {
    if (!blob) { sending = false; return; }
    const r = new FileReader();
    r.onload = () => {
      const n = ++seq;
      client?.publish(`ff/frames/${user}`, JSON.stringify({
        device, search: search.id, seq: n, t: Date.now(),
        jpeg: r.result.split(",")[1], loc: locationOf(position),
      }), () => { sending = false; });
      if (!client) sending = false;
    };
    r.readAsDataURL(blob);
  }, "image/jpeg", settings.jpegQuality);
}

function schedule() {
  timers.forEach(clearInterval);
  timers = [setInterval(heartbeat, settings.hbMs), setInterval(sendFrame, settings.frameMs),
            setInterval(() => {
              const now = Date.now(), up = !!client?.connected;
              $("status").textContent = statusLine(now, lastAck, rtt, settings.hbMs, up);
              showConnection(connection(now, lastAck, settings.hbMs, up));
            }, 1000)];
}

function connect(me) {
  const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/mqtt`;
  client = mqtt.connect(url, {
    username: me.username, password: me.brokerPassword, clientId: clientId(user, device),
    clean: true, keepalive: 30, reconnectPeriod: 2000, protocolVersion: 4,
    will: { topic: `ff/status/${user}`, payload: JSON.stringify({ device, online: false }), qos: 0, retain: false },
  });
  lastAck = Date.now();
  client.on("connect", () => {
    client.subscribe([`ff/ack/${user}`, `ff/search/${user}`, `ff/alert/${user}`]);
    heartbeat();
  });
  client.on("message", onMessage);
  schedule();
}

$("start").addEventListener("click", async () => {
  $("start").disabled = true;
  showError("");
  try {
    audio ??= new (window.AudioContext || window.webkitAudioContext)();
    audio.resume();
  } catch { /* no sound, carry on */ }
  wake();
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
  } catch (e) { return stopAll(e.message || String(e)); }
  video.srcObject = stream;
  try {
    position = await new Promise((ok, no) => {
      watchId = navigator.geolocation.watchPosition(p => {
        const first = !position;
        position = p;
        if (first) ok(p);
      }, err => {
        if (err.code !== 1) return;  // only a refusal stops us; otherwise keep the last position
        if (position) stopAll("Turn on location to start");  // location stopped later
        else no(err);
      }, { enableHighAccuracy: true });
    });
  } catch { return stopAll("Turn on location to start"); }
  let me;
  try {
    const r = await fetch("/api/me");
    if (r.status === 401) { location.href = "/login"; return stopAll(); }
    if (!r.ok) throw new Error(r.status);
    me = await r.json();
  } catch { return stopAll("Couldn't reach the server. Try again."); }
  user = me.username; device = deviceId(localStorage);
  connect(me);
});

$("logout").addEventListener("click", e => {
  e.preventDefault();
  let submitted = false;
  const done = () => { if (!submitted) { submitted = true; $("logout").form.submit(); } };
  // offline: a queued publish would wait for a reconnect; the will already says offline
  if (!client || !client.connected) return done();
  setTimeout(done, 1000);
  client.publish(`ff/status/${user}`, JSON.stringify({ device, online: false }), () => client.end(false, {}, done));
});
