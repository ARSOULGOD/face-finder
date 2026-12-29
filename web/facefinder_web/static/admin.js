import { clientId, nearby, shrinkSize } from "/static/logic.js";

const $ = id => document.getElementById(id);

function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  Object.assign(e, props || {});
  e.append(...kids.filter(k => k != null));
  return e;
}
const btn = (text, onclick) => h("button", { type: "button", textContent: text, onclick });

async function api(method, url, body) {
  const opt = { method };
  if (body instanceof FormData) opt.body = body;
  else if (body !== undefined) { opt.body = JSON.stringify(body); opt.headers = { "Content-Type": "application/json" }; }
  const r = await fetch(url, opt);
  if (r.status === 401) { location.href = "/login"; throw new Error("logged out"); }
  const data = r.status === 204 || !(r.headers.get("content-type") || "").includes("json") ? null : await r.json();
  if (!r.ok) throw new Error(data?.error || `Error ${r.status}`);
  return data;
}
function say(id, text) { $(id).textContent = text || ""; $(id).hidden = !text; }
async function guarded(msgId, fn) {
  say(msgId, "");
  try { await fn(); } catch (e) { say(msgId, e.message); }
}

const time = t => t ? new Date(t).toLocaleString() : "";
const place = l => l ? `${l.lat.toFixed(5)}, ${l.lon.toFixed(5)}${l.acc == null ? "" : ` (±${l.acc} m)`}` : "no location";
const snap = a => h("a", { href: a.image, target: "_blank" }, h("img", { src: a.image, className: "snap", alt: "snapshot" }));
const alertRow = a => h("tr", {}, h("td", {}, snap(a)), h("td", { textContent: a.user }), h("td", { textContent: a.device.slice(0, 8) }),
  h("td", { textContent: `frame ${a.frameSeq}` }), h("td", { textContent: time(a.t) }),
  h("td", { textContent: `score ${a.score.toFixed(2)}` }), h("td", { textContent: place(a.loc) }));

let phones = [], running = null, ticked = new Set();

// ---- link
async function loadLink() {
  const { url } = await api("GET", "/api/link");
  if (!url) return;
  $("url").textContent = url;
  $("copy").hidden = false;
  $("copy").onclick = () => navigator.clipboard.writeText(url);
  $("qr").src = "/api/link/qr.svg";
  $("qr").hidden = false;
}

// ---- search
let pickerKey = "";
// rebuild only when the phone list or the ticks changed (force); otherwise just refresh the text,
// so an open dropdown and tick-box clicks survive the 5 s refresh
function renderPicker(force) {
  const lastAt = p => p.lastHb ? `${Math.round((Date.now() - p.lastHb) / 1000)} s ago` : "never";
  const key = phones.map(p => p.user).join("\n");
  if (!force && key === pickerKey) {
    [...$("picker").rows].forEach((row, i) => {
      const p = phones[i];
      row.className = p.status === "online" ? "" : "offline";
      [p.user, p.status, place(p.loc), lastAt(p)].forEach((t, j) => { row.cells[j + 1].textContent = t; });
    });
    return;
  }
  pickerKey = key;
  $("picker").replaceChildren(...phones.map(p => h("tr", { className: p.status === "online" ? "" : "offline" },
    h("td", {}, h("input", { type: "checkbox", checked: ticked.has(p.user), onchange: e => {
      e.target.checked ? ticked.add(p.user) : ticked.delete(p.user);
      document.querySelector('input[name=scope][value=some]').checked = true;
    } })),
    h("td", { textContent: p.user }), h("td", { textContent: p.status }),
    h("td", { textContent: place(p.loc) }), h("td", { textContent: lastAt(p) }))));
  const keep = $("centre").value;
  $("centre").replaceChildren(...phones.map(p => h("option", { value: p.user, textContent: p.user })));
  if (keep) $("centre").value = keep;
}

function chosen() {
  return document.querySelector("input[name=scope]:checked").value === "all" ? "all" : [...ticked];
}

function renderSearch() {
  $("running").hidden = !running;
  $("starter").hidden = !!running;
  $("start").hidden = !!running;
  $("change").hidden = $("stop").hidden = !running;
  if (running) {
    $("runName").textContent = running.name;
    $("faces").replaceChildren(...running.faces.map(u => h("img", { src: u, className: "thumb", alt: "face" })));
    ticked = new Set(running.phones || []);
    document.querySelector(`input[name=scope][value=${running.phones ? "some" : "all"}]`).checked = true;
  }
  renderPicker(true);
}

async function loadSearch() {
  running = await api("GET", "/api/search");
  renderSearch();
  await loadAlerts();
}

$("near").onclick = () => {
  ticked = new Set(nearby(phones, $("centre").value, Number($("km").value) || 0));
  document.querySelector("input[name=scope][value=some]").checked = true;
  renderPicker(true);
};

// Big phone photos are shrunk to JPEG here (the browser applies the photo's rotation flag first).
// Anything the browser can't open, or doesn't need shrinking, goes up unchanged for the server to judge.
async function uploadable(file) {
  let bmp;
  try { bmp = await createImageBitmap(file); } catch { return file; }
  const size = shrinkSize(bmp.width, bmp.height, file.size);
  if (!size) { bmp.close(); return file; }
  const canvas = document.createElement("canvas");
  canvas.width = size.w; canvas.height = size.h;
  canvas.getContext("2d").drawImage(bmp, 0, 0, size.w, size.h);
  bmp.close();
  return await new Promise(ok => canvas.toBlob(b => ok(b || file), "image/jpeg", 0.92));
}

$("start").onclick = () => guarded("searchMsg", async () => {
  const fd = new FormData();
  fd.append("name", $("name").value);
  for (const f of $("photos").files) fd.append("photos", await uploadable(f), f.name);
  const c = chosen();
  fd.append("phones", c === "all" ? "all" : JSON.stringify(c));
  const r = await api("POST", "/api/search", fd);
  if (r.note) say("searchMsg", r.note);
  await loadSearch();
  await loadHistory();
});
$("change").onclick = () => guarded("searchMsg", async () => {
  const c = chosen();
  await api("PUT", "/api/search/phones", { phones: c === "all" ? null : c });
  await loadSearch();
});
$("stop").onclick = () => guarded("searchMsg", async () => {
  await api("DELETE", "/api/search");
  await loadSearch();
  await loadHistory();
});

// ---- alerts
async function loadAlerts() {
  const list = running ? await api("GET", `/api/searches/${running.id}/alerts`) : [];
  $("alerts").replaceChildren(...list.map(alertRow));
  $("noAlerts").hidden = list.length > 0;
}

// ---- phones
function renderPhones() {
  $("phones").replaceChildren(h("tr", {}, ...["User", "Status", "Last heartbeat", "Last frame", "Location", ""].map(t => h("th", { textContent: t }))),
    ...phones.map(p => h("tr", {},
      h("td", { textContent: p.user }), h("td", { textContent: p.status }),
      h("td", { textContent: p.lastHb ? `${Math.round((Date.now() - p.lastHb) / 1000)} s ago` : "never" }),
      h("td", { textContent: p.lastFrameSeq ?? "" }), h("td", { textContent: place(p.loc) }),
      h("td", {}, btn("Locations", () => showLocations(p.user)),
        btn("Clear location log", () => guarded("setMsg", async () => {
          await api("DELETE", `/api/phones/${p.user}/locations`); $("locs").replaceChildren();
        }))))));
  renderPicker();
}
async function showLocations(user) {
  const rows = await api("GET", `/api/phones/${user}/locations`);
  $("locs").replaceChildren(h("h3", { textContent: `Locations: ${user}` }),
    h("table", {}, ...rows.map(r => h("tr", {}, h("td", { textContent: time(r.t) }), h("td", { textContent: place(r) })))));
}
async function loadPhones() { phones = await api("GET", "/api/phones"); renderPhones(); }

// ---- history
async function loadHistory() {
  const list = await api("GET", "/api/searches");
  $("history").replaceChildren(...list.map(s => {
    const alertsBox = h("div");
    return h("div", {},
      h("h3", { textContent: s.name }),
      h("p", { textContent: `by ${s.startedBy}, ${time(s.startedAt)} to ${s.stoppedAt ? time(s.stoppedAt) : "running"}; ` +
        `${s.phones ? s.phones.join(", ") : "all phones"}; ${s.alertCount} alerts` }),
      ...Array.from({ length: s.photoCount }, (_, i) => h("img", { src: `/api/searches/${s.id}/photos/${i}?kind=photo`, className: "thumb", alt: "photo" })),
      h("p", {}, btn("Show alerts", async () => {
        const a = await api("GET", `/api/searches/${s.id}/alerts`);
        alertsBox.replaceChildren(h("table", {}, ...a.map(alertRow)));
      }), btn("Delete search", () => guarded("searchMsg", async () => {
        if (!confirm(`Delete the search for ${s.name}, with its photos and alerts?`)) return;
        await api("DELETE", `/api/searches/${s.id}`);
        await loadSearch(); await loadHistory();
      }))), alertsBox);
  }));
}

// ---- users
async function loadUsers() {
  const list = await api("GET", "/api/users");
  $("users").replaceChildren(...list.map(u => h("tr", {}, h("td", { textContent: u.username }), h("td", { textContent: u.role }),
    h("td", {}, btn("Remove", () => guarded("userMsg", async () => {
      await api("DELETE", `/api/users/${u.username}`);
      await Promise.all([loadUsers(), loadPhones(), loadSearch()]);
    }))))));
}
$("addUser").onsubmit = e => {
  e.preventDefault();
  guarded("userMsg", async () => {
    await api("POST", "/api/users", { username: $("uName").value, password: $("uPass").value, role: $("uRole").value });
    $("addUser").reset();
    await Promise.all([loadUsers(), loadPhones()]);
  });
};

// ---- settings
async function loadSettings() {
  const s = await api("GET", "/api/settings");
  $("sFrame").value = s.frameMs; $("sHb").value = s.hbMs; $("sQ").value = s.jpegQuality; $("sThr").value = s.threshold;
}
$("settings").onsubmit = e => {
  e.preventDefault();
  guarded("setMsg", async () => {
    await api("PUT", "/api/settings", { frameMs: Number($("sFrame").value), hbMs: Number($("sHb").value),
      jpegQuality: Number($("sQ").value), threshold: Number($("sThr").value) });
    await loadSettings();
  });
};

// ---- live updates
function live(me) {
  const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/mqtt`;
  const client = mqtt.connect(url, { username: me.username, password: me.brokerPassword,
    clientId: clientId(me.username, "admin-page"), clean: true, keepalive: 30, reconnectPeriod: 2000, protocolVersion: 4 });
  client.on("connect", () => client.subscribe("ff/admin/#"));
  client.on("message", (topic, payload) => {
    let m; try { m = JSON.parse(payload.toString()); } catch { return; }
    if (topic === "ff/admin/phones") { phones = m.phones; renderPhones(); }
    else if (topic === "ff/admin/alerts" && running && m.searchId === running.id) {
      $("alerts").prepend(alertRow(m)); $("noAlerts").hidden = true;
    }
  });
}

(async () => {
  const me = await api("GET", "/api/me");
  await Promise.all([loadLink(), loadPhones(), loadSearch(), loadHistory(), loadUsers(), loadSettings()]);
  live(me);
  setInterval(renderPhones, 5000);  // keeps "N s ago" fresh between heartbeats
})().catch(e => say("searchMsg", e.message));
