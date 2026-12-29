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
