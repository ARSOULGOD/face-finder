import { clientId, nearby, shrinkSize, ago, statusPill } from "/static/logic.js";

// Every admin tab loads this file; body[data-page] says which tab this is, and only its parts start.
const $ = id => document.getElementById(id);
const page = document.body.dataset.page;

function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  Object.assign(e, props || {});
  e.append(...kids.filter(k => k != null));
  return e;
}
const btn = (text, onclick, className = "btn ghost") => h("button", { type: "button", className, textContent: text, onclick });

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
function say(id, text, kind = "error") {
  const e = $(id);
  if (!e) return;
  e.textContent = text || "";
  e.hidden = !text;
  e.className = kind === "error" ? "msg error" : "msg";
}
async function guarded(msgId, fn) {
  say(msgId, "");
  try { await fn(); } catch (e) { say(msgId, e.message); }
}

// ---- cells shared by the tables
const time = t => t ? new Date(t).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—";
const pill = status => { const p = statusPill(status); return h("span", { className: `pill ${p.tone}`, textContent: p.label }); };
const placeCell = loc => loc
  ? h("td", {}, h("span", { className: "mono", textContent: `${loc.lat.toFixed(5)}, ${loc.lon.toFixed(5)}` }),
      loc.acc == null ? null : h("span", { className: "dim", textContent: ` ±${loc.acc} m` }))
  : h("td", { className: "dim", textContent: "No location yet" });
const emptyRow = (cols, text) => h("tr", {}, h("td", { className: "empty", colSpan: cols, textContent: text }));
const snap = a => h("a", { href: a.image, target: "_blank", rel: "noopener" },
  h("img", { src: a.image, className: "snap", alt: `Snapshot from ${a.user}` }));
const alertRow = a => h("tr", {},
  h("td", {}, snap(a)), h("td", {}, h("b", { textContent: a.user })),
  h("td", { className: "mono dim", textContent: a.device.slice(0, 8) }),
  h("td", { className: "num", textContent: a.frameSeq.toLocaleString() }), h("td", { className: "nowrap", textContent: time(a.t) }),
  h("td", { className: "num", textContent: a.score.toFixed(2) }), placeCell(a.loc));
const alertsHead = () => h("thead", {}, h("tr", {}, ...["Snapshot", "Phone", "Device", "Frame", "Time", "Score", "Location"]
  .map((t, i) => h("th", { scope: "col", className: i === 3 || i === 5 ? "num" : "", textContent: t }))));

// ---- live updates from the broker (alerts and the phone list)
function live(me, onPhones, onAlert) {
  const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/mqtt`;
  const client = mqtt.connect(url, { username: me.username, password: me.brokerPassword,
    clientId: clientId(me.username, "admin-page"), clean: true, keepalive: 30, reconnectPeriod: 2000, protocolVersion: 4 });
  client.on("connect", () => client.subscribe("ff/admin/#"));
  client.on("message", (topic, payload) => {
    let m; try { m = JSON.parse(payload.toString()); } catch { return; }
    if (topic === "ff/admin/phones" && onPhones) onPhones(m.phones);
    else if (topic === "ff/admin/alerts" && onAlert) onAlert(m);
  });
}

// ===== Search
async function initSearch(me) {
  let phones = await api("GET", "/api/phones"), running = null, ticked = new Set(), pickerKey = "";

  const chosen = () => document.querySelector("input[name=scope]:checked").value === "all" ? "all" : [...ticked];
  const pickSome = () => { document.querySelector("input[name=scope][value=some]").checked = true; };

  // Rebuilt only when the phone list changes (or when asked); otherwise the cells are refreshed in place,
  // so an open dropdown and a tick-box click survive the live updates.
  function renderPicker(force) {
    const key = phones.map(p => p.user).join("\n");
    if (!force && key === pickerKey) {
      [...$("picker").rows].forEach((row, i) => {
        const p = phones[i];
        if (!p) return;
        row.cells[2].replaceChildren(pill(p.status));
        row.cells[3].replaceWith(placeCell(p.loc));
        row.cells[4].textContent = ago(Date.now(), p.lastHb);
      });
      return;
    }
    pickerKey = key;
    $("picker").replaceChildren(...(phones.length ? phones.map(p => h("tr", {},
      h("td", { className: "check" }, h("input", { type: "checkbox", checked: ticked.has(p.user),
        ariaLabel: `Send to ${p.user}`, onchange: e => { e.target.checked ? ticked.add(p.user) : ticked.delete(p.user); pickSome(); } })),
      h("td", {}, h("b", { textContent: p.user })), h("td", {}, pill(p.status)), placeCell(p.loc),
      h("td", { className: "num", textContent: ago(Date.now(), p.lastHb) }))) : [emptyRow(5, "No phone accounts yet. Add them on the Users page.")]));
    const keep = $("centre").value;
    $("centre").replaceChildren(...phones.map(p => h("option", { value: p.user, textContent: p.user })));
    if (keep) $("centre").value = keep;
  }

  function renderSearch() {
    $("running").hidden = !running;
    $("starter").hidden = !!running;
    $("start").hidden = !!running;
    if (running) {
      $("runName").textContent = running.name;
      $("runScope").textContent = running.phones ? `${running.phones.length} selected phone${running.phones.length === 1 ? "" : "s"}` : "All phones";
      $("faces").replaceChildren(...running.faces.map(u => h("img", { src: u, alt: `Face from a photo of ${running.name}` })));
      ticked = new Set(running.phones || []);
      document.querySelector(`input[name=scope][value=${running.phones ? "some" : "all"}]`).checked = true;
    }
    renderPicker(true);
  }
  async function loadSearch() { running = await api("GET", "/api/search"); renderSearch(); }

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

  $("near").onclick = () => {
    ticked = new Set(nearby(phones, $("centre").value, Number($("km").value) || 0));
    pickSome();
    renderPicker(true);
  };
  $("start").onclick = () => guarded("searchMsg", async () => {
    const fd = new FormData();
    fd.append("name", $("name").value);
    for (const f of $("photos").files) fd.append("photos", await uploadable(f), f.name);
    const c = chosen();
    fd.append("phones", c === "all" ? "all" : JSON.stringify(c));
    const r = await api("POST", "/api/search", fd);
    await loadSearch();
    if (r.note) say("searchMsg", r.note, "note");
  });
  $("change").onclick = () => guarded("searchMsg", async () => {
    const c = chosen();
    await api("PUT", "/api/search/phones", { phones: c === "all" ? null : c });
    await loadSearch();
    say("searchMsg", "Phones changed.", "note");
  });
  $("stop").onclick = () => guarded("searchMsg", async () => {
    await api("DELETE", "/api/search");
    await loadSearch();
  });

  await loadSearch();
  live(me, list => { phones = list; renderPicker(); });
  setInterval(() => renderPicker(), 5000);  // keeps "N s ago" fresh between heartbeats
}

// ===== Alerts
async function initAlerts(me) {
  const running = await api("GET", "/api/search");
  const list = running ? await api("GET", `/api/searches/${running.id}/alerts`) : [];
  let count = list.length;
  const showCount = () => { $("alertCount").textContent = running ? String(count) : ""; };
  $("alertsTitle").textContent = running ? `Searching for ${running.name}` : "No search running";
  $("alerts").replaceChildren(...(list.length ? list.map(alertRow) : [emptyRow(7, running
    ? "No alerts yet. They appear here the moment a phone finds the person."
    : "Start a search on the Search page to see its alerts here.")]));
  showCount();
  live(me, null, a => {
    if (!running || a.searchId !== running.id) return;
    if (count === 0) $("alerts").replaceChildren();
    $("alerts").prepend(alertRow(a));
    count += 1;
    showCount();
  });
}

// ===== Phones
async function initPhones(me) {
  let phones = await api("GET", "/api/phones");
  const running = await api("GET", "/api/search");

  const { url } = await api("GET", "/api/link");
  if (url) {
    $("url").textContent = url;
    $("copy").hidden = false;
    $("copy").onclick = () => navigator.clipboard.writeText(url).then(() => { $("copy").textContent = "Copied"; });
    $("qr").src = "/api/link/qr.svg";
    $("qr").hidden = false;
  }

  async function showLocations(user) {
    const rows = await api("GET", `/api/phones/${user}/locations`);
    $("locsTitle").textContent = `Locations of ${user}`;
    $("locsRows").replaceChildren(...(rows.length ? rows.map(r => h("tr", {}, h("td", { className: "nowrap", textContent: time(r.t) }), placeCell(r)))
      : [emptyRow(2, "No locations logged for this phone.")]));
    $("locs").hidden = false;
    $("locs").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function render() {
    const inSearch = running ? (running.phones || phones.map(p => p.user)) : [];
    const n = s => phones.filter(p => p.status === s).length;
    $("statOnline").textContent = n("online"); $("statLost").textContent = n("lost"); $("statOffline").textContent = n("offline");
    $("statSearch").textContent = phones.filter(p => inSearch.includes(p.user)).length;
    const q = $("filter").value.trim().toLowerCase();
    const shown = phones.filter(p => p.user.includes(q));
    $("phoneCount").textContent = q ? `${shown.length} of ${phones.length}` : String(phones.length);
    $("phones").replaceChildren(...(shown.length ? shown.map(p => h("tr", {},
      h("td", {}, h("b", { textContent: p.user }), p.device ? h("span", { className: "mono dim", textContent: `  ${p.device.slice(0, 8)}` }) : null),
      h("td", {}, pill(p.status)),
      h("td", { className: "num", textContent: ago(Date.now(), p.lastHb) }),
      h("td", { className: p.lastFrameSeq == null ? "num dim" : "num", textContent: p.lastFrameSeq == null ? "—" : p.lastFrameSeq.toLocaleString() }),
      placeCell(p.loc),
      h("td", { className: "cell-actions" }, btn("Locations", () => guarded("phonesMsg", () => showLocations(p.user))),
        btn("Clear log", () => guarded("phonesMsg", async () => {
          await api("DELETE", `/api/phones/${p.user}/locations`);
          if (!$("locs").hidden && $("locsTitle").textContent.endsWith(` ${p.user}`)) await showLocations(p.user);
          say("phonesMsg", `Location log of ${p.user} cleared.`, "note");
        }))))) : [emptyRow(6, phones.length ? "No phone matches that name." : "No phone accounts yet. Add them on the Users page.")]));
  }

  $("filter").oninput = render;
  $("locsClose").onclick = () => { $("locs").hidden = true; };
  $("clearAll").onclick = () => guarded("phonesMsg", async () => {
    if (!confirm("Clear the location log of every phone? This can't be undone.")) return;
    await Promise.all(phones.map(p => api("DELETE", `/api/phones/${p.user}/locations`)));
    $("locs").hidden = true;
    say("phonesMsg", "Every location log cleared.", "note");
  });

  render();
  live(me, list => { phones = list; render(); });
  setInterval(render, 5000);
}

// ===== History
async function initHistory() {
  async function load() {
    const list = await api("GET", "/api/searches");
    $("historyCount").textContent = String(list.length);
    $("history").replaceChildren(...(list.length ? list.flatMap(s => {
      const detail = h("tr", { className: "detail", hidden: true }, h("td", { colSpan: 8 }));
      const row = h("tr", {},
        h("td", {}, h("b", { textContent: s.name })),
        h("td", {}, h("div", { className: "thumbs" }, ...Array.from({ length: s.photoCount },
          (_, i) => h("img", { src: `/api/searches/${s.id}/photos/${i}?kind=face`, className: "thumb", alt: `Face ${i + 1} of ${s.name}` })))),
        h("td", { textContent: s.startedBy }), h("td", { className: "nowrap", textContent: time(s.startedAt) }),
        h("td", { className: "nowrap" }, s.stoppedAt ? time(s.stoppedAt) : h("span", { className: "pill ok", textContent: "Running" })),
        h("td", { className: s.phones ? "" : "nowrap", textContent: s.phones ? s.phones.join(", ") : "All phones" }),
        h("td", { className: "num", textContent: s.alertCount }),
        h("td", { className: "cell-actions" },
          btn("Alerts", () => guarded("historyMsg", async () => {
            if (!detail.hidden) { detail.hidden = true; return; }
            const a = await api("GET", `/api/searches/${s.id}/alerts`);
            detail.firstChild.replaceChildren(a.length ? h("table", {}, alertsHead(), h("tbody", {}, ...a.map(alertRow)))
              : h("p", { className: "msg", style: "padding: 16px 24px; margin: 0", textContent: "No alerts in this search." }));
            detail.hidden = false;
          })),
          btn("Delete", () => guarded("historyMsg", async () => {
            if (!confirm(`Delete the search for ${s.name}, with its photos and alerts? This can't be undone.`)) return;
            await api("DELETE", `/api/searches/${s.id}`);
            await load();
          }), "btn ghost danger")));
      return [row, detail];
    }) : [emptyRow(8, "No searches yet. Start one on the Search page.")]));
  }
  await load();
}

// ===== Users
async function initUsers(me) {
  async function load() {
    const list = await api("GET", "/api/users");
    $("userCount").textContent = String(list.length);
    $("users").replaceChildren(...list.map(u => h("tr", {},
      h("td", {}, h("b", { textContent: u.username }), u.username === me.username ? h("span", { className: "dim", textContent: "  you" }) : null),
      h("td", {}, h("span", { className: `pill ${u.role === "admin" ? "warn" : "off"}`, textContent: u.role === "admin" ? "Admin" : "User" })),
      h("td", { className: "cell-actions" }, u.username === me.username ? null : btn("Remove", () => guarded("userMsg", async () => {
        if (!confirm(`Remove ${u.username}? They can't log in any more.`)) return;
        await api("DELETE", `/api/users/${u.username}`);
        await load();
      }), "btn ghost danger")))));
  }
  $("addUser").onsubmit = e => {
    e.preventDefault();
    guarded("userMsg", async () => {
      const name = $("uName").value;
      await api("POST", "/api/users", { username: name, password: $("uPass").value, role: $("uRole").value });
      $("addUser").reset();
      await load();
      say("userMsg", `${name} can log in now.`, "note");
    });
  };
  await load();
}

// ===== Settings
async function initSettings() {
  async function load() {
    const s = await api("GET", "/api/settings");
    $("sFrame").value = s.frameMs; $("sHb").value = s.hbMs; $("sQ").value = s.jpegQuality; $("sThr").value = s.threshold;
  }
  $("settings").onsubmit = e => {
    e.preventDefault();
    guarded("setMsg", async () => {
      await api("PUT", "/api/settings", { frameMs: Number($("sFrame").value), hbMs: Number($("sHb").value),
        jpegQuality: Number($("sQ").value), threshold: Number($("sThr").value) });
      await load();
      say("setMsg", "Saved. Phones get the new settings within a second.", "note");
    });
  };
  await load();
}

const INIT = { search: initSearch, alerts: initAlerts, phones: initPhones, history: initHistory, users: initUsers, settings: initSettings };
const MSG = { search: "searchMsg", alerts: "alertsMsg", phones: "phonesMsg", history: "historyMsg", users: "userMsg", settings: "setMsg" };

(async () => {
  const me = await api("GET", "/api/me");
  await INIT[page](me);
})().catch(e => say(MSG[page], e.message));
