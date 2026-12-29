// Pure helpers for the phone page (tested with node --test).
export function statusLine(nowMs, lastAckMs, rttMs, hbMs, connected) {
  if (!connected) return "disconnected, retrying";
  const age = nowMs - lastAckMs;
  if (age > 2 * hbMs + 5000) return "server not answering";
  return `connected · last ack ${Math.round(age / 1000)} s ago · round trip ${rttMs} ms`;
}

export function searchLine(search) {
  return search ? `Searching for ${search.name}` : "Waiting for the admin to start a search";
}

// A new id per page load, so two tabs of one phone don't kick each other off the broker.
export function clientId(user, device, rand = () => Math.random().toString(36).slice(2, 6)) {
  return `${user}-${device.slice(0, 8)}-${rand()}`;
}

export function deviceId(storage) {
  let id = storage.getItem("ff-device");
  if (!id) {
    id = crypto.randomUUID();
    storage.setItem("ff-device", id);
  }
  return id;
}

export function locationOf(position) {
  const c = position.coords;
  return { lat: c.latitude, lon: c.longitude, acc: c.accuracy == null ? null : Math.round(c.accuracy) };
}

export function distanceKm(a, b) {
  const rad = d => d * Math.PI / 180;
  const h = Math.sin(rad(b.lat - a.lat) / 2) ** 2 +
    Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(h)));
}

// Users whose last location is within km of the centre user's (the centre included).
export function nearby(phones, centerUser, km) {
  const c = phones.find(p => p.user === centerUser)?.loc;
  if (!c) return [];
  return phones.filter(p => p.loc && distanceKm(c, p.loc) <= km).map(p => p.user);
}

export function alertText({ name, score }) {
  return { title: `FOUND ${name}`, detail: `score ${Number(score).toFixed(2)}` };
}

// Size to re-encode a photo to before upload, or null to send it as it is. The server keeps 4096 px
// and refuses photos over 10 MB, so big phone photos are shrunk in the browser first.
export function shrinkSize(width, height, bytes, maxSide = 4096, maxBytes = 8_000_000) {
  const scale = Math.min(1, maxSide / Math.max(width, height));
  if (scale === 1 && bytes <= maxBytes) return null;
  return { w: Math.round(width * scale), h: Math.round(height * scale) };
}

// "12 s ago", "3 min ago", "2 h ago", or "never" when there is no time.
export function ago(nowMs, t) {
  if (t == null) return "never";
  const s = Math.max(0, Math.round((nowMs - t) / 1000));
  if (s < 60) return `${s} s ago`;
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  return `${Math.floor(s / 3600)} h ago`;
}

const STATUS = { online: ["Online", "ok"], lost: ["Lost", "warn"], offline: ["Offline", "off"] };
export function statusPill(status) {
  const [label, tone] = STATUS[status] || STATUS.offline;
  return { label, tone };
}

// The phone's connection pill: the same thresholds as statusLine.
export function connection(nowMs, lastAckMs, hbMs, connected) {
  if (!connected) return { label: "Reconnecting", tone: "off" };
  if (nowMs - lastAckMs > 2 * hbMs + 5000) return { label: "Not answering", tone: "warn" };
  return { label: "Connected", tone: "ok" };
}
