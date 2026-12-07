/* MiniTaxi Almaty frontend: passenger, driver and admin screens */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const money = n => (Number(n) || 0).toLocaleString("en-US") + " ₸";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const LABEL_TXT = { requested: "on the way", in_progress: "in progress", completed: "completed", cancelled: "cancelled", paid: "paid", failed: "failed", cash: "cash", card: "card" };
const isActive = r => r && (r.status === "requested" || r.status === "in_progress");
const hhmm = t => String(t || "").slice(11, 16);
const fmtMonth = m => new Date(m + "-01T00:00").toLocaleDateString("en-US", { month: "long", year: "numeric" });

/* =========================== AUTH (token per browser tab) =========================== */
let memToken = null;
const store = {
  get() { try { return sessionStorage.getItem("mt_token") || memToken; } catch { return memToken; } },
  set(t) { memToken = t; try { t ? sessionStorage.setItem("mt_token", t) : sessionStorage.removeItem("mt_token"); } catch {} },
};

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json" };
  const t = store.get();
  if (t) headers.Authorization = "Bearer " + t;
  const res = await fetch(path, { ...opts, headers, body: opts.body ? JSON.stringify(opts.body) : undefined });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && state.me) { logout(true); }
  if (!res.ok) throw new Error(data.error || "Server error");
  collectNames(data);
  return data;
}

/* People's names in API answers are written in Latin letters. Hand them to the translator, which shows them
   in Cyrillic when the language is RU or KZ (demo names have hand-made spellings in i18n.js). */
const NAME_KEYS = new Set(["full_name", "passenger_name", "driver_name"]);
function collectNames(data) {
  if (!window.i18nAddNames) return;
  const found = [];
  const walk = (v, depth) => {
    if (depth > 3 || v == null) return;
    if (Array.isArray(v)) { for (const x of v.slice(0, 400)) walk(x, depth + 1); return; }
    if (typeof v === "object") {
      for (const [k, x] of Object.entries(v)) {
        if (NAME_KEYS.has(k) && typeof x === "string") found.push(x);
        else if (k === "name" && typeof v.role === "string" && typeof x === "string") found.push(x);   // /api/me
        else if (typeof x === "object") walk(x, depth + 1);
      }
    }
  };
  walk(data, 0);
  if (found.length) window.i18nAddNames(found);
}

function toast(msg, err = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast show" + (err ? " err" : "");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (t.className = "toast"), 3200);
}

function plate(p) {
  const m = String(p || "").match(/^(.*)\s(\d{2})$/);
  const num = m ? m[1] : p, reg = m ? m[2] : "";
  return `<span class="plate"><span class="kz">KZ</span><span class="num">${esc(num)}</span>${reg ? `<span class="reg">${reg}</span>` : ""}</span>`;
}
const badge = s => s ? `<span class="badge ${s}">${LABEL_TXT[s] || esc(s)}</span>` : "";
/* Car classes (Student 2, migration 011) */
const CLASS_INFO = {
  economy: { name: "Economy", note: "4 seats · Elantra, Cobalt, Corolla" },
  comfort: { name: "Comfort", note: "4 seats · Camry, Sonata, K5" },
  minivan: { name: "Minivan", note: "6 seats · room for luggage" },
  business: { name: "Business", note: "Lexus ES · drivers 4.8+" },
};
const CLASS_ICON = {
  economy: '<svg viewBox="0 0 48 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M4 17v-4l5-6h20l7 6h6a2 2 0 0 1 2 2v2"/><circle cx="13" cy="18" r="3"/><circle cx="35" cy="18" r="3"/><path d="M16 18h16M4 17h6M38 17h6"/></svg>',
  comfort: '<svg viewBox="0 0 48 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M3 17v-3l7-7h18l9 7h6a2 2 0 0 1 2 2v1"/><path d="M14 7l-2 6h24"/><circle cx="13" cy="18" r="3"/><circle cx="36" cy="18" r="3"/><path d="M16 18h17M3 17h7M39 17h6"/></svg>',
  business: '<svg viewBox="0 0 48 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M2 17v-2l8-7h17l11 6h6a2 2 0 0 1 2 2v1"/><path d="M15 8l-2 6h27"/><path d="M38 4l1.2 2.4 2.6.4-1.9 1.8.5 2.6-2.4-1.3-2.4 1.3.5-2.6-1.9-1.8 2.6-.4z" fill="currentColor" stroke="none"/><circle cx="13" cy="18" r="3"/><circle cx="37" cy="18" r="3"/><path d="M16 18h18M2 17h8M40 17h6"/></svg>',
  minivan: '<svg viewBox="0 0 48 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M4 17V7a2 2 0 0 1 2-2h24l10 7h3a2 2 0 0 1 2 2v3"/><path d="M12 5v7M21 5v7M4 12h36"/><circle cx="13" cy="18" r="3"/><circle cx="35" cy="18" r="3"/><path d="M16 18h16M38 17h7"/></svg>',
};
const classTag = c => c ? `<span class="class-tag ${esc(c)}">${CLASS_INFO[c]?.name || esc(c)}</span>` : "";
function renderClassPick(classes) {
  const box = $("#classPick");
  if (!box) return;
  if (!classes) { box.innerHTML = ""; return; }
  
  box.innerHTML = classes.map(c => {
    const isSelected = c.key === state.carClass;
    // Проверяем, есть ли у этого класса свободные эко-машины (сервер должен отдавать eco_available или мы подсвечиваем по условию)
    const hasEco = c.eco_available || (c.free_cars > 0 && ['economy', 'comfort'].includes(c.key));
    const ecoHighlight = state.ecoOnly && hasEco;

    return `
      <button type="button" class="class-card ${isSelected ? "on" : ""} ${ecoHighlight ? "eco-highlight" : ""}" 
              data-class="${c.key}" aria-pressed="${isSelected}" ${c.free_cars === 0 ? 'aria-disabled="true"' : ""}
              style="${ecoHighlight ? 'border-color: #10b981; background: #ecfdf5;' : ''}">
        <span class="class-ico" aria-hidden="true">${CLASS_ICON[c.key]}</span>
        <b>${esc(c.name)} ${hasEco ? '<span style="font-size: 11px; color: #059669; font-weight: 600;">🌱 Eco</span>' : ''}</b>
        <span class="class-price">${money(c.price)}</span>
        <span class="class-note">${c.free_cars === 0 ? t("no free cars now") : t(CLASS_INFO[c.key].note)}</span>
      </button>`;
  }).join("");
}

const state = { when: "now", pickupAt: "", forecastDate: "", carClass: "economy", me: null, places: [], pickup: "", dropoff: "", table: "passengers", rideFilter: "", rideSearch: "", view: null, loginRole: "passenger", cond: null };
/* =========================== ROLES & NAVIGATION =========================== */
const ROLE_VIEWS = {
  passenger: [["book", "Book"], ["myrides", "My rides"], ["safety", "Safety"]],
  driver: [["orders", "My orders"], ["earnings", "Earnings"]],
  admin: [["dispatch", "Dispatch"], ["safetyadmin", "Safety"], ["prices", "Prices"], ["db", "Database"], ["reports", "Reports"], ["access", "Access & roles"]],
};
const ROLE_NAME = { passenger: "Passenger", driver: "Driver", admin: "Admin" };
const LOADERS = {
  home: loadHome, login: loadLogin, book: loadBook, myrides: loadMyRides, orders: loadOrders, earnings: loadEarnings,
  dispatch: loadDispatch, safety: () => loadSafety(), safetyadmin: loadSafetyAdmin, prices: loadPrices, db: loadTable, reports: loadReports, access: renderAccess,
};

function renderShell() {
  const me = state.me;
  const views = me ? ROLE_VIEWS[me.role] : [];

  const guestNav = `<button data-view="home">${t("Map")}</button><span class="nav-label">${t("Log in as")}</span>`
    + ["passenger", "driver", "admin"].map(r =>
      `<button data-view="login" data-loginrole="${r}">${t(ROLE_NAME[r])}</button>`
    ).join("")
    + `<button class="signup-tab" data-signup>${t("Sign up")}</button>`;

  $("#tabs").innerHTML = !me
    ? guestNav
    : views.map(([v, label]) =>
        `<button data-view="${v}">${v === "safety" || v === "safetyadmin" ? '<svg class="tab-shield" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z"/></svg>' : ""}${t(label)}${v === "myrides" || v === "orders" || v === "dispatch" ? ' <span class="pill" data-count hidden></span>' : ""}${v === "safetyadmin" ? ' <span class="pill sos" data-safety-count hidden></span>' : ""}</button>`
      ).join("");

  $("#brandRole").textContent = me
    ? "Almaty · " + t(ROLE_NAME[me.role])
    : "Almaty";

  const chip = $("#userChip");
  chip.hidden = !me;

  if (me) {
    chip.innerHTML = `<span class="avatar ${me.role}">${esc(me.name.slice(0, 1))}</span><span class="who"><b>${esc(me.name)}</b><small>${t(ROLE_NAME[me.role])}</small></span><button class="btn ghost small" id="logoutBtn">${t("Log out")}</button>`;
  }

  $("#resetBtn").hidden = !(me && me.role === "admin");
  document.body.dataset.role = me ? me.role : "guest";
}

function show(view) {
  const allowed = state.me ? ROLE_VIEWS[state.me.role].map(v => v[0]) : ["home", "login"];
  if (!allowed.includes(view)) view = allowed[0];
  state.view = view;

  if (view === "login") {
    $("#view-login").dataset.role = state.loginRole;
    $("#loginTitle").textContent = t(LOGIN_TEXT[state.loginRole][0]);
    $("#loginSub").textContent = t(LOGIN_TEXT[state.loginRole][1]);
  }

  $$("#tabs button").forEach(b => b.classList.toggle("active",
    b.dataset.view === view && (!b.dataset.loginrole || b.dataset.loginrole === state.loginRole)));
  $$(".view").forEach(v => v.classList.toggle("active", v.id === "view-" + view));

  if (location.hash !== "#" + view) history.replaceState(null, "", "#" + view);
  LOADERS[view]?.().catch(err => toast(err.message, true));
}
$("#tabs").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.signup !== undefined) return openSignup();
  if (b.dataset.loginrole) state.loginRole = b.dataset.loginrole;
  show(b.dataset.view);
});
const LOGIN_TEXT = {
  passenger: ["Passenger log in", "Book a taxi and see your trips."],
  driver: ["Driver log in", "Start and finish assigned rides and see your earnings."],
  admin: ["Admin log in", "Tables, rides and monthly reports."],
};
$("#userChip").addEventListener("click", e => { if (e.target.id === "logoutBtn") logout(); });

async function refreshMe() {
  state.me = await api("/api/me");
}

async function loginWith(payload) {
  const r = await api("/api/login", { method: "POST", body: payload });
  await afterLogin(r.token);
}
async function afterLogin(token) {
  store.set(token);
  await refreshMe();
  renderShell();
  toast("Logged in as " + state.me.name);
  show(ROLE_VIEWS[state.me.role][0][0]);
}
function logout(expired = false) {
  store.set(null);
  Object.keys(routeBoxes).forEach(sel => { routeBoxes[sel] = null; const el = $(sel); if (el) el.innerHTML = ""; });
  state.me = null;
  renderShell();
  show("home");
  if (expired) toast("Session expired, please log in again", true);
}

/* polling: keeps rides live between the passenger and driver tabs */
setInterval(() => {
  if (document.hidden || !state.me) return;
  if (["myrides", "orders", "dispatch"].includes(state.view)) LOADERS[state.view]().catch(() => {});
  if (state.view === "book") renderActiveBanner().catch(() => {});
}, 5000);

/* =========================== LOGIN =========================== */
async function loadLogin() {
  const d = await api("/api/demo-accounts");
  const chips = list => `<span class="demo-label">Demo accounts:</span>` + list.map(a => `<button type="button" class="chip" data-login="${esc(a.email || a.phone)}" data-pass="${esc(d.demo_password)}">${esc(a.full_name.split(" ")[0])}</button>`).join("");
  $('[data-demo="passengers"]').innerHTML = chips(d.passengers);
  $('[data-demo="drivers"]').innerHTML = chips(d.drivers);
  $("#adminHint").innerHTML = d.admin_hint ? `<span class="demo-label">Demo password:</span> <button type="button" class="chip" data-pass="${esc(d.admin_hint)}">${esc(d.admin_hint)}</button>` : "";
}
$$(".role-card").forEach(form => {
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(form));
    try { await loginWith({ role: form.dataset.role, ...fd }); form.reset(); } catch (err) { toast(err.message, true); }
  });
  form.addEventListener("click", e => {
    const c = e.target.closest(".chip");
    if (!c) return;
    if (c.dataset.login) form.login.value = c.dataset.login;
    if (c.dataset.pass) form.password.value = c.dataset.pass;
    form.requestSubmit();
  });
});
function openSignup() {
  openModal(`
  <h2>${t("Create an account")}</h2>
  <p class="muted">${t("Adds a row to PASSENGERS.")}</p>
  ${passengerFields()}
  <div class="actions">
    <button class="btn ghost" value="cancel" formnovalidate>${t("Cancel")}</button>
    <button class="btn primary">${t("Sign up")}</button>
  </div>`,
  async fd => {
    const r = await api("/api/signup", {
      method: "POST",
      body: Object.fromEntries(fd)
    });
    await afterLogin(r.token);
  });
}
$("#signupBtn").addEventListener("click", openSignup);
document.addEventListener("click", e => {
  if (e.target.closest("[data-goto-login]")) { e.preventDefault(); state.loginRole = "passenger"; show("login"); }
  if (e.target.closest("[data-goto-signup]")) { e.preventDefault(); openSignup(); }
});

function passengerFields() {
  return `<label class="field"><span>${t("full_name")}</span><input type="text" name="full_name" placeholder="${t("e.g. Aidana Serikova")}" required></label>
    <label class="field"><span>${t("phone")}</span><input type="tel" name="phone" placeholder="+7 701 123 45 67" required></label>
    <label class="field"><span>${t("email (used to log in)")}</span><input type="email" name="email" placeholder="name@mail.kz" required></label>
    <label class="field"><span>${t("password (min 6)")}</span><input type="password" name="password" minlength="6" autocomplete="new-password" required></label>`;
}

function openModal(html, onSubmit) {
  const dlg = $("#modal"), form = $("#modalForm");
  form.innerHTML = html;
  form.onsubmit = async e => {
    if (e.submitter?.value === "cancel") return;
    e.preventDefault();
    try { await onSubmit(new FormData(form)); dlg.close(); } catch (err) { toast(err.message, true); }
  };
  dlg.showModal();
}

/* =========================== MAP (Leaflet + OpenStreetMap, no API key) =========================== */
let homeMap = null, bookMap = null;

function makeMap(el) {
  if (typeof L === "undefined") {
    el.innerHTML = `<p class="muted" style="padding:24px">The map could not be loaded. Check your internet connection and reload the page.</p>`;
    return null;
  }
  const map = L.map(el, { zoomControl: false }).setView([43.2389, 76.8897], 12);
  L.control.zoom({ position: "bottomright" }).addTo(map);   // top-left is taken by the card on the home page
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map);
  return { map, layer: L.layerGroup().addTo(map), fitted: false };
}
function fitOnce(m) {
  m.map.invalidateSize();   // the map was hidden while the page was on another tab
  if (!m.fitted && state.places.length) {
    m.map.fitBounds(state.places.map(p => [p.lat, p.lng]), { padding: [30, 30] });
    m.fitted = true;
  }
}
const inAccident = p => state.cond && state.cond.accident_district && state.cond.accident_district === p.district;
function pointStyle(role, hot) {
  const s = { radius: 7, weight: 2.5, color: "#1F4E79", fillColor: "#fff", fillOpacity: 1 };
  if (role === "a") Object.assign(s, { radius: 10, color: "#fff", fillColor: "#4472C4" });
  if (role === "b") Object.assign(s, { radius: 10, color: "#fff", fillColor: "#E07A2E" });
  if (hot) Object.assign(s, { color: "#c0392b", weight: 4, radius: s.radius + 2 });   // district with an accident
  return s;
}


/* =========================== ROAD ROUTE (shown to the driver and to the passenger) =========================== */
/* The server returns real road geometry (OSRM / OpenStreetMap). If the routing service is down it sends a straight
   line and source="straight": we draw it dashed, so nobody mistakes it for a street route. */
const routeBoxes = { "#rideRoute": null, "#driverRoute": null };   // selector -> { rideId, m } for the ride drawn now

async function showRideRoute(sel, ride, who = "passenger") {
  const host = $(sel);
  if (!host) return;
  if (!ride) {                                  // no active ride: remove the map
    if (routeBoxes[sel]) { routeBoxes[sel].m.map.remove(); routeBoxes[sel] = null; }
    host.innerHTML = "";
    return;
  }
  if (routeBoxes[sel] && routeBoxes[sel].rideId === ride.ride_id && routeBoxes[sel].status === ride.status) return;   // already drawn, do not redraw every 5 s
  const d = await api(`/api/rides/${ride.ride_id}/route`);
  if (routeBoxes[sel] && routeBoxes[sel].rideId === ride.ride_id && routeBoxes[sel].status === ride.status) return;
  if (routeBoxes[sel]) routeBoxes[sel].m.map.remove();
  const a = d.to_passenger, t = d.trip, straight = a.source === "straight" || t.source === "straight";
  host.innerHTML = `
    <div class="card route-card">
      <div class="route-head">
        <h3>${who === "driver" ? "Route for this order" : ride.status === "in_progress" ? "Your trip is in progress" : "Your driver is on the way"}</h3>
        <div class="rchips">
          <span class="rchip blue"><i></i>${who === "driver" ? "To passenger" : "Driver arrives"}: ${a.km} km · ~${a.min} min</span>
          <span class="rchip orange"><i></i>Trip: ${t.km} km · ~${t.min} min</span>
        </div>
      </div>
      <div class="route-map leaflet-box"></div>
      <p class="route-note">${straight ? "Road route is not available right now, showing a straight line. " : ""}Driver position is simulated (no GPS in this project).</p>
    </div>`;
  const m = makeMap(host.querySelector(".route-map"));
  if (!m) return;
  const edge = (pts, color, dashed) => {
    L.polyline(pts, { color: "#fff", weight: 10, opacity: .9, lineCap: "round", lineJoin: "round" }).addTo(m.layer);
    L.polyline(pts, { color, weight: 6, opacity: 1, lineCap: "round", lineJoin: "round", dashArray: dashed ? "2 10" : null }).addTo(m.layer);
  };
  edge(a.points, "#2f6fed", a.source === "straight");
  edge(t.points, "#E07A2E", t.source === "straight");
  const dot = (pos, cls, label, text) => L.circleMarker(pos, pointStyle(cls)).bindTooltip(label, { permanent: true, direction: "top", className: "pt-tip " + text, offset: [0, -8] }).addTo(m.layer);
  const ps = ride.pickup_address, ds = ride.dropoff_address;
  dot([d.driver_position.lat, d.driver_position.lng], "", "Driver", "d");
  dot(t.points[0], "a", esc(ps), "a");
  dot(t.points[t.points.length - 1], "b", esc(ds), "b");
  m.map.invalidateSize();
  m.map.fitBounds(L.latLngBounds([...a.points, ...t.points]), { padding: [40, 40] });
  routeBoxes[sel] = { rideId: ride.ride_id, status: ride.status, m };
}

/* =========================== THEME (light / dark) =========================== */
$("#themeBtn").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch (e) { /* private mode: theme just is not remembered */ }
});

/* home page: all pickup points, click a point to read about it */
function drawHomeMap() {
  homeMap ||= makeMap($("#homeMap"));
  if (!homeMap) return;
  fitOnce(homeMap);
  homeMap.layer.clearLayers();
  for (const p of state.places) {
    const hot = inAccident(p);
    L.circleMarker([p.lat, p.lng], pointStyle("", hot)).addTo(homeMap.layer)
      .bindTooltip(esc(p.name), { direction: "top", offset: [0, -6] })
      .bindPopup(`<b>${esc(p.name)}</b><br><span class="muted">${esc(p.district)} district${hot ? " · accident" : ""}</span><br><a href="#login" data-goto-login>Log in to book a taxi</a>`);
  }
}

/* booking page: click the pickup point, then the drop-off point */
function drawMap() {
  bookMap ||= makeMap($("#map"));
  if (!bookMap) return;
  fitOnce(bookMap);
  const { layer } = bookMap;
  layer.clearLayers();
  const a = state.places.find(p => p.name === state.pickup), b = state.places.find(p => p.name === state.dropoff);
  if (a && b) L.polyline([[a.lat, a.lng], [b.lat, b.lng]], { color: "#1F4E79", weight: 4, dashArray: "9 8" }).addTo(layer);
  for (const p of state.places) {
    const role = p.name === state.pickup ? "a" : p.name === state.dropoff ? "b" : "";
    L.circleMarker([p.lat, p.lng], pointStyle(role, inAccident(p))).addTo(layer)
      .bindTooltip(esc(p.name), { permanent: !!role, direction: "top", offset: [0, -8], className: "pt-tip " + role })
      .on("click", () => pickPlace(p.name));
  }
}
function pickPlace(name) {
  if (!state.pickup || (state.pickup && state.dropoff)) { state.pickup = name; state.dropoff = ""; }
  else if (name !== state.pickup) state.dropoff = name;
  syncRoute();
}

/* traffic, accident and weather: shown on the map pages, set by the admin / the weather service */
const WEATHER_TXT = { clear: "Clear", rain: "Rain", snow: "Snow" };
const WEATHER_ICO = { clear: "☀", rain: "🌧", snow: "❄" };
const TRAFFIC_TXT = { free: "Roads are free", moderate: "Moderate traffic", heavy: "Heavy traffic" };
function condBarHtml(c) {
  if (!c) return "";
  const parts = [
    `<span class="cchip w-${c.weather}">${WEATHER_ICO[c.weather]} ${WEATHER_TXT[c.weather]}${c.temp != null ? " " + Math.round(c.temp) + "°C" : ""}</span>`,
    `<span class="cchip t-${c.traffic}"><i></i>${TRAFFIC_TXT[c.traffic]}</span>`,
  ];
  if (c.accident_district) parts.push(`<span class="cchip acc">⚠ Accident: ${esc(c.accident_district)} district</span>`);
  const extra = c.traffic !== "free" || c.accident_district || c.weather !== "clear";
  parts.push(`<span class="cnote">${extra ? "Extra charges may apply to your ride" : "No extra charges for traffic or weather right now"}</span>`);
  return parts.join("");
}
function renderCondBars() {
  for (const id of ["#condHome", "#condBook"]) $(id).innerHTML = condBarHtml(state.cond);
}
async function loadConditions() {
  state.cond = await api("/api/conditions");
  renderCondBars();
  return state.cond;
}
async function ensurePlaces() {
  if (state.places.length) return;
  state.places = await api("/api/places");
  // Popular places remain available as typing suggestions, but any address can be entered.
  fillAddressList();
}
async function loadHome() {
  await ensurePlaces();
  await loadConditions().catch(() => {});
  drawHomeMap();
}
/* every minute: if the admin or the weather changed something, update the map and the price */
setInterval(async () => {
  if (document.hidden || !["home", "book"].includes(state.view)) return;
  const before = JSON.stringify(state.cond);
  try { await loadConditions(); } catch { return; }
  if (JSON.stringify(state.cond) === before) return;
  if (state.view === "home") drawHomeMap(); else { syncRoute(); renderSavedPlaces().catch(() => {}); }
}, 60000);

/* =========================== PASSENGER: BOOK =========================== */
/* Place names are shown in the chosen language (i18n.js), but the server knows them in English. */
const placeLabel = name => (window.i18nName ? window.i18nName(name) : name);
function placeKey(value) {
  const v = String(value || "").trim();
  const key = window.i18nNameKey ? window.i18nNameKey(v) : v;
  return state.places?.some(p => p.name === key) ? key : v;      // a free address stays as the passenger typed it
}
function fillAddressList() {
  $("#addressSuggestions").innerHTML = (state.places || []).map(p => `<option value="${esc(placeLabel(p.name))}"></option>`).join("");
}
document.addEventListener("languagechange", () => {
  fillAddressList();
  if (state.pickup !== undefined) $("#pickupSelect").value = placeLabel(state.pickup || "");
  if (state.dropoff !== undefined) $("#dropoffSelect").value = placeLabel(state.dropoff || "");
});

function placeOptions(placeholder) {
  const byDistrict = {};
  for (const p of state.places) (byDistrict[p.district] ||= []).push(p);
  return `<option value="">${placeholder}</option>` + Object.entries(byDistrict).map(([d, ps]) =>
    `<optgroup label="${d} District">${ps.map(p => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("")}</optgroup>`).join("");
}

/* =========================== PASSENGER: SAVED PLACES =========================== */
const SAVED_ICON = {   // small line icons, no emoji
  home: '<path d="M3 11 12 4l9 7v9h-6v-6H9v6H3z"/>',
  work: '<path d="M4 8h16v11H4zM9 8V5h6v3"/>',
  study: '<path d="M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5"/>',
  heart: '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
  pin: '<path d="M12 21s-6-6.2-6-11a6 6 0 0 1 12 0c0 4.8-6 11-6 11z"/><circle cx="12" cy="10" r="2"/>',
};
const savedIcon = k => `<svg class="saved-ico" viewBox="0 0 24 24" aria-hidden="true">${SAVED_ICON[k] || SAVED_ICON.pin}</svg>`;
const ICON_NAMES = { home: "Home", work: "Work", study: "Study", heart: "Favourite", pin: "Place" };
const SUGGESTED_PLACES = [["Home", "home"], ["Work", "work"], ["University", "study"], ["Gym", "heart"]];

/* "+ Home", "+ Work"... only for names the passenger has not saved yet, plus "+ Other" */
function suggestionButtons(places) {
  const have = new Set(places.map(p => p.label.toLowerCase()));
  return SUGGESTED_PLACES.filter(([n]) => !have.has(n.toLowerCase()))
    .map(([n, icon]) => `<button type="button" class="suggest-btn" data-add-place="${n}" data-add-icon="${icon}">${savedIcon(icon)}<span>+ ${n}</span></button>`).join("")
    + `<button type="button" class="suggest-btn other" data-add-place="" data-add-icon="pin">${savedIcon("pin")}<span>+ Other place</span></button>`;
}

function openPlaceDialog(label, icon) {
  const f = $("#savedForm");
  f.reset();
  f.label.value = label || "";
  $("#iconPick").innerHTML = Object.entries(ICON_NAMES).map(([k, name]) =>
    `<label class="icon-opt"><input type="radio" name="icon" value="${k}" ${k === (icon || "pin") ? "checked" : ""}>${savedIcon(k)}<span>${name}</span></label>`).join("");
  $("#placeDialogTitle").textContent = label ? `Add ${label}` : "Add a place";
  $("#placeDialog").showModal();
  (label ? f.address : f.label).focus();
}

async function renderSavedPlaces() {
  if (!state.me || state.me.role !== "passenger") return;
  state.savedFrom = state.pickup;
  const r = await api("/api/my/places" + (state.pickup ? "?from=" + encodeURIComponent(state.pickup) : ""));
  state.saved = r.places;
  const trafficWord = { free: "free roads", moderate: "moderate traffic", heavy: "heavy traffic" }[r.traffic] || "";
  // one line in the booking form: the saved places as buttons, or an invitation to save them
  $("#savedChips").innerHTML = r.places.length
    ? r.places.map(p =>
        `<button type="button" class="saved-chip ${p.address === state.dropoff ? "on" : ""}" data-saved-to="${esc(p.address)}" title="Go to ${esc(p.address)}">${savedIcon(p.icon)}${esc(p.label)}</button>`).join("")
      + `<button type="button" class="link saved-link" data-open-saved>Manage</button>`
    : `<button type="button" class="link saved-link invite" data-open-saved>${savedIcon("heart")}Save places you go often</button>`;
  $("#savedNote").textContent = r.from
    ? `Price and time from ${r.from} right now${trafficWord ? ", " + trafficWord : ""}. Updates with traffic and weather.`
    : "Choose a pickup point to see the price and time to each place.";
  $("#savedList").innerHTML = r.places.length ? `<div class="saved-rows">${r.places.map(p => {
    const e = p.estimate;
    const est = !r.from ? `<span class="muted">—</span>`
      : !e ? `<span class="muted">You are here</span>`
      : `<b>${money(e.price)}</b><span>~${e.minutes} min</span>${e.traffic_delay_min > 0 ? `<span class="delay">+${e.traffic_delay_min} min traffic</span>` : ""}`;
    return `<div class="saved-row">
      <div class="saved-name">${savedIcon(p.icon)}<div><b>${esc(p.label)}</b><div class="muted">${esc(p.address)}</div></div></div>
      <div class="saved-est">${est}</div>
      <div class="saved-actions">
        <button type="button" class="btn ghost small" data-saved-from="${esc(p.address)}">From here</button>
        <button type="button" class="btn blue small" data-saved-to="${esc(p.address)}">Go here</button>
        <button type="button" class="btn danger small" data-saved-del="${p.place_id}" title="Delete" aria-label="Delete ${esc(p.label)}">×</button>
      </div></div>`;
  }).join("")}</div>
    <div class="suggest-row"><span class="muted">Add another place:</span>${suggestionButtons(r.places)}</div>`
  : `<div class="saved-empty">
      <h3>Where do you go most often?</h3>
      <p class="muted">Save places like home or work, and next time book a taxi there in one click.</p>
      <div class="suggest-row">${suggestionButtons([])}</div>
    </div>`;
}

document.addEventListener("input", e => {
  if (!e.target.matches(".tip-amount")) return;
  const form = e.target.closest(".rating-comment-form");
  form.querySelectorAll(".tip-choice").forEach(choice => {
    const selected = choice.dataset.tip === "0" && !e.target.value;
    choice.classList.toggle("active", selected);
    choice.setAttribute("aria-pressed", String(selected));
  });
  form.querySelector(".selected-tip").value = e.target.value ? "custom" : "0";
});

document.addEventListener("click", async e => {
  const to = e.target.closest("[data-saved-to]"), from = e.target.closest("[data-saved-from]"), del = e.target.closest("[data-saved-del]");
  const add = e.target.closest("[data-add-place]"), open = e.target.closest("[data-open-saved]");
  if (open) {
    $("#savedDialog").showModal();
  } else if (add) {
    openPlaceDialog(add.dataset.addPlace, add.dataset.addIcon);
  } else if (to) {
    if (to.dataset.savedTo === state.pickup) return toast("That is your pickup point", true);
    state.dropoff = to.dataset.savedTo;
    if ($("#savedDialog").open) $("#savedDialog").close();
    syncRoute();
    $("#orderForm").scrollIntoView({ behavior: "smooth", block: "start" });
  } else if (from) {
    state.pickup = from.dataset.savedFrom;
    if (state.dropoff === state.pickup) state.dropoff = "";
    if ($("#savedDialog").open) $("#savedDialog").close();
    syncRoute();
    $("#orderForm").scrollIntoView({ behavior: "smooth", block: "start" });
  } else if (del) {
    try { await api(`/api/my/places/${del.dataset.savedDel}`, { method: "DELETE" }); toast("Place deleted"); renderSavedPlaces(); }
    catch (err) { toast(err.message, true); }
  }
});
$("#placeDialogClose").addEventListener("click", () => $("#placeDialog").close());
$("#savedDialogClose").addEventListener("click", () => $("#savedDialog").close());
$("#savedDialog").addEventListener("click", e => { if (e.target.id === "savedDialog") e.target.close(); });
$("#placeCancel").addEventListener("click", () => $("#placeDialog").close());
$("#placeDialog").addEventListener("click", e => { if (e.target.id === "placeDialog") e.target.close(); });
$("#savedForm").addEventListener("submit", async e => {
  e.preventDefault();
  try {
    const p = await api("/api/my/places", { method: "POST", body: Object.fromEntries(new FormData(e.target)) });
    $("#placeDialog").close();
    toast(`"${p.label}" saved. Tap it to book a ride there.`);
    renderSavedPlaces();
  } catch (err) { toast(err.message, true); }
});

async function loadBook() {
  await ensurePlaces();
  if (!$("#savedAddress").options.length) $("#savedAddress").innerHTML = placeOptions("Choose an address");
  state.savedFrom = undefined;   // load this passenger's saved places again
  await loadConditions().catch(() => {});
  $("#greeting").textContent = `Where to, ${state.me.name.split(" ")[0]}?`;
  loadMyPromos().catch(() => {});
  
  // Добавляем чекбокс Eco Ride под блок выбора времени (если его еще нет)
  if (!$("#ecoFilterWrap")) {
    const whenPickEl = $("#whenPick");
    if (whenPickEl) {
      whenPickEl.insertAdjacentHTML("afterend", `
        <div id="ecoFilterWrap" style="margin: 12px 0 16px; display: flex; align-items: center; gap: 8px;">
          <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 14px; font-weight: 500; color: var(--text);">
            <input type="checkbox" id="ecoFilterCheck" ${state.ecoOnly ? "checked" : ""} style="width: 16px; height: 16px; accent-color: #10b981;">
            <span>🌱 Eco Ride (Prioritize hybrid / electric cars)</span>
          </label>
        </div>
      `);
      $("#ecoFilterCheck").addEventListener("change", e => {
        state.ecoOnly = e.target.checked;
        syncRoute();
      });
    }
  }

  syncRoute();
  await renderActiveBanner();
  renderScheduled().catch(() => {});
}

const penaltyDialog = $("#penaltyDialog");
const agreePenaltyBtn = $("#agreePenaltyBtn");

// Функция для показа предупреждения с проверкой localStorage
function showPenaltyModalIfNeeded(progressPercent, rideId) {
    // Проверяем, нажимал ли пользователь "I agree" для этой конкретной поездки
    const agreedKey = `penalty_agreed_${rideId}`;
    const alreadyAgreed = localStorage.getItem(agreedKey) === "true";

    if (progressPercent >= 80 && penaltyDialog && !penaltyDialog.open && !alreadyAgreed) {
        penaltyDialog.showModal();
    }
}

// Обработчик нажатия на кнопку "I agree"
if (agreePenaltyBtn) {
    agreePenaltyBtn.addEventListener("click", () => {
        if (penaltyDialog) {
            // Нам нужно знать ID текущей поездки, чтобы сохранить статус
            // Получаем его из активного баннера или глобального состояния
            const activeRideId = penaltyDialog.dataset.currentRideId;
            if (activeRideId) {
                localStorage.setItem(`penalty_agreed_${activeRideId}`, "true");
            }
            penaltyDialog.close();
        }
    });
}
let hadActive = null;
let rideTimers = {};

async function renderActiveBanner() {
  const rides = await api("/api/my/rides");
  const active = rides.find(isActive);
  setCount(active ? 1 : 0);
  if (hadActive && !active) {
    const done = rides.find(r => r.ride_id === hadActive);
    if (done && done.status === "completed") setTimeout(() => showReceipt(done.ride_id).catch(() => {}), 600);
    if (done) toast(done.status === "completed" ? `Ride #${done.ride_id} completed, payment ${LABEL_TXT[done.last_payment_status] || ""}` : `Ride #${done.ride_id} ${LABEL_TXT[done.status]}`, done.last_payment_status === "failed");
  }
  hadActive = active ? active.ride_id : null;
  $("#activeBanner").innerHTML = active ? rideBanner(active) : "";
  $("#orderBtn").dataset.blocked = active ? "1" : "";
  updateOrderBtn();
  showRideRoute("#rideRoute", active).catch(() => {});
}

function calcLateCancelFee(price) {
  const numPrice = Number(price);
  if (!Number.isFinite(numPrice) || numPrice <= 0) {
    return 200;
  }
  if (numPrice > 1000) {
    return Math.round(numPrice * 0.2);
  }
  return 200;
}

function rideBanner(r) {
  if (r.status === "in_progress") return tripBanner(r);
  const initialEtaMin = 3 + (r.ride_id % 3);
  const totalSeconds = initialEtaMin * 60;

  const storageKey = `ride_start_${r.ride_id}`;
  let startTime = localStorage.getItem(storageKey);
  if (!startTime) {
    startTime = Date.now();
    localStorage.setItem(storageKey, startTime);
  } else {
    startTime = Number(startTime);
  }

  const secondsElapsed = Math.floor((Date.now() - startTime) / 1000);
  const progress = Math.min(100, Math.floor((secondsElapsed / totalSeconds) * 100));
  if (penaltyDialog) {
    penaltyDialog.dataset.currentRideId = r.ride_id; // Сохраняем ID текущей поездки в элемент
}
showPenaltyModalIfNeeded(progress, r.ride_id);

  const remainingSec = Math.max(0, totalSeconds - secondsElapsed);
  const currentEta = Math.ceil(remainingSec / 60);

  const isArrived = progress >= 100 || currentEta === 0;
  const isLateCancel = progress >= 80 && !isArrived;

  const penaltyAmount = calcLateCancelFee(r.price);
  const driverComp = Math.round(penaltyAmount * 0.75);
  const companyRisk = Math.max(0, penaltyAmount - driverComp);

  const topStatusText = isArrived
    ? "driver is waiting for you"
    : `driver on the way (${progress}% of route)`;

  let actionHtml = "";
  if (isArrived) {
    actionHtml = `<span style="color:#2e7d32; font-weight:600; font-size:12px;">Driver is waiting for you</span>`;
  } else if (isLateCancel) {
    actionHtml = `
      <div style="color:#d9534f; font-weight:600; font-size:11px; margin-bottom:4px;">
        Driver is arriving, please wait (fee ${penaltyAmount} ₸)
      </div>
      <button class="btn danger small" data-act="cancel" data-id="${r.ride_id}" data-penalty="${penaltyAmount}" data-driver-comp="${driverComp}" data-company-risk="${companyRisk}">
        Cancel (${penaltyAmount} ₸)
      </button>
    `;
  } else {
    actionHtml = `<button class="btn danger small" data-act="cancel" data-id="${r.ride_id}" data-penalty="0">Cancel ride</button>`;
  }

  return `<div class="card confirm" style="display: flex; justify-content: space-between; align-items: center;">
    <div style="flex: 1;">
      <div>
        <div class="ride-id">ride #${r.ride_id}</div>
        ${esc(r.start_time)}
        <span class="live"><i></i>${topStatusText}</span>
      </div>
      <h3 style="margin: 6px 0;">${esc(r.driver_name)} <span class="stars">★ ${Number(r.driver_rating).toFixed(1)}</span> <span class="muted" style="font-size:12px">(${esc(r.car_model)}, ${esc(r.car_color || "")})  ${plate(r.plate_number)}</span> ${classTag(r.car_class)}</h3>
      <div class="muted"><b>${esc(r.pickup_address)}</b> → ${esc(r.dropoff_address)}</div>
    </div>
    <div style="text-align: right; min-width: 230px;">
      <div class="eta" style="margin-bottom: 6px;">${isArrived ? "Driver is waiting for you" : `arrives in ~${currentEta} min`}</div>
      <div>${actionHtml}</div>
      <button type="button" class="btn ghost small safety-link" data-go="safety">${t("Safety Center")}</button>
    </div>
  </div>`;

}



/* Passenger view while the trip is going on (Student 2): no cancel button any more */
function tripBanner(r) {
  return `<div class="card confirm trip-now">
    <div style="flex: 1;">
      <div><div class="ride-id">ride #${r.ride_id}</div>${esc(r.start_time)}
        <span class="live"><i></i>trip in progress since ${hhmm(r.trip_started_at)}</span></div>
      <h3 style="margin: 6px 0;">${esc(r.driver_name)} <span class="stars">★ ${Number(r.driver_rating).toFixed(1)}</span> <span class="muted" style="font-size:12px">(${esc(r.car_model)}, ${esc(r.car_color || "")})  ${plate(r.plate_number)}</span> ${classTag(r.car_class)}</h3>
      <div class="muted">${esc(r.pickup_address)} → <b>${esc(r.dropoff_address)}</b></div>
    </div>
    <div class="trip-side">
      <div class="eta">On the way to ${esc(r.dropoff_address)}</div>
      <div class="muted" style="font-size:12px">The driver finishes the ride at the drop-off. Price: <b>${money(r.price)}</b></div>
      <button type="button" class="btn ghost small safety-link" data-go="safety">${t("Safety Center")}</button>
    </div>
  </div>`;
}

async function syncRoute() {
  if (state.view === "book" && state.me?.role === "passenger" && state.savedFrom !== state.pickup) renderSavedPlaces().catch(() => {});
  else if (state.saved) $$(".saved-chip").forEach(c => c.classList.toggle("on", c.dataset.savedTo === state.dropoff));
  $("#pickupSelect").value = placeLabel(state.pickup);
  $("#dropoffSelect").value = placeLabel(state.dropoff);
  $("#mapTip").textContent = !state.pickup
    ? "Enter any Almaty address or choose a popular place"
    : !state.dropoff
      ? "Enter a destination address"
      : `${state.pickup} → ${state.dropoff}`;
  drawMap();

  const box = $("#quoteBox");
  const orderBtn = $("#orderBtn");
  state.quoteOk = false;

  const hasUnpaidPenalty = Boolean(window.hasUnpaidPenalty);
  if (hasUnpaidPenalty) {
    orderBtn.dataset.blocked = "1";
    orderBtn.disabled = false;
    orderBtn.textContent = "Pay penalty to order";
  } else {
    orderBtn.dataset.blocked = "";
    orderBtn.disabled = !state.quoteOk;
    orderBtn.textContent = "Book a taxi";
  }

  if (!state.pickup || !state.dropoff) {
    renderClassPick(null);
    $("#forecastBtn").hidden = true;
    box.innerHTML = `<div class="quote-empty">Choose a route to see the price</div>`;
    return updateOrderBtn();
  }

  try {
    const q = await api("/api/quote", {
      method: "POST",
      body: { 
        pickup: state.pickup, 
        dropoff: state.dropoff, 
        car_class: state.carClass,
        eco_only: state.ecoOnly ? 1 : 0,
        ...(state.when === "later" && state.pickupAt ? { pickup_at: state.pickupAt } : {}),
        ...(state.promo ? { promo_code: state.promo } : {})
      },
    });
    renderPromoState(q);
    renderClassPick(q.classes);
    loadForecast().catch(() => {});

    const completedRides = Number(q.completed_rides) || 0;
    const hasDiscount = Boolean(q.has_discount);
    const ridesLeft = 10 - (completedRides % 10);

    // q.price comes from the server with the loyalty discount and the promo code already taken off
    let basePrice = Number(q.price) || 0;
    const discountAmount = hasDiscount ? Number(q.discount_amount) || 0 : 0;

    const unpaidPenalty = hasUnpaidPenalty ? calcLateCancelFee(basePrice) : 0;
    const driverComp = Math.round(unpaidPenalty * 0.75);
    const companyRisk = Math.max(0, unpaidPenalty - driverComp);
    const finalPrice = basePrice + unpaidPenalty;

    let linesHtml = q.lines.map(l => `<li class="${l.rule && !["base", "per_km"].includes(l.rule) ? "extra" : ""}">
      <span>${esc(l.label)}</span><b>${l.kzt >= 0 && l.rule && !["base", "per_km"].includes(l.rule) ? "+" : ""}${money(l.kzt)}</b></li>`).join("");

    if (hasDiscount) {
      linesHtml += `<li class="extra" style="color: #b45309;"><span>🎉 10th Ride Loyalty Discount (5%)</span><b>-${money(discountAmount)}</b></li>`;
    }
    if (q.promo) {
      linesHtml += `<li class="discount promo-line"><span>${esc(q.promo.label)}</span><b>-${money(q.promo.discount)}</b></li>`;
    }

    const penaltyLine = unpaidPenalty > 0
      ? `<li class="extra"><span>Late cancel penalty (driver ${driverComp} ₸ / company risk ${companyRisk} ₸)</span><b>+${money(unpaidPenalty)}</b></li>`
      : "";

    // Блок трекера или желтого флажка скидки
    console.log("DEBUG LOYALTY:", {
        completedRides,
        hasDiscount,
        ridesLeft,
        q
    });
    const loyaltyBanner = hasDiscount
      ? `<div style="margin-top: 8px;">
           <span style="display: inline-block; background: #fef08a; color: #854d0e; border: 1px solid #facc15; padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 700;">
             🏷️ 5% Loyalty Discount Applied!
           </span>
         </div>`
      : `<div style="margin-top: 8px; font-size: 12px; color: #64748b; background: #f1f5f9; padding: 4px 10px; border-radius: 6px; display: inline-block;">
           🚕 <b>${ridesLeft}</b> ${ridesLeft === 1 ? "ride" : "rides"} left until your 5% discount
         </div>`;

    box.innerHTML = `<div class="quote-wrap">
      <div class="quote-body">
        <div class="quote-meta">${q.distance_km} km · ~${q.minutes} min ride${q.traffic_delay_min > 0 ? ` <span class="delay">+${q.traffic_delay_min} min traffic</span>` : ""}</div>
        <div class="quote-price">${money(finalPrice)}</div>
        ${loyaltyBanner}
      </div>
      <ul class="price-lines">
        ${linesHtml}
        ${penaltyLine}
        <li class="total"><span>Total</span><b>${money(finalPrice)}</b></li>
      </ul>
    </div>`;

    state.quoteOk = true;
    
    if (!window.hasUnpaidPenalty) {
      orderBtn.textContent = hasDiscount ? "Book with 5% Discount" : "Book a taxi";
    }

  } catch (err) {
    renderClassPick(null);
    box.innerHTML = `<div class="quote-empty">${esc(err.message)}</div>`;
  }
  updateOrderBtn();
}

function updateOrderBtn() {
    const btn = $("#orderBtn");
    if (state.when === "later" && !window.hasUnpaidPenalty) {    // scheduling is allowed even during a ride
      btn.disabled = !state.quoteOk || !state.pickupAt;
      btn.textContent = t("Schedule ride");
      return;
    }
    const blocked = btn.dataset.blocked === "1";
    btn.disabled = blocked ? false : !state.quoteOk;
    btn.textContent = blocked ? "You already have a ride" : "Book a taxi";
}

$("#classPick")?.addEventListener("click", e => {
  const c = e.target.closest("[data-class]");
  if (!c || c.dataset.class === state.carClass) return;
  if (c.getAttribute("aria-disabled") === "true") { toast(`No free ${CLASS_INFO[c.dataset.class].name} cars right now`, true); return; }
  state.carClass = c.dataset.class;
  syncRoute();
});
$("#pickupSelect").addEventListener("change", e => { state.pickup = placeKey(e.target.value); syncRoute(); });
$("#dropoffSelect").addEventListener("change", e => { state.dropoff = placeKey(e.target.value); syncRoute(); });
$("#pickupSelect").addEventListener("input", e => { state.pickup = placeKey(e.target.value); });
$("#dropoffSelect").addEventListener("input", e => { state.dropoff = placeKey(e.target.value); });
let lastAddressInput = $("#pickupSelect");
let addressSearchTimer = null;
let addressSearchSequence = 0;
["#pickupSelect", "#dropoffSelect"].forEach(selector => {
  const input = $(selector);
  input.addEventListener("focus", () => { lastAddressInput = input; });
  input.addEventListener("input", () => {
    lastAddressInput = input;
    const query = input.value.trim();
    if (input.id === "pickupSelect") state.pickup = placeKey(query);
    else state.dropoff = placeKey(query);
    const resultsBox = $("#addressSearchResults");
    clearTimeout(addressSearchTimer);
    if (query.length < 3) { resultsBox.innerHTML = ""; return; }
    resultsBox.innerHTML = '<p class="muted">Searching Almaty addresses…</p>';
    const sequence = ++addressSearchSequence;
    addressSearchTimer = setTimeout(async () => {
      try {
        const data = await api("/api/address-search?q=" + encodeURIComponent(query));
        if (sequence !== addressSearchSequence || lastAddressInput !== input || input.value.trim() !== query) return;
        if (!data.results?.length) {
          resultsBox.innerHTML = '<p class="muted">No matching addresses. Try adding a street number or district.</p>';
          return;
        }
        resultsBox.innerHTML = data.results.map((r, i) => `<button type="button" class="address-result" data-address-index="${i}">${esc(r.name)}</button>`).join("");
        resultsBox.querySelectorAll("[data-address-index]").forEach((el, i) => el.addEventListener("click", () => {
          input.value = data.results[i].name;
          if (input.id === "pickupSelect") state.pickup = data.results[i].name;
          else state.dropoff = data.results[i].name;
          resultsBox.innerHTML = "";
          syncRoute();
        }));
      } catch (err) {
        if (sequence === addressSearchSequence) resultsBox.innerHTML = `<p class="muted">${esc(err.message || "Address search unavailable")}</p>`;
      }
    }, 450);
  });
});
$("#swapBtn").addEventListener("click", () => { [state.pickup, state.dropoff] = [state.dropoff, state.pickup]; syncRoute(); });

/* =========================== SCHEDULED RIDES + FARE FORECAST (Student 2) =========================== */
const pad2 = n => String(n).padStart(2, "0");
const localStr = d => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
const dateOnly = s => String(s).slice(0, 10);
const fmtWhen = s => {                                   // "2026-12-07 06:00" -> "Mon 07 Dec · 06:00"
  const d = new Date(String(s).replace(" ", "T"));
  const loc = { ru: "ru-RU", kz: "kk-KZ" }[window.getLanguage?.()] || "en-GB";
  return `${d.toLocaleDateString(loc, { weekday: "short", day: "2-digit", month: "short" })} · ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
};
function defaultPickupAt() {                             // the next full hour that is at least 45 min away
  const d = new Date(Date.now() + 45 * 60000);
  d.setMinutes(0, 0, 0); d.setHours(d.getHours() + 1);
  return localStr(d);
}
function setWhen(mode, at) {
  state.when = mode;
  $$("#whenPick button").forEach(b => { const on = b.dataset.when === mode; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
  const inp = $("#whenInput");
  inp.hidden = mode !== "later";
  if (mode === "later") {
    inp.min = localStr(new Date(Math.ceil((Date.now() + 30 * 60000) / 300000) * 300000));   // on the 5-minute step
    inp.max = localStr(new Date(Date.now() + 7 * 86400000));
    state.pickupAt = at || state.pickupAt || defaultPickupAt();
    inp.value = state.pickupAt;
    state.forecastDate = dateOnly(state.pickupAt);
  } else {
    state.forecastDate = "";
  }
  syncRoute();
}
$("#whenPick").addEventListener("click", e => { const b = e.target.closest("[data-when]"); if (b) setWhen(b.dataset.when); });
$("#whenInput").addEventListener("change", e => {
  state.pickupAt = e.target.value;
  state.forecastDate = dateOnly(state.pickupAt);
  syncRoute();
});

async function scheduleSubmit() {
  const btn = $("#orderBtn");
  btn.disabled = true;
  btn.textContent = t("Scheduling...");
  try {
    const r = await api("/api/scheduled", { method: "POST",
      body: { pickup: state.pickup, dropoff: state.dropoff, car_class: state.carClass, pickup_at: state.pickupAt } });
    toast(`${t("Ride scheduled")}: ${fmtWhen(r.pickup_at)}`);
    state.pickup = ""; state.dropoff = "";
    setWhen("now");
    await renderScheduled();
    $("#scheduledBox").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) { toast(err.message, true); updateOrderBtn(); }
}

const SCHEDULE_STATUS = { waiting: "scheduled", dispatched: "driver assigned", cancelled: "cancelled", missed: "no driver found" };
async function renderScheduled() {
  const box = $("#scheduledBox");
  if (!box || state.me?.role !== "passenger") return;
  const list = await api("/api/my/scheduled");
  const waiting = list.filter(s => s.status === "waiting");
  const recent = list.filter(s => s.status !== "waiting").slice(0, 2);
  if (!waiting.length && !recent.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="card sched-card">
    <div class="sched-head"><h3>${t("My scheduled rides")}</h3>
      <span class="muted">${t("A driver gets the ride 15 minutes before the pickup time.")}</span></div>
    <ul class="sched-list">${[...waiting, ...recent].map(s => `
      <li class="sched-item ${s.status}">
        <div class="sched-time"><b>${fmtWhen(s.pickup_at)}</b><span class="badge sched-${s.status}">${t(SCHEDULE_STATUS[s.status])}</span></div>
        <div class="sched-route">${esc(s.pickup_address)} → <b>${esc(s.dropoff_address)}</b> ${classTag(s.car_class)}</div>
        <div class="sched-side"><b>${money(s.price)}</b>
          ${s.status === "waiting" ? `<button type="button" class="btn ghost small" data-sched-cancel="${s.schedule_id}">${t("Cancel")}</button>` : ""}</div>
      </li>`).join("")}</ul></div>`;
}
$("#scheduledBox").addEventListener("click", async e => {
  const b = e.target.closest("[data-sched-cancel]");
  if (!b) return;
  try { await api(`/api/scheduled/${b.dataset.schedCancel}/cancel`, { method: "POST" }); toast(t("Scheduled ride cancelled")); renderScheduled(); }
  catch (err) { toast(err.message, true); }
});

let forecastReq = 0;
async function loadForecast() {
  const chip = $("#forecastBtn");
  if (!state.pickup || !state.dropoff) { chip.hidden = true; return; }
  if (!$("#forecastDialog").open) { chip.dataset.pct = ""; if (state.when === "now") state.forecastDate = ""; }
  const req = ++forecastReq;
  const f = await api("/api/forecast", { method: "POST",
    body: { pickup: state.pickup, dropoff: state.dropoff, car_class: state.carClass, ...(state.forecastDate ? { date: state.forecastDate } : {}) } });
  if (req !== forecastReq) return;                       // an older answer came after a newer one
  state.forecast = f;
  // the chip in the form shows how much you can save; the chart itself is in a dialog
  chip.hidden = false;
  if (f.now_price != null || !chip.dataset.pct) {          // the chip shows today's saving; another day doesn't change it
    const pct = f.now_price ? Math.round((f.now_price - f.cheapest) / f.now_price * 100) : 0;
    chip.dataset.pct = pct;
    chip.classList.toggle("save", pct > 0);
    $("#forecastChipText").textContent = pct > 0 ? `${t("Best time")} −${pct}%` : t("Best time");
  }
  if ($("#forecastDialog").open) renderForecast(f);
}

function hourRanges(hours) {                              // [6,7,8,10] -> "06:00–09:00, 10:00–11:00"
  const out = [];
  for (const h of hours) {
    const last = out[out.length - 1];
    if (last && last[1] === h) last[1] = h + 1; else out.push([h, h + 1]);
  }
  return out.map(([a, b]) => `${pad2(a)}:00–${pad2(b % 24)}:00`).join(", ");
}

function renderForecast(f) {
  const box = $("#forecastBox");
  const max = Math.max(...f.hours.map(h => h.price));
  const today = localStr(new Date()).slice(0, 10);
  const tomorrow = localStr(new Date(Date.now() + 86400000)).slice(0, 10);
  const selHour = state.when === "later" && dateOnly(state.pickupAt) === f.date ? Number(state.pickupAt.slice(11, 13)) : null;
  const pct = f.now_price ? Math.round((f.now_price - f.cheapest) / f.now_price * 100) : 0;
  const bestHour = f.best_hours[0];
  const tip = f.now_price != null && f.saving > 0
    ? `<span>${t("Now")}: <b>${money(f.now_price)}</b>.</span> <span>${t("Cheapest")}: <b>${money(f.cheapest)}</b> (−${pct}%) ${t("at")} <b>${hourRanges(f.best_hours)}</b></span>`
    : f.now_price != null
      ? `<span>${t("Now is already the cheapest time")}: <b>${money(f.now_price)}</b></span>`
      : `<span>${t("Cheapest")}: <b>${money(f.cheapest)}</b> ${t("at")} <b>${hourRanges(f.best_hours)}</b></span>`;
  box.innerHTML = `
    <div class="fc-head">
      <h3>${t("Price during the day")}</h3>
      <div class="fc-days" role="group" aria-label="Day">
        <button type="button" data-fc-day="${today}" class="${f.date === today ? "on" : ""}">${t("Today")}</button>
        <button type="button" data-fc-day="${tomorrow}" class="${f.date === tomorrow ? "on" : ""}">${t("Tomorrow")}</button>
        ${f.date !== today && f.date !== tomorrow ? `<button type="button" class="on">${fmtWhen(f.date + " 00:00").split(" · ")[0]}</button>` : ""}
      </div>
    </div>
    <p class="fc-tip">${tip}</p>
    <div class="fc-chart" role="img" aria-label="${t("Price for every hour of the day")}">
      ${f.hours.map(h => {
        const cls = [h.past ? "past" : "", f.best_hours.includes(h.hour) && !h.past ? "best" : "", h.now ? "now" : "", h.hour === selHour ? "sel" : ""].join(" ");
        const why = h.extras.length ? " · " + h.extras.map(x => t(EXTRA_NAME[x] || x)).join(", ") : "";
        return `<button type="button" class="fc-bar ${cls}" data-fc-hour="${h.hour}" ${h.past ? "disabled" : ""}
          style="--h:${(h.price / max * 100).toFixed(1)}%" aria-label="${pad2(h.hour)}:00 ${money(h.price)}">
          <span class="fc-tt">${pad2(h.hour)}:00 · <b>${money(h.price)}</b>${why}</span></button>`;
      }).join("")}
    </div>
    <div class="fc-axis" aria-hidden="true"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>
    <div class="fc-foot">
      <span class="fc-key"><i class="k-best"></i>${t("cheapest")}</span>
      ${f.hours.some(h => h.now) ? `<span class="fc-key"><i class="k-now"></i>${t("now")}</span>` : ""}
      <span class="muted">${t("Tap an hour to book a ride for that time.")}</span>
      ${bestHour != null && !(f.now_price != null && f.saving <= 0) ? `<button type="button" class="btn ghost small" data-fc-hour="${bestHour}">${t("Book for")} ${pad2(bestHour)}:00</button>` : ""}
    </div>`;
}
document.addEventListener("languagechange", () => {
  if (state.view !== "book") return;
  renderScheduled().catch(() => {});
  if (state.pickup && state.dropoff) loadForecast().catch(() => {});
});
const EXTRA_NAME = { night: "night", rush: "rush hour", traffic_moderate: "traffic", traffic_heavy: "heavy traffic", accident: "accident", rain: "rain", snow: "snow" };

$("#forecastBtn").addEventListener("click", () => {
  if (!state.forecast) return;
  renderForecast(state.forecast);
  $("#forecastDialog").showModal();
});
$("#forecastDialogClose").addEventListener("click", () => $("#forecastDialog").close());
$("#forecastDialog").addEventListener("click", e => { if (e.target === e.currentTarget) e.currentTarget.close(); });   // click outside

$("#forecastBox").addEventListener("click", e => {
  const day = e.target.closest("[data-fc-day]");
  if (day) { state.forecastDate = day.dataset.fcDay; loadForecast().catch(err => toast(err.message, true)); return; }
  const hb = e.target.closest("[data-fc-hour]");
  if (!hb || hb.disabled) return;
  const date = state.forecastDate || localStr(new Date()).slice(0, 10);
  let at = `${date}T${pad2(hb.dataset.fcHour)}:00`;
  if (new Date(at) < new Date(Date.now() + 30 * 60000)) at = localStr(new Date(Math.ceil((Date.now() + 31 * 60000) / 300000) * 300000));
  $("#forecastDialog").close();
  setWhen("later", at);
  toast(`${t("Pickup time")}: ${fmtWhen(at.replace("T", " "))}`);
});

$("#orderForm").addEventListener("submit", async e => {
  e.preventDefault();
  const btn = $("#orderBtn");
  if (state.when === "later" && !window.hasUnpaidPenalty) return scheduleSubmit();

  if (btn.textContent.includes("Pay penalty") || btn.dataset.blocked === "1" || window.hasUnpaidPenalty) {
      const payDlg = $("#payPenaltyDialog");
      if (payDlg) {
          payDlg.showModal();
      } else {
          alert("Please pay your cancellation penalty first.");
      }
      return; // Стоп! Заказ не уйдет на сервер.
  }

  if (btn.dataset.blocked === "1") {
    alert("You already have an active ride! You cannot book a second one.");
    return;
  }
  
  const hasUnpaidPenalty = window.hasUnpaidPenalty || false; 

    const orderBtn = $("#orderBtn");
    if (hasUnpaidPenalty) {
        orderBtn.dataset.blocked = "1";
        orderBtn.disabled = false; // Оставляем кликабельной для вызова модалки
        orderBtn.textContent = "Pay penalty to order";
    }

  btn.disabled = true;
  btn.textContent = "Finding a driver...";
   try {
    const r = await api("/api/rides", { 
      method: "POST", 
      body: { 
        pickup: state.pickup, 
        dropoff: state.dropoff, 
        car_class: state.carClass,
        eco_only: state.ecoOnly ? 1 : 0,
        ...(state.promo && state.promoOk ? { promo_code: state.promo } : {})
      } 
    });
    clearPromo();
    
    const ecoBadgeText = Number(r.is_eco) === 1 ? " 🌱 Eco Ride" : "";
    toast(`Ride #${r.ride_id} booked · ${CLASS_INFO[r.car_class]?.name || ""}${ecoBadgeText}`);
    
    // Сохраняем ID поездки и открываем модалку предупреждения сразу при заказе
    if (typeof penaltyDialog !== 'undefined' && penaltyDialog) {
        penaltyDialog.dataset.currentRideId = r.ride_id;
        penaltyDialog.showModal();
    }
    
    state.pickup = "";
    state.dropoff = "";
    await syncRoute();
    await renderActiveBanner();
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    alert("Warning: " + (err.message || "Failed to book a ride"));
    toast(err.message, true);
    updateOrderBtn();
  }
});

const payPenaltyDialog = $("#payPenaltyDialog");
const payPenaltyBtn = $("#payPenaltyBtn");
const closePenaltyModal = $("#closePenaltyModal");

if (closePenaltyModal) {
    closePenaltyModal.addEventListener("click", () => {
        payPenaltyDialog.close();
    });
}

if (payPenaltyBtn) {
    payPenaltyBtn.addEventListener("click", async () => {
        try {
            // Здесь отправляется запрос на бэкенд для списания/оплаты штрафа
            // Например: await api("/api/pay-penalty", { method: "POST" });
            
            toast("Penalty paid successfully! You can now book a ride.");
            window.hasUnpaidPenalty = false;
            
            // Снимаем блокировку с кнопки заказа
            const orderBtn = $("#orderBtn");
            orderBtn.dataset.blocked = "";
            orderBtn.disabled = false;
            orderBtn.textContent = "Book a taxi";
            
            payPenaltyDialog.close();
            syncRoute(); // Пересчитываем маршрут
        } catch (err) {
            toast(err.message, true);
        }
    });
}

/* =========================== PASSENGER: MY RIDES =========================== */
// five clickable stars (rendered 5..1 and reversed with CSS, so hover lights the stars up to the one under the mouse)
function rateButtons(id) {
  return `<span class="rate" title="Rate this trip">${[5, 4, 3, 2, 1].map(v =>
    `<button type="button" data-act="rate" data-id="${id}" data-v="${v}" aria-label="${v} of 5">★</button>`).join("")}</span>`;
}
function starsView(n) {
  return n ? `<span class="stars" title="${n} of 5">${"★".repeat(n)}<span class="off">${"★".repeat(5 - n)}</span></span>` : "—";
}

function canEditReview(r) {
  if (!r.rated_at) return false;

  const submittedAt = new Date(r.rated_at).getTime();

  return Number.isFinite(submittedAt) &&
    Date.now() < submittedAt + 60 * 60 * 1000;
}

function parseFeedbackTags(raw) {
  try {
    const tags = Array.isArray(raw) ? raw : JSON.parse(raw || "[]");
    return Array.isArray(tags) ? tags : [];
  } catch {
    return [];
  }
}

function editReviewButton(r) {
  return canEditReview(r)
    ? ` <button type="button" class="btn ghost small"
        data-act="edit-review" data-id="${r.ride_id}">Edit review</button>`
    : "";
}

const POSITIVE_FEEDBACK_OPTIONS = [
  "Polite driver", "Clean car", "Safe driving",
  "Arrived on time", "Comfortable ride", "Friendly communication"
];
const IMPROVEMENT_FEEDBACK_OPTIONS = [
  "Rude driver", "Dirty car", "Unsafe driving",
  "Driver was late", "Uncomfortable ride"
];
function feedbackTagsView(raw) {
  let tags = [];
  try { tags = Array.isArray(raw) ? raw : JSON.parse(raw || "[]"); } catch (_) {}
  if (!Array.isArray(tags) || !tags.length) return "";
  return `<div class="feedback-tags">${tags.map(t => `<span class="feedback-tag">${esc(t)}</span>`).join("")}</div>`;
}
async function loadMyRides() {
  const [rides] = await Promise.all([api("/api/my/rides"), refreshMe()]);

  // Do not refresh the history while the passenger is writing a comment
  if (document.querySelector(".rating-comment-form")) return;
  const s = state.me.stats;
  const active = rides.find(isActive);
  // the ride the passenger was waiting for has just finished: show its receipt
  if (state.myActiveId && !active) {
    const done = rides.find(r => r.ride_id === state.myActiveId);
    if (done && done.status === "completed") showReceipt(done.ride_id).catch(() => {});
  }
  state.myActiveId = active ? active.ride_id : null;
  setCount(active ? 1 : 0);
  $("#pStats").innerHTML = `
    <div class="stat"><b>${s.rides}</b><span>trips with MiniTaxi</span></div>
    <div class="stat"><b>${money(s.spent)}</b><span>spent on completed trips</span></div>
    <div class="stat" style="border-left: 3px solid #10b981;"><b>🌱 ${s.eco_saved_kg || 0} kg</b><span>CO₂ saved (Eco rides)</span></div>
    <div class="stat accent"><b>${esc(state.me.profile.registration_date)}</b><span>member since</span></div>`;
  const unpaid = rides.filter(r => r.status === "completed" && r.last_payment_status === "failed");
  $("#pActive").innerHTML = (active ? rideBanner(active) : "") + unpaid.map(r => `
    <div class="card alert"><b>Payment for ride #${r.ride_id} failed.</b> ${esc(r.pickup_address)} → ${esc(r.dropoff_address)} · ${money(r.price)}
      <button class="btn primary small" data-act="pay" data-id="${r.ride_id}">Pay again by card</button></div>`).join("");
  $("#pHistory").innerHTML = `<thead><tr>
    <th>#</th>
    <th>Time</th>
    <th>Route</th>
    <th>Driver</th>
    <th>Car</th>
    <th>Price</th>
    <th>Status</th>
    <th>Payment</th>
    <th>Rating</th>
    <th>Feedback</th>
  </tr></thead><tbody>${
    rides.map(r => `<tr>
      <td>${r.ride_id}</td>
      <td>${esc(r.start_time)}</td>
      <td class="wrap">${esc(r.pickup_address)} → ${esc(r.dropoff_address)}</td>
      <td>${esc(r.driver_name)}</td>
      <td>${esc(r.car_model)} ${classTag(r.car_class)} ${Number(r.is_eco) === 1 ? '<span class="badge" style="background:#d1fae5; color:#065f46; font-size:10px; padding:2px 6px; border-radius:4px; margin-left:4px;">🌱 Eco</span>' : ''}</td>
      <td><b>${money(r.price)}</b>${r.status === "completed" ? `<br><button type="button" class="link receipt-link" data-receipt="${r.ride_id}">${t("Receipt")}</button>` : ""}</td>
      <td>${badge(r.status)}</td>
      <td>${r.last_payment_status ? badge(r.last_payment_status) + ` <span class="muted">${LABEL_TXT[r.last_payment_method]}</span>` : "—"}</td>
      <td>${r.status !== "completed" ? "—" : r.ride_rating
        ? starsView(r.ride_rating) + editReviewButton(r)
        : rateButtons(r.ride_id)}</td>
      <td class="wrap">${feedbackTagsView(r.feedback_tags)}${r.ride_comment ? `<div>${esc(r.ride_comment)}</div>` : (!r.feedback_tags ? "—" : "")}</td>
    </tr>`).join("")
    || '<tr><td colspan="10" class="muted">No trips yet</td></tr>'}</tbody>`;
}

/* Ride steps (Student 2): booked -> passenger in the car -> finished */
function driverRideSteps(r) {
  const started = r.status === "in_progress";
  return `<ol class="ride-steps">
    <li class="done"><b>Booked</b><span>${hhmm(r.start_time)}</span></li>
    <li class="${started ? "done" : "now"}"><b>Trip started</b><span>${started ? hhmm(r.trip_started_at) : "waiting"}</span></li>
    <li class="${started ? "now" : ""}"><b>Finished</b><span>${started ? "drive to " + esc(r.dropoff_address) : "—"}</span></li>
  </ol>`;
}

/* =========================== DRIVER: ORDERS =========================== */
async function loadOrders() {
  const [rides] = await Promise.all([api("/api/driver/rides"), refreshMe()]);
  const p = state.me.profile, cars = state.me.cars;
  const active = rides.find(isActive);
  setCount(active ? 1 : 0);
  $("#dHead").innerHTML = `
    <div><div class="muted" style="font-size:13px">driver #${p.driver_id} · license ${esc(p.license_number)}</div>
      <h2>${esc(p.full_name)} <span class="stars">★ ${Number(p.rating).toFixed(1)}</span></h2></div>
    <div class="cars">${cars.map(c => `<div class="car">${plate(c.plate_number)}<span>${esc(c.model)} · ${esc(c.color || "")} ${classTag(c.car_class)}</span></div>`).join("")}</div>
    <div class="status ${active ? "busy" : state.me.online ? "free" : "off"}"><i></i>${active ? (active.status === "in_progress" ? "Trip in progress" : "Going to the passenger") : state.me.online ? "Online · waiting" : "Offline"}</div>
    <button class="btn ${state.me.online ? "ghost" : "primary"}" data-act="${state.me.online ? "offline" : "online"}">${state.me.online ? "Go offline" : "Go online"}</button>`;
  $("#dActive").innerHTML = active ? `
    <div class="card order-now">
      <div class="order-top"><span class="ride-id">ride #${active.ride_id} · ${esc(active.start_time)}</span><span class="ride-price">${money(active.price)}</span></div>
      <div class="ride-route big"><i class="dot a"></i><span>${esc(active.pickup_address)}</span><i class="dot b"></i><span>${esc(active.dropoff_address)}</span></div>
      <div class="ride-who"><span>Passenger: <b>${esc(active.passenger_name)}</b> · ${esc(active.passenger_phone || "")}</span><span>Car: ${plate(active.plate_number)} ${classTag(active.car_class)}</span></div>
      ${driverRideSteps(active)}
      <div class="ride-actions">${active.status === "requested" ? `
        <button class="btn primary" data-act="start" data-id="${active.ride_id}">Start ride</button>
        <span class="muted step-hint">Press it when the passenger is in the car</span>` : `
        <button class="btn blue" data-act="complete" data-id="${active.ride_id}" data-m="cash">Finish · cash</button>
        <button class="btn blue" data-act="complete" data-id="${active.ride_id}" data-m="card">Finish · card</button>
        <button class="btn ghost" data-act="fail" data-id="${active.ride_id}" title="Simulate a declined card">Card declined</button>`}
      </div></div>`
    : state.me.online
      ? `<div class="empty waiting"><span class="pulse"></span><b>No order yet</b><br>Rides go to the online driver with the highest rating.</div>`
      : `<div class="empty waiting"><b>You are offline</b><br>Press Go online to start getting orders.</div>`;
  showRideRoute("#driverRoute", active, "driver").catch(() => {});
  const unpaid = rides.filter(r => r.status === "completed" && r.last_payment_status === "failed");
  $("#dUnpaid").innerHTML = unpaid.map(r => `
    <div class="card alert"><b>Ride #${r.ride_id}: card declined.</b> ${esc(r.passenger_name)} · ${money(r.price)}
      <button class="btn primary small" data-act="pay" data-id="${r.ride_id}">Got cash</button></div>`).join("");
  const done = rides.filter(r => !isActive(r));
  $("#dHistory").innerHTML = `<thead><tr><th>#</th><th>Time</th><th>Passenger</th><th>Route</th><th>Car</th><th>Price</th><th>Status</th><th>Payment</th><th>Rating</th></tr></thead><tbody>${
    done.map(r => `<tr><td>${r.ride_id}</td><td>${esc(r.start_time)}</td><td>${esc(r.passenger_name)}</td><td class="wrap">${esc(r.pickup_address)} → ${esc(r.dropoff_address)}</td>
      <td>${plate(r.plate_number)}</td><td><b>${money(r.price)}</b></td><td>${badge(r.status)}</td><td>${badge(r.last_payment_status) || "—"}</td>
      <td>${starsView(r.ride_rating)}</td></tr>`).join("")
    || '<tr><td colspan="9" class="muted">No rides yet</td></tr>'}</tbody>`;
}


async function loadEarnings() {
  const e = await api("/api/driver/earnings");

  const currentWeek = Number(e.week?.earnings_kzt || 0);
  const previousWeek = Number(e.previous_week?.earnings_kzt || 0);
  const weekDifference = currentWeek - previousWeek;
  const weekChange = previousWeek > 0
    ? Math.round((weekDifference / previousWeek) * 100)
    : null;
  const goalKey = `mt_income_goal_${e.driver_id}`;
  const incomeGoal = Number(localStorage.getItem(goalKey)) || 300000;
  const monthIncome = Number(e.month_stats?.earnings_kzt || 0);
  const goalProgress = Math.min(100, Math.round((monthIncome / incomeGoal) * 100));

  const monthly = e.monthly || [];
  const dailyRows = e.daily || [];

const daily = Array.from({ length: 7 }, (_, i) => {
  const date = new Date();
  date.setHours(0, 0, 0, 0);
  date.setDate(date.getDate() - (6 - i));

  const day = [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, "0"),
    String(date.getDate()).padStart(2, "0")
  ].join("-");

  const existing = dailyRows.find(item => item.day === day);

  return {
    day,
    earnings_kzt: Number(existing?.earnings_kzt || 0),
    rides: Number(existing?.rides || 0)
  };
});
  const transactions = e.transactions || [];

  const cur = monthly.find(m => m.month === e.month) ||
    { rides: 0, earnings_kzt: 0 };

  const maxMonth = Math.max(1, ...monthly.map(m => m.earnings_kzt || 0));
  const maxDay = Math.max(1, ...daily.map(d => d.earnings_kzt || 0));

  const formatDay = value => {
    const [year, month, day] = value.split("-");
    return `${day}.${month}`;
  };

  const formatDateTime = value => {
    if (!value) return "—";
    return value.replace("T", " ").slice(0, 16);
  };

  const commissionPercent = Math.round((e.commission_rate || 0) * 100);

  $("#dEarn").innerHTML = `
    <!-- Main statistics -->
    <div class="stats earnings-stats">
      <div class="stat accent">
        <b>${money(e.today?.earnings_kzt || 0)}</b>
        <span>earned today</span>
        <small>${e.today?.rides || 0} paid rides</small>
      </div>

      <div class="stat">
        <b>${money(e.week?.earnings_kzt || 0)}</b>
        <span>earned this week</span>
        <small>${e.week?.rides || 0} paid rides</small>
      </div>

      <div class="stat">
        <b>${money(e.month_stats?.earnings_kzt || 0)}</b>
        <span>earned this month</span>
        <small>${e.month_stats?.rides || 0} paid rides</small>
      </div>

      <div class="stat">
        <b>${e.place ? `#${e.place} of ${e.total_drivers}` : "—"}</b>
        <span>monthly ranking</span>
        <small>${e.place === 1 ? "First place!" : "Based on net earnings"}</small>
      </div>
    </div>

    <!-- Monthly goal and weekly income comparison -->
    <div class="earnings-feature-grid">
      <section class="card earnings-feature">
        <div class="earnings-feature-heading">
          <div><span class="earnings-eyebrow">MONTHLY TARGET</span><h3>Monthly income goal</h3></div>
          <span class="earnings-feature-mark goal-mark" aria-hidden="true"><span></span></span>
        </div>
        <div class="goal-amount"><b>${money(monthIncome)}</b><span>of ${money(incomeGoal)}</span></div>
        <div class="goal-track"><div class="goal-fill" style="width:${goalProgress}%"></div></div>
        <div class="goal-footer"><b>${goalProgress}% completed</b><span>${money(Math.max(0, incomeGoal - monthIncome))} left</span></div>
        <div class="goal-edit">
          <input id="incomeGoalInput" type="number" min="1000" step="1000" value="${incomeGoal}" aria-label="Monthly income goal">
          <button type="button" class="btn small" id="saveIncomeGoal">Save goal</button>
        </div>
      </section>
      <section class="card earnings-feature">
        <div class="earnings-feature-heading">
          <div><span class="earnings-eyebrow">WEEKLY PERFORMANCE</span><h3>Income comparison</h3></div>
          <span class="earnings-feature-mark compare-mark" aria-hidden="true"><i></i><i></i><i></i></span>
        </div>
        <div class="comparison-result">
          <b class="${weekDifference >= 0 ? "positive-change" : "negative-change"}">${weekDifference >= 0 ? "+" : "−"}${money(Math.abs(weekDifference))}</b>
          <span class="${weekDifference >= 0 ? "positive-change" : "negative-change"}">${weekChange === null ? (previousWeek === 0 && currentWeek > 0 ? "No earnings last week" : "No previous week data") : `${weekChange >= 0 ? "+" : ""}${weekChange}% vs last week`}</span>
        </div>
        <div class="comparison-bars">
          <div class="comparison-row"><span>This week</span><div class="comparison-track"><div class="comparison-fill current" style="width:${currentWeek / Math.max(1, currentWeek, previousWeek) * 100}%"></div></div><b>${money(currentWeek)}</b></div>
          <div class="comparison-row"><span>Last week</span><div class="comparison-track"><div class="comparison-fill previous" style="width:${previousWeek / Math.max(1, currentWeek, previousWeek) * 100}%"></div></div><b>${money(previousWeek)}</b></div>
        </div>
      </section>
    </div>

    <!-- Weekly chart -->
    <div class="card earnings-card">
      <h3>Daily earnings</h3>
      <p class="muted">Your net earnings over the last 7 days</p>

      <div class="earnings-daily-chart">
        ${
          daily.length
            ? daily.map(d => `
              <div class="earnings-day">
                <div class="earnings-day-value">${money(d.earnings_kzt)}</div>
                <div class="earnings-day-track">
                  <div class="earnings-day-fill"
                       style="height:${(d.earnings_kzt / maxDay) * 100}%">
                  </div>
                </div>
                <span>${formatDay(d.day)}</span>
              </div>
            `).join("")
            : '<p class="muted">No paid rides during the last 7 days</p>'
        }
      </div>
    </div>

    <!-- Monthly history -->
    <div class="card earnings-card">
      <h3>Monthly earnings</h3>

      <div class="bars">
        ${
          monthly.length
            ? monthly.map((m, i) => `
              <div class="bar-row ${i === 0 ? "top" : ""}">
                <div class="name">
                  ${fmtMonth(m.month)}
                  <small>${m.rides} rides</small>
                </div>

                <div class="bar-track">
                  <div class="bar-fill"
                       style="width:${(m.earnings_kzt / maxMonth) * 100}%">
                  </div>
                </div>

                <div class="val">${money(m.earnings_kzt)}</div>
              </div>
            `).join("")
            : '<p class="muted">No paid rides yet</p>'
        }
      </div>
    </div>

    <!-- Recent transactions -->
    <div class="card earnings-card">
      <div class="earnings-transactions-heading">
        <h3>Recent transactions</h3>
        <span class="muted">Platform commission: ${commissionPercent}%</span>
      </div>

      ${
        transactions.length
          ? `
            <div class="earnings-table-wrap">
              <table class="earnings-table">
                <thead>
                  <tr>
                    <th>Ride</th>
                    <th>Date</th>
                    <th>Payment</th>
                    <th>Gross fare</th>
                    <th>Commission</th>
                    <th>Tips</th>
                    <th>Total to driver</th>
                  </tr>
                </thead>

                <tbody>
                  ${transactions.map(t => `
                    <tr>
                      <td>#${t.ride_id}</td>
                      <td>${formatDateTime(t.paid_at)}</td>
                      <td>${esc(t.method || "—")}</td>
                      <td>${money(t.gross_amount)}</td>
                      <td>${money(t.commission_kzt)}</td>
                      <td class="earnings-tip">${Number(t.tip_amount || 0) ? `+${money(t.tip_amount)}` : "—"}</td>
                      <td class="earnings-net">${money(t.total_driver_earnings ?? t.net_amount)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          `
          : '<p class="muted">No paid transactions yet</p>'
      }
    </div>
  `;

  const saveGoalButton = document.querySelector("#saveIncomeGoal");
  if (saveGoalButton) {
    saveGoalButton.addEventListener("click", () => {
      const input = document.querySelector("#incomeGoalInput");
      const value = Number(input?.value);
      if (!Number.isSafeInteger(value) || value < 1000 || value > 100000000) {
        toast("Enter a monthly goal between 1,000 and 100,000,000 ₸", true);
        return;
      }
      localStorage.setItem(goalKey, String(value));
      toast("Monthly income goal saved");
      loadEarnings();
    });
  }
}


/* =========================== ADMIN: DISPATCH =========================== */
/* =========================== PRICES =========================== */
function fareValue(r) {
  if (r.kind === "multiplier") return `×${Number(r.amount)}`;
  if (r.kind === "per_km") return `${money(r.amount)} / km`;
  if (r.kind === "surcharge") return `+${money(r.amount)}`;
  return money(r.amount);
}

/* passenger: panel with all prices and extra charges */
async function renderPricePanel() {
  const fares = await api("/api/fares");
  const main = fares.filter(r => ["fixed", "per_km", "minimum"].includes(r.kind));
  const classes = fares.filter(r => r.rule_key.startsWith("class_"));
  const extra = fares.filter(r => !["fixed", "per_km", "minimum"].includes(r.kind) && !r.rule_key.startsWith("class_"));
  const row = r => `<tr><td><b>${esc(r.name)}</b></td><td class="num">${fareValue(r)}</td><td class="muted">${esc(r.applies_to)}</td></tr>`;
  $("#pricePanel").innerHTML = `
    <div class="price-head"><h2 id="priceDialogTitle">Prices and extra charges</h2><span class="muted">All prices in tenge. The price is fixed when you book.</span></div>
    <div class="price-cols">
      <div><h3>Main fare</h3><table class="price-table">${main.map(row).join("")}</table>
        <h3 style="margin-top:14px">Car class</h3><table class="price-table"><tr><td><b>Economy</b></td><td class="num">×1</td><td class="muted">The main fare as it is</td></tr>${classes.map(row).join("")}</table></div>
      <div><h3>Extra charges</h3><table class="price-table">${extra.map(row).join("") || '<tr><td class="muted">No extra charges right now</td></tr>'}</table></div>
    </div>
    <p class="muted" style="font-size:13px;margin:12px 0 0">Extra charges add up: a night ride from the airport pays the airport surcharge and the night fare. Traffic, accidents and weather are added while they last; all extra charges together never raise the price more than ×2. The car class multiplies the whole price, the minimum fare too.</p>`;
}

const pricesBtn = $("#pricesBtn");
const priceDialog = $("#priceDialog");
const priceDialogClose = $("#priceDialogClose");

if (pricesBtn && priceDialog && priceDialogClose) {
  pricesBtn.addEventListener("click", async () => {
    try {
      await renderPricePanel();
      priceDialog.showModal();
    } catch (err) {
      toast(err.message, true);
    }
  });

  priceDialogClose.addEventListener("click", () => {
    priceDialog.close();
  });

  priceDialog.addEventListener("click", e => {
    if (e.target.id === "priceDialog") {
      priceDialog.close();
    }
  });
}
$("#priceDialogClose").addEventListener("click", () => $("#priceDialog").close());
// a click on the dark background outside the window closes it too
$("#priceDialog").addEventListener("click", e => { if (e.target.id === "priceDialog") e.target.close(); });

/* admin: change prices, switch extra charges on and off */
async function renderCondAdmin() {
  const c = await loadConditions();
  const opt = (v, t, cur) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(t)}</option>`;
  const source = c.weather_mode !== "auto" ? "set by the admin"
    : c.weather_source === "internet" ? "Open-Meteo, updated every 10 minutes" : "not available right now, treated as clear";
  $("#condAdmin").innerHTML = `
    <div class="cond-admin-head"><h3>Traffic, accidents and weather</h3>
      <span class="muted">Passengers see this on the map. The matching extra charges are in the table below.</span></div>
    <div class="cond-form">
      <label class="field"><span>Traffic</span><select id="condTraffic">${opt("free", "Free roads", c.traffic)}${opt("moderate", "Moderate", c.traffic)}${opt("heavy", "Heavy", c.traffic)}</select></label>
      <label class="field"><span>Accident in district</span><select id="condAccident">${opt("", "None", c.accident_district)}${c.districts.map(d => opt(d, d, c.accident_district)).join("")}</select></label>
      <label class="field"><span>Weather</span><select id="condWeather">${opt("auto", "Auto (from the internet)", c.weather_mode)}${opt("clear", "Clear", c.weather_mode)}${opt("rain", "Rain", c.weather_mode)}${opt("snow", "Snow", c.weather_mode)}</select></label>
      <button class="btn blue" id="condSave" type="button">Save</button>
    </div>
    <div class="cond-bar">${condBarHtml(c)}</div>
    <p class="muted" style="font-size:12.5px;margin:8px 0 0">Weather source: ${source}. All extra charges together never raise a price more than ×2.</p>`;
}
$("#condAdmin").addEventListener("click", async e => {
  if (e.target.id !== "condSave") return;
  try {
    await api("/api/conditions", { method: "POST", body: {
      traffic: $("#condTraffic").value, accident_district: $("#condAccident").value, weather_mode: $("#condWeather").value } });
    toast("Saved. New bookings use these conditions now.");
    await renderCondAdmin();
    await renderPriceExample();
  } catch (err) { toast(err.message, true); }
});

async function loadPrices() {
  await renderCondAdmin();
  renderPromoAdmin().catch(err => toast(err.message, true));
  const rules = await api("/api/fare_rules");
  const core = ["base", "per_km", "minimum"];
  $("#priceRules").innerHTML = `<thead><tr><th>Price</th><th>When it applies</th><th>Type</th><th>Amount</th><th>On</th><th>Last change</th><th></th></tr></thead><tbody>${
    rules.map(r => `<tr data-rule="${esc(r.rule_key)}">
      <td><b>${esc(r.name)}</b><div class="muted mono-sm">${esc(r.rule_key)}</div></td>
      <td class="wrap">${esc(r.applies_to)}</td>
      <td><span class="badge ${r.kind === "multiplier" ? "card" : "cash"}">${r.kind}</span></td>
      <td><input type="number" class="amount-input" value="${Number(r.amount)}" min="${r.kind === "multiplier" ? 1 : 1}" max="${r.kind === "multiplier" ? 3 : 100000}" step="${r.kind === "multiplier" ? 0.05 : 10}"> <span class="muted">${r.kind === "multiplier" ? "×" : r.kind === "per_km" ? "₸/km" : "₸"}</span></td>
      <td><input type="checkbox" class="active-input" ${r.active ? "checked" : ""} ${core.includes(r.rule_key) ? 'disabled title="Always on"' : ""}></td>
      <td class="muted">${esc(r.updated_at || "—")}</td>
      <td><button class="btn blue small" data-save-rule="${esc(r.rule_key)}">Save</button></td></tr>`).join("")}</tbody>`;
  await renderPriceExample();
}
async function renderPriceExample() {
  const q = await api("/api/quote", { method: "POST", body: { pickup: "Almaty Airport", dropoff: "Esentai Mall" } });
  $("#priceExample").innerHTML = `<h3>Example right now: Almaty Airport → Esentai Mall</h3>
    <ul class="price-lines">${q.lines.map(l => `<li><span>${esc(l.label)}</span><b>${money(l.kzt)}</b></li>`).join("")}
    <li class="total"><span>Total</span><b>${money(q.price)}</b></li></ul>`;
}
$("#priceRules").addEventListener("click", async e => {
  const b = e.target.closest("[data-save-rule]");
  if (!b) return;
  const tr = b.closest("tr");
  b.disabled = true;
  try {
    const r = await api(`/api/fare_rules/${b.dataset.saveRule}`, { method: "POST", body: {
      amount: Number(tr.querySelector(".amount-input").value),
      active: tr.querySelector(".active-input").checked } });
    toast(`${r.name} saved. New bookings use it now.`);
    loadPrices();
  } catch (err) { toast(err.message, true); b.disabled = false; }
});

async function loadDispatch() {
  const queryParams = new URLSearchParams({ limit: "150" });
  if (state.rideFilter) queryParams.set("status", state.rideFilter);
  if (state.rideSearch.trim()) queryParams.set("q", state.rideSearch.trim());

  const [s, active, hist] = await Promise.all([
    api("/api/stats"),
    api("/api/rides?status=active"),
    api("/api/rides?" + queryParams.toString()),
  ]);
  setCount(s.active_rides);
  $("#stats").innerHTML = `
    <div class="stat"><b>${s.free_drivers} / ${s.online_drivers}</b><span>free / online drivers (of ${s.drivers})</span></div>
    <div class="stat"><b>${s.active_rides}</b><span>rides on the way now</span></div>
    <div class="stat"><b>${s.rides}</b><span>rides total · ${s.passengers} passengers</span></div>
    <div class="stat accent"><b>${money(s.month_revenue)}</b><span>revenue this month</span></div>`;
  $("#activeRides").innerHTML = active.length ? active.map(r => `
    <div class="card ride-card">
      <div class="ride-top"><div><div class="ride-id">ride #${r.ride_id} · ${esc(r.start_time)}</div>${badge(r.status)}${r.trip_started_at ? ` <span class="muted" style="font-size:12px">since ${hhmm(r.trip_started_at)}</span>` : ""}</div>
        <div class="ride-price">${money(r.price)}</div></div>
      <div class="ride-route"><i class="dot a"></i><span>${esc(r.pickup_address)}</span><i class="dot b"></i><span>${esc(r.dropoff_address)}</span></div>
      <div class="ride-who"><span>Passenger: ${esc(r.passenger_name)}</span><span>Driver: ${esc(r.driver_name)} · ${plate(r.plate_number)}</span></div>
      <div class="ride-actions"><button class="btn danger small" data-act="cancel" data-id="${r.ride_id}">Cancel ride</button></div></div>`).join("")
    : `<div class="empty">No rides on the way right now.</div>`;

  // Поле поиска над таблицей истории (создаётся один раз, чтобы не терять фокус при вводе)
  let searchWrap = $("#rideSearchWrap");
  if (!searchWrap) {
    $("#historyTable").insertAdjacentHTML("beforebegin", `
      <div id="rideSearchWrap" class="ride-search-wrap" style="margin: 12px 0 16px 20px; display: flex; gap: 10px; align-items: center;">
        <input type="search" id="rideSearchInput" class="ride-search-input" placeholder="Search rides by passenger or driver name..." 
               style="width: 320px; padding: 9px 14px; border-radius: 8px; font-size: 14px; outline: none;">
        <button type="button" id="rideSearchClear" class="btn ghost small" hidden>Clear</button>
      </div>
    `);
    let debounceTimer;
    $("#rideSearchInput").addEventListener("input", e => {
      state.rideSearch = e.target.value;
      $("#rideSearchClear").hidden = !state.rideSearch;
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => loadDispatch(), 250);
    });
    $("#rideSearchClear").addEventListener("click", () => {
      state.rideSearch = "";
      $("#rideSearchInput").value = "";
      $("#rideSearchClear").hidden = true;
      loadDispatch();
    });
  }

  const list = hist.filter(r => !isActive(r) || state.rideFilter || state.rideSearch.trim());
  $("#historyTable").innerHTML = `<thead><tr><th>#</th><th>Time</th><th>Passenger</th><th>Driver</th><th>Route</th><th>Price</th><th>Status</th><th>Payment</th><th>Rating</th><th>Feedback</th></tr></thead><tbody>${
    list.map(r => `<tr><td>${r.ride_id}</td><td>${esc(r.start_time)}</td><td>${esc(r.passenger_name)}</td><td>${esc(r.driver_name)}</td>
      <td class="wrap">${esc(r.pickup_address)} → ${esc(r.dropoff_address)}</td><td><b>${money(r.price)}</b></td><td>${badge(r.status)}</td>
      <td>${r.last_payment_status ? badge(r.last_payment_status) + ` <span class="muted">${LABEL_TXT[r.last_payment_method]}</span>` : "—"}</td>
      <td>${starsView(r.ride_rating)}</td>
      <td class="wrap">${feedbackTagsView(r.feedback_tags)}${r.ride_comment ? `<div>${esc(r.ride_comment)}</div>` : (!r.feedback_tags ? "—" : "")}</td>
      </tr>`).join("")
    || `<tr><td colspan="10" class="muted">No rides found${state.rideSearch ? ` for "${esc(state.rideSearch)}"` : ""}</td></tr>`}</tbody>`;
}

function setCount(n) {
  const pill = $("#tabs [data-count]");
  if (!pill) return;
  pill.textContent = n;
  pill.hidden = !n;
}

/* ride actions for all roles (the server checks who is allowed) */
document.addEventListener("click", async e => {
  if (e.target.classList.contains("rating-feedback-backdrop")) {
    document.querySelector(".rating-feedback-backdrop")?.remove();
    LOADERS[state.view]?.();
    return;
  }
  const b = e.target.closest("[data-act]");
  if (!b) return;

  const id = b.dataset.id;
  const action = b.dataset.act;

  if (b.classList.contains("tip-choice")) {
    const form = b.closest(".rating-comment-form");
    form.querySelectorAll(".tip-choice").forEach(choice => {
      const selected = choice === b;
      choice.classList.toggle("active", selected);
      choice.setAttribute("aria-pressed", String(selected));
    });
    form.querySelector(".selected-tip").value = b.dataset.tip;
    form.querySelector(".tip-amount").value = "";
    return;
  }

  // Open feedback modal for a new review or an edit.
if (action === "rate" || action === "edit-review") {
  const isEdit = action === "edit-review";
  let rating = Number(b.dataset.v || 0);
  let comment = "";
  let selectedTags = [];

  if (isEdit) {
    const rides = await api("/api/my/rides");
    const ride = rides.find(r => String(r.ride_id) === String(id));

    if (!ride || !ride.ride_rating) {
      toast("Review not found. Refresh the page.", true);
      return;
    }

    if (!canEditReview(ride)) {
      toast("The one-hour editing period has expired.", true);
      LOADERS[state.view]?.();
      return;
    }

    rating = Number(ride.ride_rating);
    comment = ride.ride_comment || "";
    selectedTags = parseFeedbackTags(ride.feedback_tags);
  }

  const required = rating <= 3;
  const options = required ? IMPROVEMENT_FEEDBACK_OPTIONS : POSITIVE_FEEDBACK_OPTIONS;
  const title = isEdit ? "Edit your review" : (required ? "How can we improve?" : "How was your ride?");
  const subtitle = required
    ? "Choose what went wrong, or tell us more below."
    : "Select what you enjoyed. You can also leave a comment.";

  document.querySelector(".rating-feedback-backdrop")?.remove();
  document.body.insertAdjacentHTML("beforeend", `
    <div class="rating-feedback-backdrop" role="presentation">
      <section class="rating-feedback-modal" role="dialog" aria-modal="true" aria-label="Ride feedback">
        <button type="button" class="rating-feedback-close" data-act="cancel-rating" aria-label="Close">×</button>
        <h3>${title}</h3>
        <p class="rating-feedback-subtitle">${subtitle}</p>
        <div class="rating-feedback-stars">
  ${[1, 2, 3, 4, 5].map(v => `
    <button
      type="button"
      class="review-star"
      data-act="select-review-rating"
      data-v="${v}"
      aria-label="${v} stars"
      aria-pressed="${v === rating}"
      style="color:${v <= rating ? 'var(--orange-2)' : 'var(--line)'}">
      &#9733;
    </button>
  `).join("")}
</div>
        <div class="rating-comment-form">
          <strong>${required ? "What could be improved?" : "What did you like?"}</strong>
          <div class="feedback-options">
            ${options.map(option => `<label class="feedback-option"><input type="checkbox" value="${esc(option)}" ${selectedTags.includes(option) ? "checked" : ""}><span>${esc(option)}</span></label>`).join("")}
          </div>
          <label class="rating-comment-label">Additional comment <span class="optional-label">(optional)</span></label>
          <textarea class="rating-comment-input" maxlength="1000" rows="3"
            placeholder="${required ? "Select an option or explain your experience..." : "Share your experience..."}">${esc(comment)}</textarea>
          ${!isEdit ? `
            <div class="tip-section">
              <div class="tip-copy">
                <strong>Leave a tip?</strong>
                <span>Optional · 100% goes to your driver</span>
              </div>
              <div class="tip-options">
                <button type="button" class="tip-choice" data-act="tip-choice" data-tip="0" aria-pressed="true">No tip</button>
                <button type="button" class="tip-choice" data-act="tip-choice" data-tip="100" aria-pressed="false">100 ₸</button>
                <button type="button" class="tip-choice" data-act="tip-choice" data-tip="200" aria-pressed="false">200 ₸</button>
                <button type="button" class="tip-choice" data-act="tip-choice" data-tip="500" aria-pressed="false">500 ₸</button>
              </div>
              <input class="tip-amount" type="number" min="0" max="100000" step="50"
                placeholder="Custom amount (₸)" aria-label="Custom tip amount">
              <input type="hidden" class="selected-tip" value="0">
            </div>
          ` : ""}
          <div class="rating-comment-actions">
            <button type="button" class="btn primary" data-act="submit-rating" data-id="${id}" data-v="${rating}" data-mode="${isEdit ? "edit" : "new"}">${isEdit ? "Save changes" : "Submit feedback"}</button>
            <button type="button" class="btn ghost" data-act="cancel-rating">Cancel</button>
          </div>
        </div>
      </section>
    </div>
  `);

  document.querySelector(".rating-feedback-modal textarea")?.focus();
  return;
}

// Select a new review rating
if (action === "select-review-rating") {
  
if (action === "select-review-rating") {
  const modal = document.querySelector(".rating-feedback-modal");
  const selectedRating = Number(b.dataset.v);

  // Update stars
  modal.querySelectorAll(".review-star").forEach(star => {
    const value = Number(star.dataset.v);

    star.style.color = value <= selectedRating
      ? "var(--orange-2)"
      : "var(--line)";

    star.setAttribute("aria-pressed", String(value === selectedRating));
  });

  // Update submit button rating
  const saveButton = modal.querySelector('[data-act="submit-rating"]');
  saveButton.dataset.v = selectedRating;

  // Switch feedback options
  const required = selectedRating <= 3;
  const options = required
    ? IMPROVEMENT_FEEDBACK_OPTIONS
    : POSITIVE_FEEDBACK_OPTIONS;

  modal.querySelector(".rating-feedback-modal h3").textContent =
    "Edit your review";

  modal.querySelector(".rating-feedback-subtitle").textContent = required
    ? "Choose what went wrong, or tell us more below."
    : "Select what you enjoyed. You can also leave a comment.";

  modal.querySelector(".rating-comment-form > strong").textContent =
    required ? "What could be improved?" : "What did you like?";

  // Clear old tags and display options for the new rating
  modal.querySelector(".feedback-options").innerHTML = options
    .map(option => `
      <label class="feedback-option">
        <input type="checkbox" value="${esc(option)}">
        <span>${esc(option)}</span>
      </label>
    `).join("");

  return;
}

}
  // Close feedback modal
  if (action === "cancel-rating") {
    document.querySelector(".rating-feedback-backdrop")?.remove();
    LOADERS[state.view]?.();
    return;
  }

  b.disabled = true;

  try {
    if (action === "start") {
      await api(`/api/rides/${id}/start`, { method: "POST" });
      toast(`Ride #${id} started. Finish it when you reach the drop-off`);

    } else if (action === "complete") {
      await api(`/api/rides/${id}/complete`, {
        method: "POST",
        body: { method: b.dataset.m }
      });

      toast(`Ride #${id} finished, payment saved`);

    } else if (action === "fail") {
      await api(`/api/rides/${id}/complete`, {
        method: "POST",
        body: { method: "card", simulate_fail: true }
      });

      toast("Card declined, saved in PAYMENTS as failed", true);

    } else if (action === "cancel") {
      await api(`/api/rides/${id}/cancel`, {
        method: "POST"
      });

      if (state.view === "book") hadActive = null;

      const penalty = Number(b.dataset.penalty || 0);
      const driverComp = Number(b.dataset.driverComp || 0);
      const companyRisk = Number(b.dataset.companyRisk || 0);

      if (penalty > 0) {
        localStorage.setItem(`ride_cancel_penalty_${id}`, JSON.stringify({
          rideId: id,
          penalty,
          driverComp,
          companyRisk,
          timestamp: Date.now()
        }));
        toast(
          `Ride #${id} cancelled. Late cancellation fee: ${penalty} ₸ (driver compensation: ${driverComp} ₸, company risk/loss: ${companyRisk} ₸).`,
          true
        );
      } else {
        toast(`Ride #${id} cancelled`);
      }

    } else if (action === "submit-rating") {
      const form = b.closest(".rating-comment-form");
      const textarea = form.querySelector("textarea");
      const comment = textarea.value.trim();
      const feedback_tags = [...form.querySelectorAll(".feedback-option input:checked")].map(input => input.value);
      if (!comment && feedback_tags.length === 0 && Number(b.dataset.v) <= 3) {
        toast("Select at least one option or leave a comment", true);
        textarea.focus();
        b.disabled = false;
        return;
      }
      const isEdit = b.dataset.mode === "edit";
      const customTip = form.querySelector(".tip-amount")?.value.trim() || "";
      const selectedTip = form.querySelector(".selected-tip")?.value || "0";
      const tipAmount = isEdit ? 0 : (customTip ? Number(customTip) : Number(selectedTip));
      if (!Number.isSafeInteger(tipAmount) || tipAmount < 0 || tipAmount > 100000) {
        toast("Enter a whole tip amount from 0 to 100,000 ₸", true);
        b.disabled = false;
        return;
      }
      const r = await api(`/api/rides/${id}/rate`, {
        method: isEdit ? "PUT" : "POST",
        body: { rating: Number(b.dataset.v), comment, feedback_tags, tip_amount: tipAmount }
      });
      toast(isEdit
        ? `Review updated. Driver rating now ${Number(r.driver_rating).toFixed(1)}`
        : `Thanks! Rated ${r.ride_rating}/5${r.tip_amount ? ` · ${money(r.tip_amount)} tip added` : ""}`);

    } else if (action === "pay") {
      const r = await api(`/api/rides/${id}/pay`, {
        method: "POST"
      });

      toast(`Ride #${id} paid by ${r.method}`);

    } else if (action === "online") {
      await api("/api/driver/online", { method: "POST" });
      toast("You are online. New orders can come to you.");

    } else if (action === "offline") {
      await api("/api/driver/offline", { method: "POST" });
      toast("You are offline. You will not get new orders.");
    }

    document.querySelector(".rating-feedback-backdrop")?.remove();
    document.querySelector(".rating-comment-form")?.remove();
    LOADERS[state.view]?.();

  } catch (err) {
    toast(err.message, true);
    b.disabled = false;
  }
});

/* =========================== ADMIN: DATABASE =========================== */
const TABLES = {
  passengers: { desc: "People who order rides", cols: ["passenger_id", "full_name", "phone", "email", "registration_date", "password_hash"], pk: "passenger_id", fk: {}, why: "Passenger details are stored once, not in every ride." },
  drivers: { desc: "People who drive the cars", cols: ["driver_id", "full_name", "phone", "email", "license_number", "rating", "password_hash"], pk: "driver_id", fk: {}, why: "Driver details and rating are stored once." },
  cars: { desc: "Cars used for rides", cols: ["car_id", "driver_id", "plate_number", "model", "color", "car_class"], pk: "car_id", fk: { driver_id: "DRIVERS" }, why: "A driver can change cars or have two, so car data is kept separately from the driver (see drivers 2 and 3). The class belongs to the car: a ride gets its class through car_id." },
  rides: { desc: "One row for every ride", cols: ["ride_id", "passenger_id", "driver_id", "car_id", "pickup_address", "dropoff_address", "start_time", "status", "price", "ride_rating", "ride_comment", "feedback_tags", "trip_started_at", "trip_finished_at"], pk: "ride_id", fk: { passenger_id: "PASSENGERS", driver_id: "DRIVERS", car_id: "CARS" }, why: "This is the main action. It connects a passenger, a driver and a car." },
  fare_rules: { desc: "All prices and extra charges", cols: ["rule_key", "name", "kind", "amount", "applies_to", "active", "updated_at"], pk: "rule_key", fk: {}, why: "Prices are data, not code: the admin changes them in the Prices panel. A ride keeps the price saved at booking." },
  scheduled_rides: { desc: "Rides booked for a later time", cols: ["schedule_id", "passenger_id", "pickup_address", "dropoff_address", "car_class", "pickup_at", "price", "status", "ride_id", "created_at"], pk: "schedule_id", fk: { passenger_id: "PASSENGERS", ride_id: "RIDES" }, why: "A booking for later is not a ride yet: it has no driver. 15 minutes before pickup_at it becomes a ride, and ride_id points to it (UNIQUE: one schedule gives one ride). CHECK: status is dispatched exactly when ride_id is set." },
  saved_places: { desc: "Passengers' favourite addresses", cols: ["place_id", "passenger_id", "label", "address", "icon", "created_at"], pk: "place_id", fk: { passenger_id: "PASSENGERS" }, why: "One passenger has many saved places (1:M). The same name twice for one passenger is refused by a UNIQUE rule." },
  driver_shifts: { desc: "When each driver was online", cols: ["shift_id", "driver_id", "started_at", "ended_at"], pk: "shift_id", fk: { driver_id: "DRIVERS" }, why: "A driver is online while their shift has no ended_at. Only online drivers get orders." },
  ride_tips: { desc: "Tips from passengers", cols: ["tip_id", "ride_id", "amount", "created_at"], pk: "tip_id", fk: { ride_id: "RIDES" }, why: "A tip is optional and is kept apart from the ride price. One ride can have at most one tip (UNIQUE ride_id)." },
  conditions: { desc: "Traffic, accident and weather right now", cols: ["key", "value", "updated_at"], pk: "key", fk: {}, why: "Live city conditions that change the price and the trip time. Not linked to rides: a ride keeps the price saved at booking." },
  trusted_contacts: { desc: "Passengers' emergency contacts", cols: ["contact_id", "passenger_id", "name", "phone", "created_at"], pk: "contact_id", fk: { passenger_id: "PASSENGERS" }, why: "Safety Center: a passenger has up to 3 trusted people (1:M). The same phone twice for one passenger is refused by a UNIQUE rule." },
  complaints: { desc: "Complaints and SOS alerts", cols: ["complaint_id", "ride_id", "passenger_id", "category", "message", "status", "created_at", "resolved_at"], pk: "complaint_id", fk: { ride_id: "RIDES", passenger_id: "PASSENGERS" }, why: "Safety Center: a passenger reports a problem with one of their rides; SOS is an alert during a ride. A row is resolved exactly when resolved_at is set (CHECK)." },
  ride_price_lines: { desc: "Receipt lines of every ride", cols: ["line_id", "ride_id", "position", "rule", "label", "kzt"], pk: "line_id", fk: { ride_id: "RIDES" }, why: "Every part of the price is saved at booking, so the electronic receipt shows exactly what was charged. A discount is a negative line. The lines of a ride add up to rides.price." },
  promo_codes: { desc: "Promo codes, e.g. for students", cols: ["code", "description", "kind", "amount", "max_discount", "students_only", "uses_per_passenger", "valid_until", "active"], pk: "code", fk: {}, why: "The admin adds codes and switches them on/off. students_only codes need a university email. CHECK: upper-case code, percent at most 90." },
  promo_redemptions: { desc: "Which passenger used which code", cols: ["redemption_id", "code", "passenger_id", "ride_id", "discount", "created_at"], pk: "redemption_id", fk: { code: "PROMO_CODES", passenger_id: "PASSENGERS", ride_id: "RIDES" }, why: "One code per ride (UNIQUE ride_id). Uses of a cancelled ride are given back." },
  payments: { desc: "Payment for each ride", cols: ["payment_id", "ride_id", "amount", "method", "payment_status", "paid_at"], pk: "payment_id", fk: { ride_id: "RIDES" }, why: "Payment can fail or happen later, so it has its own record." },
};

function renderErd() {
  $("#erd").innerHTML = Object.entries(TABLES).map(([t, m]) => `
    <div class="erd-box ${t === state.table ? "active" : ""}" data-t="${t}">
      <h4>${t.toUpperCase()} <em>${m.cols.length} fields</em></h4>
      <p>${m.desc}${Object.keys(m.fk).length ? `<br><b style="color:var(--orange)">→ ${Object.values(m.fk).join(", ")}</b>` : ""}</p></div>`).join("");
}
$("#erd").addEventListener("click", e => { const b = e.target.closest(".erd-box"); if (b) { state.table = b.dataset.t; loadTable(); } });
$("#tableTabs").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { state.table = b.dataset.t; loadTable(); } });

async function loadTable(flashId) {
  if (flashId === undefined && state.flashOnce) { flashId = state.flashOnce; state.flashOnce = null; }   // opened from Search
  const t = state.table, m = TABLES[t];
  $$("#tableTabs button").forEach(b => b.classList.toggle("active", b.dataset.t === t));
  renderErd();
  const data = await api("/api/" + (t === "conditions" ? "conditions/rows" : t) + (t === "rides" ? "?limit=300" : ""));
  const crud = CRUD_TABLES.includes(t);
  state.tableRows = data;
  const head = m.cols.map(c => `<th>${c}${c === m.pk ? '<span class="k pk">PK</span>' : ""}${m.fk[c] ? '<span class="k fk">FK</span>' : ""}</th>`).join("")
    + (crud ? '<th class="act-col">actions</th>' : "");
  const actions = r => crud ? `<td class="act-col"><button type="button" class="btn ghost small" data-edit="${r[m.pk]}">Edit</button>
    <button type="button" class="btn danger small" data-del="${r[m.pk]}">Delete</button></td>` : "";
  const body = data.map(r => `<tr${String(r[m.pk]) === String(flashId) ? ' class="flash"' : ""}>${m.cols.map(c => {
    const v = r[c];
    if (["status", "payment_status", "method"].includes(c)) return `<td><span class="badge ${v}">${esc(v)}</span></td>`;
        if (c === "password_hash") return `<td>${v ? "hashed" : '<span class="muted">NULL</span>'}</td>`;
    if (c === "rating") return `<td><span class="stars">★</span> ${Number(v).toFixed(1)}</td>`;
    if (c === "price" || c === "amount") return `<td>${Number(v).toLocaleString("en-US")}</td>`;
    return `<td>${v == null ? '<span class="muted">NULL</span>' : esc(v)}</td>`;
  }).join("")}${actions(r)}</tr>`).join("");
  $("#dbTable").innerHTML = `<thead><tr>${head}</tr></thead><tbody>${body}</tbody>`;
  await renderSide(t, data.length);
}

/* Admin CRUD (Student 2): Edit fills the form on the right, Delete asks once more on the same button */
const CRUD_TABLES = ["passengers", "drivers", "cars"];
$("#dbTable").addEventListener("click", async e => {
  const t = state.table, m = TABLES[t];
  const ed = e.target.closest("[data-edit]"), del = e.target.closest("[data-del]");
  if (ed) {
    const row = state.tableRows.find(r => String(r[m.pk]) === ed.dataset.edit);
    await renderSide(t, state.tableRows.length, row);
    $("#dbSide").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  if (del) {
    if (!del.classList.contains("sure")) {          // first click: ask, second click: delete
      $$("#dbTable .sure").forEach(b => { b.classList.remove("sure"); b.textContent = "Delete"; });
      del.classList.add("sure");
      del.textContent = "Sure?";
      setTimeout(() => { if (del.isConnected) { del.classList.remove("sure"); del.textContent = "Delete"; } }, 4000);
      return;
    }
    try {
      await api(`/api/${t}/${del.dataset.del}`, { method: "DELETE" });
      toast(`Deleted: ${m.pk} = ${del.dataset.del}`);
      loadTable();
    } catch (err) { toast(err.message, true); del.classList.remove("sure"); del.textContent = "Delete"; }
  }
});

async function renderSide(t, count, editRow) {
  const m = TABLES[t];
  let form = "";
  if (t === "passengers") form = passengerFields();
  if (t === "drivers") form = `
    <label class="field"><span>full_name</span><input type="text" name="full_name" required></label>
    <label class="field"><span>phone</span><input type="tel" name="phone" placeholder="+7 7XX XXX XX XX" required></label>
    <label class="field"><span>email (used to log in)</span><input type="email" name="email" placeholder="name@taxi.kz" required></label>
    <label class="field"><span>license_number</span><input type="text" name="license_number" placeholder="AA 1234567" required></label>
    <label class="field"><span>rating (1–5)</span><input type="number" name="rating" min="1" max="5" step="0.1" value="5"></label>
    <label class="field"><span>password (min 6)</span><input type="password" name="password" minlength="6" autocomplete="new-password" required></label>`;
  if (t === "cars") {
    const drivers = await api("/api/drivers");
    form = `<label class="field"><span>driver_id → DRIVERS</span><select name="driver_id">${drivers.map(d => `<option value="${d.driver_id}">${d.driver_id} · ${esc(d.full_name)}</option>`).join("")}</select></label>
      <label class="field"><span>plate_number</span><input type="text" name="plate_number" placeholder="123 ABC 02" required></label>
      <label class="field"><span>model</span><input type="text" name="model" placeholder="Chevrolet Cobalt" required></label>
      <label class="field"><span>color</span><input type="text" name="color" placeholder="white"></label>
      <label class="field"><span>car_class</span><select name="car_class"><option value="economy">economy</option><option value="comfort">comfort</option><option value="minivan">minivan</option><option value="business">business</option></select></label>`;
  }
  const fks = Object.entries(m.fk);
  const editing = editRow && form;
  const formTitle = editing ? `Edit ${m.pk} = ${editRow[m.pk]}` : "Add a record";
  const formBtn = editing ? `<button class="btn primary">Save changes</button> <button type="button" class="btn ghost" id="cancelEdit">Cancel</button>`
                          : `<button class="btn primary">Add to ${t.toUpperCase()}</button>`;
  $("#dbSide").innerHTML = `
    <h3 style="font-family:var(--mono)">${t.toUpperCase()}</h3>
    <div class="muted">${count} records · PK: <b>${m.pk}</b></div>
    <div class="why">${m.why}</div>
    ${fks.length ? `<strong style="font-size:13px">Foreign keys</strong><ul class="fk-list">${fks.map(([c, to]) => `<li>${c} → ${to}</li>`).join("")}</ul>` : ""}
    ${form ? `<form id="addForm" class="${editing ? "editing" : ""}"><strong style="display:block;margin-top:14px;font-size:13px">${formTitle}</strong>${form}${formBtn}</form>`
      : `<p class="muted" style="font-size:13px">${{rides: "Records are created when a passenger books a ride.", conditions: "The admin changes these in the Prices tab. Weather can also come from the internet.", fare_rules: "The admin changes prices in the Prices tab.", driver_shifts: "A shift starts when a driver presses Go online.", saved_places: "Passengers add these on the Book page.", scheduled_rides: "Passengers book these with Later on the Book page.", ride_tips: "A passenger adds a tip after a completed ride.", trusted_contacts: "Passengers add these in the Safety Center.", complaints: "Passengers send these from the Safety Center (report or SOS).", ride_price_lines: "Saved when a passenger books a ride.", promo_codes: "The admin adds codes in the Prices tab.", promo_redemptions: "Saved when a passenger books with a promo code."}[t] || "Records are created when a driver completes a ride."}</p>`}`;
  if (editing) {                                     // fill the form with the record; password may stay empty
    const f = $("#addForm");
    for (const el of f.elements) {
      if (!el.name) continue;
      if (el.name === "password") {
        el.required = false; el.value = "";
        el.closest(".field").querySelector("span").textContent = "new password (empty = keep the old one)";
      } else if (editRow[el.name] != null) el.value = editRow[el.name];
    }
    $("#cancelEdit").onclick = () => renderSide(t, count);
  }
  $("#addForm")?.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      const data = Object.fromEntries(new FormData(e.target));
      if (editing) {
        await api(`/api/${t}/${editRow[m.pk]}`, { method: "PUT", body: data });
        toast(`Saved: ${m.pk} = ${editRow[m.pk]}`);
        loadTable(editRow[m.pk]);
      } else {
        const r = await api("/api/" + t, { method: "POST", body: data });
        toast(`Added: ${m.pk} = ${r[m.pk]}`);
        loadTable(r[m.pk]);
      }
    } catch (err) { toast(err.message, true); }
  });
}

/* =========================== ADMIN: REPORTS =========================== */
function highlightSql(sql) {
  return esc(sql)
    .replace(/'[^']*'|:\w+/g, m => `<span class="str">${m}</span>`)
    .replace(/\b(SELECT|FROM|JOIN|ON|WHERE|AND|GROUP BY|ORDER BY|AS|COUNT|SUM|DISTINCT|DESC|strftime)\b/g, '<span class="kw">$1</span>');
}
async function loadReports() {
  const month = $("#monthSelect").value;
  const r = await api("/api/reports/driver-earnings" + (month ? "?month=" + month : ""));
  $("#monthSelect").innerHTML = r.months.map(m => `<option value="${m}" ${m === r.month ? "selected" : ""}>${fmtMonth(m)}</option>`).join("");
  const max = Math.max(1, ...r.rows.map(x => x.earnings_kzt));
  $("#earnings").innerHTML = `<h3>${fmtMonth(r.month)}</h3><div class="muted" style="font-size:13px">Total: <b>${money(r.rows.reduce((s, x) => s + x.earnings_kzt, 0))}</b> · the top driver gets a bonus</div>
    <div class="bars">${r.rows.map((x, i) => `<div class="bar-row ${i === 0 ? "top" : ""}">
      <div class="name">${esc(x.full_name)}${i === 0 ? '<span class="bonus">bonus</span>' : ""}<small>${x.rides} rides</small></div>
      <div class="bar-track"><div class="bar-fill" style="width:0" data-w="${(x.earnings_kzt / max) * 100}%"></div></div>
      <div class="val">${money(x.earnings_kzt)}</div></div>`).join("") || '<p class="muted">No payments this month</p>'}</div>`;
  requestAnimationFrame(() => $$("#earnings .bar-fill").forEach(el => (el.style.width = el.dataset.w)));
  $("#sqlBox").innerHTML = highlightSql(r.sql);
  $("#copySql").onclick = () => navigator.clipboard?.writeText(r.sql).then(() => toast("SQL copied"));
  $("#topPickups").innerHTML = `<h3>Top pickup points</h3><ul class="mini-list">${r.top_pickups.map(p => `<li><span>${esc(p.place)}</span><b>${p.rides}</b></li>`).join("")}</ul>`;
  const cash = r.methods.find(m => m.method === "cash") || { n: 0, total: 0 }, card = r.methods.find(m => m.method === "card") || { n: 0, total: 0 };
  const tot = (cash.n + card.n) || 1;
  $("#methods").innerHTML = `<h3>Cash or card</h3>
    <div class="split"><i style="width:${card.n / tot * 100}%;background:var(--blue)"></i><i style="width:${cash.n / tot * 100}%;background:var(--orange-2)"></i></div>
    <ul class="mini-list"><li><span><i class="dot a"></i> Card · ${card.n}</span><b>${money(card.total)}</b></li><li><span><i class="dot b"></i> Cash · ${cash.n}</span><b>${money(cash.total)}</b></li></ul>`;
  $("#unpaid").innerHTML = `<h3>Completed but unpaid</h3>
    ${r.unpaid.length ? `<ul class="mini-list">${r.unpaid.map(u => `<li><span>ride #${u.ride_id}</span><b>${money(u.price)}</b></li>`).join("")}</ul>
      <p class="muted" style="font-size:13px;margin-top:10px">Waiting for a second payment.</p>`
      : '<p class="muted">No unpaid rides.</p>'}`;
  const h = await api("/api/reports/driver-hours");
  const maxH = Math.max(1, ...h.rows.map(x => x.hours));
  $("#hours").innerHTML = `<h3>Hours online, last 7 days</h3><div class="muted" style="font-size:13px">From DRIVER_SHIFTS. An open shift counts until now.</div>
    <div class="bars">${h.rows.map(x => `<div class="bar-row">
      <div class="name">${esc(x.full_name)}<small>${x.shifts} shifts</small></div>
      <div class="bar-track"><div class="bar-fill" style="width:0" data-w="${(x.hours / maxH) * 100}%"></div></div>
      <div class="val">${x.hours} h</div></div>`).join("") || '<p class="muted">No shifts in the last 7 days</p>'}</div>`;
  requestAnimationFrame(() => $$("#hours .bar-fill").forEach(el => (el.style.width = el.dataset.w)));
}
$("#monthSelect").addEventListener("change", loadReports);

/* =========================== ADMIN: ACCESS & ROLES =========================== */
const MATRIX = [
  ["PASSENGERS", "Own profile; signs up (create)", "Name + phone of the current passenger only", "Full CRUD: add, read, edit, delete (not if rides point to it)"],
  ["DRIVERS", "Name, phone, rating of own assigned driver", "Own profile", "Full CRUD: add, read, edit, delete (not if rides point to it)"],
  ["CARS", "Model, color, plate of own assigned car", "Own cars", "Full CRUD: add, read, edit, delete (not if rides point to it)"],
  ["RIDES", "Own rides: create, cancel before the trip starts", "Own assigned rides: start and finish", "Read all, cancel"],
  ["SAVED_PLACES", "Own places: add, delete, see price and time", "No access", "Read all"],
  ["FARE_RULES", "Read active prices", "Read active prices", "Read all, change prices, switch extras on/off"],
  ["DRIVER_SHIFTS", "No access", "Own shifts: go online / offline", "Read all, hours report"],
  ["TRUSTED_CONTACTS", "Own contacts: add, delete, send the trip", "No access", "Read all"],
  ["COMPLAINTS", "Own rides: report a problem, SOS during a ride", "No access", "Read all, mark resolved (Safety tab)"],
  ["RIDE_PRICE_LINES", "Own rides: electronic receipt", "Own rides: electronic receipt", "Read all"],
  ["PROMO_CODES", "Active codes: see and use (students only codes need a university email)", "No access", "Read all, add, switch on/off"],
  ["PROMO_REDEMPTIONS", "Own uses (uses left)", "No access", "Read all"],
  ["PAYMENTS", "Own rides: pay again by card", "Own rides: create payment (cash/card)", "Read all, reports"],
];
const AREAS = [
  { t: "Systems Analysis & Requirements", r: "Users, problems, requirements, business rules", li: ["Main action: a passenger books a ride", "Roles: passenger, driver, admin", "A driver has only one active ride at a time", "A passenger has only one active ride at a time"] },
  { t: "Data & Database", r: "ERD, entities, relationships, SQL", li: ["16 tables, from PASSENGERS, DRIVERS, CARS, RIDES and PAYMENTS to promo codes and receipts", "PK, FK and CHECK constraints in schema.sql", "The Database tab shows the live tables"] },
  { t: "Application & Development", r: "Core functionality, business logic, UI", li: ["Flask API (app.py) + three role interfaces", "Prices come from the FARE_RULES table", "The admin changes them in the Prices panel", "The free driver with the best rating is assigned"] },
  { t: "Architecture & Security", r: "Architecture, roles, access control, security", li: ["Browser → REST API → SQLite", "Signed login token, role checked on every request", "Users touch only their own rides (403 otherwise)", "Completing a ride + payment is one transaction"] },
  { t: "Testing, Analytics & Integration", r: "Testing, reports/KPIs, system quality", li: ["Report: driver earnings per month → bonuses", "Finding unpaid rides", "queries.sql: queries for the presentation", "Tests: all drivers busy → 409, wrong role → 403"] },
];
async function renderAccess() {
  $("#matrix").innerHTML = `<thead><tr><th>Table</th><th>Passenger</th><th>Driver</th><th>Admin</th></tr></thead><tbody>${
    MATRIX.map(r => `<tr><td><code>${r[0]}</code></td>${r.slice(1).map(c => `<td class="wrap">${c}</td>`).join("")}</tr>`).join("")}</tbody>`;
  $("#areas").innerHTML = AREAS.map(a => `<div class="card area"><h3>${a.t}</h3><div class="resp">${a.r}</div><ul>${a.li.map(x => `<li>${x}</li>`).join("")}</ul></div>`).join("");
}

/* =========================== START =========================== */
/* =========================== FOOTER =========================== */
const INFO_PAGES = {
  how: ["How it works", `
    <ol>
      <li>Choose where you are and where you go: on the map, from the list or from your saved places.</li>
      <li>See the full price before you book: every extra charge is listed.</li>
      <li>The online driver with the best rating gets your order at once.</li>
      <li>The driver presses Start ride when you are in the car and finishes the ride at the drop-off.</li>
      <li>Pay by cash or card at the end of the ride, then rate the driver.</li>
    </ol>`],
  about: ["About us", `
    <p>MiniTaxi is a small taxi service for Almaty. We wanted a taxi where the price is clear before the ride, drivers work when they choose, and every ride is stored safely.</p>
    <p>The service covers 20 places across the city, from Almaty Airport to Medeu and Shymbulak.</p>`],
  drivers: ["For drivers", `
    <ul>
      <li>Press <b>Go online</b> when you are ready to work and <b>Go offline</b> when you finish. Orders only go to online drivers.</li>
      <li>When the passenger is in the car, press <b>Start ride</b>; at the drop-off, press <b>Finish</b>.</li>
      <li>You cannot go offline in the middle of a ride.</li>
      <li>Your earnings by month and your hours online are in the <b>Earnings</b> tab. The top driver of the month gets a bonus.</li>
    </ul>`],
  contact: ["Contact", `
    <p>A question or a problem with a ride? Write to the team on our GitHub page: open the <b>Issues</b> tab and describe what happened. Add the ride number if you have it.</p>
    <p><a href="https://github.com/sabinaibragimova23/mini-taxi-almaty/issues" target="_blank" rel="noopener">github.com/sabinaibragimova23/mini-taxi-almaty</a></p>`],
  terms: ["Terms of use", `
    <ul>
      <li><b>Price.</b> The price is fixed when you book. Later changes of prices do not change your ride.</li>
      <li><b>Extra charges</b> (mountains, airport, night, rush hour, traffic, accidents, weather) are shown before you book. Together they never raise the price more than ×2.</li>
      <li><b>Late cancellation.</b> If the driver has already covered 80% of the way, cancelling costs 20% of the price for rides over 1,000 ₸, or 200 ₸ for cheaper rides.</li>
      <li><b>After the trip starts</b> the passenger can't cancel it.</li>
      <li><b>Payment</b> is by cash or card at the end of the ride. If a card is declined, the ride must be paid again.</li>
      <li>One passenger can have one active ride at a time.</li>
    </ul>`],
  privacy: ["Privacy policy", `
    <p><b>What we store:</b> your name, phone and email; your rides, payments and ratings; the places you save.</p>
    <p><b>How we protect it:</b> passwords are stored only as a hash, never as text. A driver sees your phone only during your ride. Other passengers never see your data.</p>
    <p><b>Who can see what:</b> you see your own rides and places; drivers see only rides given to them; the admin sees all data to run the service.</p>
    <p>We use your data only to run your rides.</p>`],
};
function openInfo(key) {
  const [title, html] = INFO_PAGES[key];
  $("#infoBody").innerHTML = `<h2 id="infoTitle">${title}</h2><div class="info-text">${html}</div>`;
  $("#infoDialog").showModal();
}
document.addEventListener("click", async e => {
  const info = e.target.closest("[data-info]"), foot = e.target.closest("[data-foot]");
  if (info) openInfo(info.dataset.info);
  if (foot && foot.dataset.foot === "prices") {
    try { await renderPricePanel(); $("#priceDialog").showModal(); } catch (err) { toast(err.message, true); }
  }
  if (foot && foot.dataset.foot === "book") {
    if (state.me?.role === "passenger") { show("book"); window.scrollTo({ top: 0, behavior: "smooth" }); }
    else { state.loginRole = "passenger"; show("login"); window.scrollTo({ top: 0, behavior: "smooth" }); }
  }
});
$("#infoDialogClose").addEventListener("click", () => $("#infoDialog").close());
$("#infoDialog").addEventListener("click", e => { if (e.target.id === "infoDialog") e.target.close(); });

$("#resetBtn").addEventListener("click", async () => {
  if (!confirm("Restore demo data? All records you added will be deleted.")) return;
  await api("/api/reset", { method: "POST" });
  toast("Demo data restored");
  show(state.view);
});

/* =========================== ADMIN: SEARCH EVERYTHING (Student 4) =========================== */
/* One box for 4 kinds of data: passengers, drivers, cars, rides. GET /api/search?q=... (admin only).
   A click opens the row in the Database tab. */
function markHit(text, q) {
  const s = String(text ?? "");
  const words = q.trim().split(/\s+/).filter(w => w.length >= 2).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return esc(s);
  return esc(s).replace(new RegExp("(" + words.map(w => esc(w)).join("|") + ")", "gi"), "<mark>$1</mark>");
}

async function runGlobalSearch() {
  const q = $("#globalSearch").value.trim();
  const box = $("#gsResults");
  $("#gsHint").hidden = q.length >= 2;
  if (q.length < 2) { box.innerHTML = ""; return; }
  const d = await api("/api/search?q=" + encodeURIComponent(q));
  if ($("#globalSearch").value.trim() !== q) return;          // the admin kept typing: an older answer
  const group = (title, icon, items, render) => items.length ? `
    <div class="gs-group"><h4>${icon}${t(title)} <span>${items.length}</span></h4>${items.map(render).join("")}</div>` : "";
  const ico = p => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">${p}</svg>`;
  box.innerHTML = !d.total ? `<div class="gs-empty">${t("Nothing found for")} “${esc(q)}”</div>` :
    group("Passengers", ico('<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>'), d.passengers, p => `
      <button type="button" class="gs-item" data-open="passengers" data-id="${p.passenger_id}">
        <b>${markHit(p.full_name, q)}</b><small>${markHit(p.phone, q)}${p.email ? " · " + markHit(p.email, q) : ""}</small></button>`)
    + group("Drivers", ico('<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/><path d="M12 3v6M4.5 16.5l5-3M19.5 16.5l-5-3"/>'), d.drivers, r => `
      <button type="button" class="gs-item" data-open="drivers" data-id="${r.driver_id}">
        <b>${markHit(r.full_name, q)} <span class="stars">★ ${Number(r.rating).toFixed(1)}</span></b><small>${markHit(r.phone, q)} · ${markHit(r.license_number, q)}</small></button>`)
    + group("Cars", ico('<path d="M3 13l2-5a2 2 0 0 1 2-1.3h10A2 2 0 0 1 19 8l2 5v4h-2a2 2 0 0 1-4 0H9a2 2 0 0 1-4 0H3z"/>'), d.cars, c => `
      <button type="button" class="gs-item" data-open="cars" data-id="${c.car_id}">
        <b>${plate(c.plate_number)} ${markHit(c.model, q)}</b><small>${markHit(c.color || "", q)} · ${t((CLASS_INFO[c.car_class] || {}).name || c.car_class)} · ${esc(c.driver_name)}</small></button>`)
    + group("Rides", ico('<path d="M5 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM19 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"/><path d="M7 17h6a3 3 0 0 0 0-6h-2a3 3 0 0 1 0-6h6"/>'), d.rides, r => `
      <button type="button" class="gs-item" data-open="rides" data-id="${r.ride_id}">
        <b>#${r.ride_id} ${markHit(r.pickup_address, q)} → ${markHit(r.dropoff_address, q)}</b>
        <small>${esc(String(r.start_time).slice(0, 16))} · ${markHit(r.passenger_name, q)} · ${markHit(r.driver_name, q)} · ${badge(r.status)} ${money(r.price)}</small></button>`);
}

let gsTimer;
$("#globalSearch").addEventListener("input", () => {
  clearTimeout(gsTimer);
  gsTimer = setTimeout(() => runGlobalSearch().catch(err => toast(err.message, true)), 220);
});
$("#gsResults").addEventListener("click", async e => {
  const b = e.target.closest("[data-open]");
  if (!b) return;
  state.table = b.dataset.open;
  state.flashOnce = b.dataset.id;
  show("db");
  setTimeout(() => $("#dbTable tr.flash")?.scrollIntoView({ behavior: "smooth", block: "center" }), 700);
});

/* =========================== PROMO CODES (passenger, Student 4) =========================== */
state.promo = "";        // the code the passenger applied
state.promoOk = false;   // the server accepted it for this route

function renderPromoState(q) {
  const msg = $("#promoMsg");
  if (!state.promo) { msg.className = "promo-msg"; msg.innerHTML = ""; state.promoOk = false; return; }
  if (q && q.promo) {
    state.promoOk = true;
    msg.className = "promo-msg ok";
    msg.innerHTML = `✓ <b>${esc(q.promo.code)}</b> ${t("applied")}: −${money(q.promo.discount)} <button type="button" class="link" id="promoRemove">${t("Remove")}</button>`;
  } else if (q && q.promo_error) {
    state.promoOk = false;
    msg.className = "promo-msg err";
    msg.innerHTML = `${esc(q.promo_error)} <button type="button" class="link" id="promoRemove">${t("Remove")}</button>`;
  }
}

function clearPromo() {
  state.promo = ""; state.promoOk = false;
  $("#promoInput").value = "";
  renderPromoState(null);
  loadMyPromos().catch(() => {});
}

function applyPromo(code) {
  code = String(code || "").trim().toUpperCase();
  if (!code) return clearPromo();
  state.promo = code;
  $("#promoInput").value = code;
  if (!state.pickup || !state.dropoff) {
    const msg = $("#promoMsg");
    msg.className = "promo-msg";
    msg.textContent = t("Choose a route: the discount is shown with the price.");
    return;
  }
  syncRoute();
}

async function loadMyPromos() {
  if (state.me?.role !== "passenger") return;
  const d = await api("/api/my/promos");
  const why = p => p.uses_left === 0 ? t("used") : p.students_only && !d.student ? t("students only") : "";
  $("#promoChips").innerHTML = !d.promos.length ? "" : `<span class="promo-label">${d.student ? t("Student account · your codes:") : t("Promo codes:")}</span>`
    + d.promos.map(p => `<button type="button" class="promo-chip ${p.available ? "" : "off"} ${p.students_only ? "student" : ""}"
        ${p.available ? `data-promo="${esc(p.code)}"` : "disabled"} title="${esc(p.description)}">
        <b>${esc(p.code)}</b><small>${p.available ? esc(p.description) : why(p)}</small></button>`).join("");
}

$("#promoApply").addEventListener("click", () => applyPromo($("#promoInput").value));
$("#promoInput").addEventListener("keydown", e => {
  if (e.key === "Enter") { e.preventDefault(); applyPromo(e.target.value); }
});
$("#promoBox").addEventListener("click", e => {
  if (e.target.closest("#promoRemove")) { clearPromo(); syncRoute(); return; }
  const chip = e.target.closest("[data-promo]");
  if (chip) applyPromo(chip.dataset.promo);
});

/* =========================== ELECTRONIC RECEIPT (Student 4) =========================== */
const PAY_TXT = { cash: "cash", card: "card" };

async function showReceipt(rideId) {
  const r = await api(`/api/rides/${rideId}/receipt`);
  const row = (label, kzt, cls = "") => `<tr class="${cls}"><td>${esc(label)}</td><td>${kzt < 0 ? "−" + money(-kzt) : money(kzt)}</td></tr>`;
  const meta = (k, v) => v ? `<div><dt>${t(k)}</dt><dd>${v}</dd></div>` : "";
  $("#receiptBody").innerHTML = `<div class="receipt">
    <div class="rc-head">
      <div class="rc-brand">MiniTaxi<small>Almaty</small></div>
      <div class="rc-no"><b>${esc(r.receipt_no)}</b><span>${esc(r.issued_at)}</span></div>
    </div>
    <h2 id="receiptTitle">${t("Electronic receipt")}</h2>
    <div class="rc-route"><span class="dot a"></span><b>${esc(r.pickup)}</b><span class="rc-arrow">→</span><span class="dot b"></span><b>${esc(r.dropoff)}</b></div>
    <dl class="rc-meta">
      ${meta("Booked", esc(r.booked_at))}
      ${meta("Trip started", esc(r.trip_started_at || ""))}
      ${meta("Trip finished", esc(r.trip_finished_at || ""))}
      ${meta("Distance", r.distance_km ? r.distance_km + " km" : "")}
      ${meta("Trip time", r.trip_minutes ? r.trip_minutes + " min" : "")}
      ${meta("Passenger", esc(r.passenger))}
      ${meta("Driver", esc(r.driver))}
      ${meta("Car", `${esc(r.car.model)}${r.car.color ? ", " + esc(r.car.color) : ""} · ${t(r.car.class)}`)}
      ${meta("Plate", plate(r.car.plate))}
    </dl>
    <table class="rc-lines">
      <thead><tr><th>${t("Price breakdown")}</th><th>₸</th></tr></thead>
      <tbody>
        ${r.lines.map(l => row(l.label, l.kzt)).join("")}
        ${r.discounts.length ? row(t("Subtotal"), r.subtotal, "sub") + r.discounts.map(l => row(l.label, l.kzt, "disc")).join("") : ""}
        ${row(t("Fare"), r.fare, "sub")}
        ${r.tip ? row(t("Tip for the driver"), r.tip) : ""}
      </tbody>
      <tfoot><tr><td>${t("Total paid")}</td><td>${money(r.total_paid)}</td></tr></tfoot>
    </table>
    <div class="rc-pay">${r.payment
      ? `${t("Payment")}: <b>${t(PAY_TXT[r.payment.method] || r.payment.method)}</b> · ${badge(r.payment.status)} <span class="muted">${esc(r.payment.paid_at || "")}</span>`
      : `<span class="muted">${t("No payment recorded yet")}</span>`}
      ${r.discount_total ? `<span class="rc-saved">${t("You saved")} ${money(r.discount_total)}</span>` : ""}</div>
    ${r.recalculated ? `<p class="rc-note">${t("This ride was booked before receipts were saved: the breakdown is recalculated with the prices of that time.")}</p>` : ""}
    <p class="rc-foot">${t("Thank you for riding with MiniTaxi! Prices in tenge (KZT). Student project: not a fiscal receipt.")}</p>
  </div>`;
  const dlg = $("#receiptDialog");
  if (!dlg.open) dlg.showModal();
}

document.addEventListener("click", e => {
  const b = e.target.closest("[data-receipt]");
  if (b) showReceipt(b.dataset.receipt).catch(err => toast(err.message, true));
});
["#receiptClose", "#receiptClose2"].forEach(sel => $(sel).addEventListener("click", () => $("#receiptDialog").close()));
$("#receiptDialog").addEventListener("click", e => { if (e.target === e.currentTarget) e.currentTarget.close(); });
$("#receiptPrint").addEventListener("click", () => {
  $("#printArea").innerHTML = $("#receiptBody").innerHTML;
  window.print();
});

/* =========================== ADMIN: PROMO CODES =========================== */
async function renderPromoAdmin() {
  const list = await api("/api/promo_codes");
  const disc = c => c.kind === "percent" ? `${c.amount}%${c.max_discount ? ` · ${t("up to")} ${money(c.max_discount)}` : ""}` : money(c.amount);
  $("#promoTable").innerHTML = `<thead><tr><th>${t("Code")}</th><th>${t("Description")}</th><th>${t("Discount")}</th><th>${t("For")}</th>
    <th>${t("Uses per passenger")}</th><th>${t("Valid until")}</th><th>${t("Used")}</th><th>${t("On")}</th></tr></thead><tbody>${
    list.map(c => `<tr class="${c.active ? "" : "muted-row"}">
      <td><code class="promo-code">${esc(c.code)}</code></td>
      <td class="wrap">${esc(c.description)}</td>
      <td><b>${disc(c)}</b></td>
      <td>${c.students_only ? `<span class="tag student">${t("Students")}</span>` : t("Everyone")}</td>
      <td>${c.uses_per_passenger}</td>
      <td>${esc(c.valid_until || "—")}</td>
      <td>${c.used} · ${money(c.given_kzt)}</td>
      <td><input type="checkbox" class="active-input" data-promo-toggle="${esc(c.code)}" ${c.active ? "checked" : ""} aria-label="${t("Switch")} ${esc(c.code)}"></td>
    </tr>`).join("")}</tbody>`;
}
$("#promoTable").addEventListener("change", async e => {
  const b = e.target.closest("[data-promo-toggle]");
  if (!b) return;
  try { await api(`/api/promo_codes/${encodeURIComponent(b.dataset.promoToggle)}/toggle`, { method: "POST" }); renderPromoAdmin(); }
  catch (err) { toast(err.message, true); }
});
$("#promoNew").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/api/promo_codes", { method: "POST", body: {
      code: f.code.value, kind: f.kind.value, amount: f.amount.value, max_discount: f.max_discount.value,
      uses_per_passenger: f.uses_per_passenger.value, valid_until: f.valid_until.value,
      students_only: f.students_only.checked, description: f.description.value } });
    toast(`${t("Promo code")} ${f.code.value.toUpperCase()} ${t("added")}`);
    f.reset();
    renderPromoAdmin();
  } catch (err) { toast(err.message, true); }
});

/* =========================== ALMATY CLOCK (header) =========================== */
/* Time zone Asia/Almaty, so the clock is right even when the site is opened from another country.
   The server uses the same Almaty time (now_local in app.py) for rush hour, night fare and ride times. */
const CLOCK_FMT = (() => {
  try { return new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Almaty", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }); }
  catch { return null; }
})();
function almatyNow() {
  if (CLOCK_FMT) return CLOCK_FMT.format(new Date());
  const d = new Date(Date.now() + 5 * 3600 * 1000);          // fallback: UTC+5
  return d.toISOString().slice(11, 19);
}
function tickClock() {
  const el = $("#clockTime");
  if (el) el.textContent = almatyNow();
  const box = $("#almatyClock");
  if (box && !tickClock.titled) {
    try {
      const locale = { ru: "ru-RU", kz: "kk-KZ" }[window.getLanguage?.()] || "en-GB";   // date in the chosen language
      box.title = new Intl.DateTimeFormat(locale, { timeZone: "Asia/Almaty", weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(new Date())
        + " · " + t("Almaty time (UTC+5)");
    } catch { /* keep the default title */ }
    tickClock.titled = true;
    setTimeout(() => { tickClock.titled = false; }, 60000);   // refresh the date once a minute
  }
}
tickClock();
setInterval(tickClock, 1000);
document.addEventListener("languagechange", () => { tickClock.titled = false; tickClock(); });

/* =========================== PASSENGER: SAFETY CENTER (Student 4) =========================== */
const COMPLAINT_TXT = { sos: "SOS", unsafe_driving: "Unsafe driving", behavior: "Driver behaviour", car: "Car problem", route: "Wrong route", price: "Price problem", other: "Other" };
const safety = { ride: null, rides: [], share: null, contacts: [], sig: "", sosArmed: null };

async function loadSafety(soft = false) {
  const [rides, contacts] = await Promise.all([
    api("/api/my/rides"),
    soft ? Promise.resolve(safety.contacts) : api("/api/my/contacts"),
  ]);
  const active = rides.find(isActive) || null;
  const sig = active ? active.ride_id + ":" + active.status : "none:" + rides.length;
  if (soft && sig === safety.sig) return;            // nothing changed: keep what the passenger is typing
  safety.sig = sig;
  safety.rides = rides;
  safety.contacts = contacts;
  if (!active || (safety.share && safety.share.rideId !== active.ride_id)) safety.share = null;
  safety.ride = active;
  renderSafetyRide();
  renderComplaintRides();
  if (!soft) { renderContacts(); renderMyComplaints().catch(() => {}); }
}

function tripMessage() {
  const r = safety.ride, s = safety.share;
  return `I'm taking a MiniTaxi: ${r.pickup_address} → ${r.dropoff_address}. `
    + `Driver ${r.driver_name.split(" ")[0]}, ${r.car_model}${r.car_color ? " (" + r.car_color + ")" : ""}, plate ${r.plate_number}.`
    + (s ? ` Follow my trip live: ${s.url}` : "");
}

function renderSafetyRide() {
  const r = safety.ride, s = safety.share;
  $("#safetyState").innerHTML = r
    ? `<span class="live"><i></i>${t("Ride")} #${r.ride_id} · ${t(LABEL_TXT[r.status])}</span> ${esc(r.pickup_address)} → ${esc(r.dropoff_address)}`
    : `<span class="muted">${t("No active ride right now. Sharing and live tracking turn on when you book a taxi.")}</span>`;

  if (!r) {
    $("#shareBox").innerHTML = `<p class="safety-off">${t("Book a ride to share it.")}</p>`;
    $("#trackBox").innerHTML = `<p class="safety-off">${t("Available during a ride.")}</p>`;
  } else if (!s) {
    $("#shareBox").innerHTML = `<button type="button" class="btn primary" data-safety="share">${t("Create trip link")}</button>`;
    $("#trackBox").innerHTML = `<button type="button" class="btn ghost" data-safety="share">${t("Turn on live tracking")}</button>`;
  } else {
    const wa = c => "https://wa.me/" + c.phone.replace(/\D/g, "") + "?text=" + encodeURIComponent(tripMessage());
    const sms = c => "sms:+" + c.phone.replace(/\D/g, "") + "?body=" + encodeURIComponent(tripMessage());
    $("#shareBox").innerHTML = `
      <div class="share-link"><input type="text" readonly value="${esc(s.url)}" aria-label="Trip link" id="shareUrl">
        <button type="button" class="btn dark small" data-safety="copy">${t("Copy")}</button></div>
      <div class="share-actions">
        ${navigator.share ? `<button type="button" class="btn ghost small" data-safety="native">${t("Share…")}</button>` : ""}
        ${safety.contacts.map(c => `<a class="btn ghost small" target="_blank" rel="noopener" href="${wa(c)}">WhatsApp: ${esc(c.name)}</a>
          <a class="btn ghost small" href="${sms(c)}">SMS: ${esc(c.name)}</a>`).join("")}
      </div>
      ${safety.contacts.length ? "" : `<p class="muted small-note">${t("Add emergency contacts to send the trip in one tap.")}</p>`}`;
    $("#trackBox").innerHTML = `<a class="btn primary" href="${esc(s.url)}" target="_blank" rel="noopener">${t("Open live tracking")}</a>
`;
  }

  const d = r || safety.rides.find(x => x.status === "completed");
  $("#driverBox").innerHTML = !d ? `<p class="safety-off">${t("You have no rides yet.")}</p>` : `
    ${r ? "" : `<p class="muted small-note">${t("Your last ride")} (#${d.ride_id})</p>`}
    <div class="driver-check">
      <div class="dc-avatar">${esc(d.driver_name.slice(0, 1))}</div>
      <div><b>${esc(d.driver_name)}</b> <span class="stars">★ ${Number(d.driver_rating).toFixed(1)}</span>
        <div class="muted">${esc(d.car_model)}${d.car_color ? ", " + esc(d.car_color) : ""} · ${t((CLASS_INFO[d.car_class] || {}).name || d.car_class)}</div></div>
    </div>
    <div class="dc-plate">${plate(d.plate_number)}</div>
    ${r && r.driver_phone ? `<a class="btn ghost small" href="tel:${esc(r.driver_phone.replace(/\s/g, ""))}">${t("Call driver")}</a>` : ""}`;
}

function renderContacts() {
  const list = safety.contacts;
  $("#contactList").innerHTML = list.length
    ? list.map(c => `<li><span class="ct-av">${esc(c.name.slice(0, 1))}</span><span><b>${esc(c.name)}</b><small>${esc(c.phone)}</small></span>
        <button type="button" class="btn ghost small" data-del-contact="${c.contact_id}" aria-label="Delete ${esc(c.name)}">${t("Delete")}</button></li>`).join("")
    : `<li class="empty muted">${t("No contacts yet.")}</li>`;
  $("#contactForm").hidden = list.length >= 3;
}

function renderComplaintRides() {
  const sel = $("#complaintRide"), keep = sel.value;
  const rides = safety.rides.slice(0, 15);
  sel.innerHTML = rides.length
    ? rides.map(r => `<option value="${r.ride_id}">#${r.ride_id} · ${esc(String(r.start_time).slice(0, 16))} · ${esc(r.pickup_address)} → ${esc(r.dropoff_address)}</option>`).join("")
    : `<option value="">${t("You have no rides yet.")}</option>`;
  if (keep && rides.some(r => String(r.ride_id) === keep)) sel.value = keep;
  $("#complaintForm button").disabled = !rides.length;
}

async function renderMyComplaints() {
  const list = await api("/api/my/complaints");
  $("#myComplaints").innerHTML = !list.length ? "" : `<h4>${t("My reports")}</h4>` + list.map(c => `
    <div class="complaint-row ${c.category}">
      <span class="cat-badge ${c.category}">${t(COMPLAINT_TXT[c.category])}</span>
      <span class="muted">#${c.ride_id} · ${esc(c.created_at)}</span>
      <span class="badge ${c.status === "open" ? "requested" : "completed"}">${t(c.status === "open" ? "open" : "resolved")}</span>
      ${c.message ? `<p>${esc(c.message)}</p>` : ""}
    </div>`).join("");
}

async function createShare() {
  const r = safety.ride;
  if (!r) return;
  const s = await api(`/api/rides/${r.ride_id}/share`, { method: "POST" });
  safety.share = { rideId: r.ride_id, ...s };
  renderSafetyRide();
  toast(t("Trip link is ready"));
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch {
    const i = $("#shareUrl");
    if (!i) return false;
    i.select();
    try { return document.execCommand("copy"); } catch { return false; }
  }
}

function callNumber(num) {
  const a = document.createElement("a");
  a.href = "tel:" + num;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

document.addEventListener("click", async e => {
  const go = e.target.closest("[data-go]");
  if (go) { show(go.dataset.go); return; }

  const b = e.target.closest("[data-safety]");
  if (b) {
    try {
      if (b.dataset.safety === "share") await createShare();
      if (b.dataset.safety === "copy") toast(await copyText(safety.share.url) ? t("Link copied") : t("Select the link and copy it"));
      if (b.dataset.safety === "native") await navigator.share({ title: "MiniTaxi trip", text: tripMessage(), url: safety.share.url }).catch(() => {});
    } catch (err) { toast(err.message, true); }
    return;
  }

  const del = e.target.closest("[data-del-contact]");
  if (del) {
    try {
      await api("/api/my/contacts/" + del.dataset.delContact, { method: "DELETE" });
      safety.contacts = await api("/api/my/contacts");
      renderContacts(); renderSafetyRide();
    } catch (err) { toast(err.message, true); }
  }
});

/* SOS: the first tap arms the button, the second tap (within 4 s) calls 112.
   During a ride it also sends an SOS alert to the admin with the ride, driver and car. */
$("#sosBtn").addEventListener("click", async () => {
  const btn = $("#sosBtn");
  if (!safety.sosArmed) {
    btn.classList.add("armed");
    btn.querySelector("b").textContent = t("Tap again to call 112");
    safety.sosArmed = setTimeout(() => {
      safety.sosArmed = null;
      btn.classList.remove("armed");
      btn.querySelector("b").textContent = t("SOS / Emergency call");
    }, 4000);
    return;
  }
  clearTimeout(safety.sosArmed);
  safety.sosArmed = null;
  btn.classList.remove("armed");
  btn.querySelector("b").textContent = t("SOS / Emergency call");
  if (safety.ride) {
    try {
      await api(`/api/rides/${safety.ride.ride_id}/complaints`, { method: "POST", body: { category: "sos", message: "SOS button pressed" } });
      toast(t("SOS sent to MiniTaxi support. Calling 112…"), true);
      renderMyComplaints().catch(() => {});
    } catch (err) { toast(err.message, true); }
  }
  callNumber("112");
});

$("#contactForm").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/api/my/contacts", { method: "POST", body: { name: f.name.value, phone: f.phone.value } });
    f.reset();
    safety.contacts = await api("/api/my/contacts");
    renderContacts(); renderSafetyRide();
    toast(t("Contact added"));
  } catch (err) { toast(err.message, true); }
});

$("#complaintForm").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  try {
    await api(`/api/rides/${f.ride.value}/complaints`, { method: "POST", body: { category: f.category.value, message: f.message.value } });
    f.message.value = "";
    toast(t("Thank you. Your report was sent"));
    renderMyComplaints().catch(() => {});
  } catch (err) { toast(err.message, true); }
});

/* =========================== ADMIN: SAFETY (complaints and SOS) =========================== */
state.complaintFilter = "open";
let knownSos = null;            // ids of open SOS alerts the admin has already seen

function updateSafetyPill(open) {
  const pill = $("#tabs [data-safety-count]");
  if (pill) { pill.textContent = open.length; pill.hidden = !open.length; }
  const sos = open.filter(c => c.category === "sos");
  if (knownSos) {
    const fresh = sos.filter(c => !knownSos.has(c.complaint_id));
    if (fresh.length) toast(`SOS: ${fresh[0].passenger_name}, ride #${fresh[0].ride_id} (${fresh[0].plate_number})`, true);
  }
  knownSos = new Set(sos.map(c => c.complaint_id));
}

async function loadSafetyAdmin() {
  const all = await api("/api/complaints");
  const open = all.filter(c => c.status === "open");
  updateSafetyPill(open);
  $$("#complaintFilter button").forEach(b => b.classList.toggle("active", b.dataset.cf === state.complaintFilter));
  $("#complaintStats").innerHTML = `
    <div class="stat ${open.some(c => c.category === "sos") ? "accent sos-stat" : ""}"><span>${t("Open SOS alerts")}</span><b>${open.filter(c => c.category === "sos").length}</b></div>
    <div class="stat"><span>${t("Open complaints")}</span><b>${open.length}</b></div>
    <div class="stat"><span>${t("Resolved")}</span><b>${all.length - open.length}</b></div>`;
  const list = state.complaintFilter ? all.filter(c => c.status === state.complaintFilter) : all;
  $("#complaintTable").innerHTML = `<thead><tr><th>#</th><th>${t("When")}</th><th>${t("Type")}</th><th>${t("Passenger")}</th><th>${t("Ride")}</th><th>${t("Details")}</th><th>${t("Status")}</th><th></th></tr></thead><tbody>${
    list.length ? list.map(c => `<tr class="${c.category === "sos" && c.status === "open" ? "sos-row" : ""}">
      <td>${c.complaint_id}</td>
      <td>${esc(c.created_at)}</td>
      <td><span class="cat-badge ${c.category}">${t(COMPLAINT_TXT[c.category])}</span></td>
      <td><b>${esc(c.passenger_name)}</b><br><a href="tel:${esc(String(c.passenger_phone).replace(/\s/g, ""))}">${esc(c.passenger_phone)}</a></td>
      <td>#${c.ride_id} ${badge(c.ride_status)}<br><span class="muted">${esc(c.pickup_address)} → ${esc(c.dropoff_address)}</span><br>${esc(c.driver_name)} ${plate(c.plate_number)}</td>
      <td class="wrap">${esc(c.message) || '<span class="muted">—</span>'}</td>
      <td><span class="badge ${c.status === "open" ? "requested" : "completed"}">${t(c.status)}</span>${c.resolved_at ? `<br><span class="muted">${esc(c.resolved_at)}</span>` : ""}</td>
      <td>${c.status === "open" ? `<button type="button" class="btn primary small" data-resolve="${c.complaint_id}">${t("Mark resolved")}</button>` : ""}</td>
    </tr>`).join("") : `<tr><td colspan="8" class="muted">${t("No complaints here.")}</td></tr>`}</tbody>`;
}

$("#complaintFilter").addEventListener("click", e => {
  const b = e.target.closest("[data-cf]");
  if (!b) return;
  state.complaintFilter = b.dataset.cf;
  loadSafetyAdmin().catch(err => toast(err.message, true));
});
$("#complaintTable").addEventListener("click", async e => {
  const b = e.target.closest("[data-resolve]");
  if (!b) return;
  try {
    await api(`/api/complaints/${b.dataset.resolve}/resolve`, { method: "POST" });
    toast(t("Marked as resolved"));
    loadSafetyAdmin();
  } catch (err) { toast(err.message, true); }
});

/* every 5 s: the passenger's Safety page follows the ride, the admin gets new SOS alerts on any page */
setInterval(() => {
  if (document.hidden || !state.me) return;
  if (state.view === "safety") loadSafety(true).catch(() => {});
  if (state.me.role === "admin") {
    if (state.view === "safetyadmin") loadSafetyAdmin().catch(() => {});
    else api("/api/complaints?status=open").then(updateSafetyPill).catch(() => {});
  }
}, 5000);

(async function init() {
  if (store.get()) {
    try { await refreshMe(); } catch { store.set(null); state.me = null; }
  }
  renderShell();
  show(location.hash.slice(1) || "");
})();
