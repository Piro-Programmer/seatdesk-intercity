// SeatDesk role dashboards: passenger desk, operator control room, conductor manifest.
// Loaded between api.js and app.js: it uses functions from both, but only once the page is
// running. API data is only ever written as text nodes or attributes, never as HTML.

const deskSection = document.getElementById("desk");
const deskKicker = document.getElementById("desk-kicker");
const deskTitle = document.getElementById("desk-title");
const deskSub = document.getElementById("desk-sub");
const deskActions = document.getElementById("desk-actions");
const deskBody = document.getElementById("desk-body");
const roleBadge = document.getElementById("role-badge");
const navLinks = document.getElementById("nav-links");
const confirmDialog = document.getElementById("confirm-dialog");

const ROLES = {
  passenger: { icon: "person", links: [["Find trips", "#search"], ["My trips", "#top"]] },
  operator: { icon: "monitor", links: [["Overview", "#top"], ["Departures", "#departures"], ["Bookings", "#bookings"]] },
  conductor: { icon: "list", links: [] },
};
const STATUSES = ["held", "confirmed", "boarded", "completed", "cancelled"];
const PAGE_SIZE = 10;

const desk = newDeskState();
let deskRun = 0; // raised on every load and sign-out, so a late answer is ignored

function newDeskState() {
  return {
    user: null, now: "", data: null,
    filter: "all", page: 1,                                    // bookings tables
    view: "manifest", tripId: null, tab: "confirmed", find: "", // conductor
  };
}

// ---------------------------------------------------------------- building elements

// el("p", "class names", ...children) or el("a", {class, href, ...}, ...children)
function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  const attrs = typeof attributes === "string" ? { class: attributes } : attributes || {};
  Object.entries(attrs).forEach(([name, value]) => {
    if (value === null || value === undefined || value === false) return;
    node.setAttribute(name, value === true ? "" : value);
  });
  if (tag === "button" && !attrs.type) node.type = "button";
  children.flat().forEach(child => {
    if (child !== null && child !== undefined && child !== false) node.append(child);
  });
  return node;
}

const SVG_NS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs) {
  const node = document.createElementNS(SVG_NS, tag);
  Object.entries(attrs).forEach(([name, value]) => node.setAttribute(name, value));
  return node;
}

const ICONS = {
  person: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
  monitor: "M4 4h16v12H4ZM8 20h8M12 16v4",
  list: "M5 3h14v18H5ZM9 8h6M9 12h6M9 16h4",
  bus: "M4 17V7a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v10ZM4 12h16M7 20v-3M17 20v-3",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM20 20l-3.5-3.5",
  arrow: "M5 12h14M13 6l6 6-6 6",
  check: "m5 12 5 5 9-10",
  refresh: "M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5",
};
function icon(name) {
  const svg = svgEl("svg", { viewBox: "0 0 24 24", class: "ico", "aria-hidden": "true" });
  svg.appendChild(svgEl("path", { d: ICONS[name] }));
  return svg;
}

// A horizontal bar. parts = [[value, class name], ...] out of `total`.
function bar(parts, total, label) {
  const svg = svgEl("svg", {
    viewBox: "0 0 100 10", preserveAspectRatio: "none", class: "bar", role: "img", "aria-label": label,
  });
  let x = 0;
  parts.forEach(([value, name]) => {
    const width = total ? (value / total) * 100 : 0;
    svg.appendChild(svgEl("rect", { x: x, y: 0, width: width, height: 10, class: name }));
    x += width;
  });
  return svg;
}

function flapClock(time, label) {
  return el("span", { class: "flaps", role: "img", "aria-label": label || time },
    time.split("").map(ch => el("span", { "aria-hidden": "true" }, ch)));
}

function chip(status, text) {
  return el("span", "chip chip-" + status, text || capital(status));
}

// ---------------------------------------------------------------- formatting

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// API times are plain "YYYY-MM-DD HH:MM:SS" desk-clock text; UTC avoids any local shift.
function parseTime(text) {
  const p = text.split(/\D/).map(Number);
  return new Date(Date.UTC(p[0], p[1] - 1, p[2], p[3], p[4], p[5] || 0));
}
function minutesBetween(from, to) { return Math.round((parseTime(to) - parseTime(from)) / 60000); }
function formatDay(text) {
  const d = parseTime(text);
  return DAYS[d.getUTCDay()] + " " + d.getUTCDate() + " " + MONTHS[d.getUTCMonth()];
}
function clock(text) { return text.slice(11, 16); }
function formatWhen(text) { return formatDay(text) + ", " + clock(text); }
function money(amount) { return "INR " + amount.toLocaleString("en-IN"); }
function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }
function capital(text) { return text.charAt(0).toUpperCase() + text.slice(1); }
function routeName(x) { return x.origin + " to " + x.destination; }
function coach(x) { return x.operator + " · " + x.bus_type; }

// ---------------------------------------------------------------- role switching

// Dresses the page for a role, or back to the public page when role is null.
function setRole(role) {
  const known = ROLES[role] ? role : null;
  if (known) document.documentElement.dataset.role = known;
  else delete document.documentElement.dataset.role;

  roleBadge.hidden = !known;
  roleBadge.replaceChildren(...(known ? [icon(ROLES[known].icon), capital(known)] : []));
  const links = known ? ROLES[known].links : [["Trips", "#results"]];
  navLinks.replaceChildren(...links.map(([text, href]) =>
    el("a", { class: "nav-link", href: href }, text)));
  if (!known) deskSection.hidden = true;
}

// The role written in the token, so the right page can start loading straight away.
// It is only a hint: /auth/me confirms it, and the API checks the role on every request.
function tokenRole(token) {
  try {
    return JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).role;
  } catch (err) {
    return null;
  }
}

// Reads who is signed in and, at the same time, the dashboard their token suggests.
function openDesk() {
  const run = ++deskRun;
  const token = getToken();
  const hint = tokenRole(token);
  const early = ROLES[hint] ? LOADERS[hint](token) : null;
  if (early) {
    early.catch(() => {}); // reported below, once we know who this is
    setRole(hint);
  }
  if (document.documentElement.dataset.role) { // a returning visitor: their page is still empty
    deskTitle.textContent = "Opening your desk…";
    deskSection.hidden = false;
  }
  return noticeIfSlow(ok(getMe(token)).then(user => {
    if (run !== deskRun) return;
    desk.user = user;
    saveRole(user.role);
    setRole(user.role);
    if (!early || hint !== user.role) return loadDesk();
    return early.then(data => {
      if (run !== deskRun) return;
      desk.data = data;
      renderDesk();
    });
  })).catch(err => {
    if (run !== deskRun) return;
    deskTitle.textContent = "Could not open your desk";
    deskError(err);
  });
}

function closeDesk() {
  deskRun += 1;
  Object.assign(desk, newDeskState());
  [deskActions, deskBody].forEach(node => node.replaceChildren());
  [deskKicker, deskTitle, deskSub].forEach(node => { node.textContent = ""; });
  if (confirmDialog.open) confirmDialog.close();
  setRole(null);
}

// Unwraps {status, data}: the body on success, otherwise an Error carrying the status.
function ok(request) {
  return request.then(result => {
    if (result.status >= 200 && result.status < 300) return result.data;
    const err = new Error(detailText(result.data, "Something went wrong"));
    err.status = result.status;
    throw err;
  });
}

function deskError(err) {
  if (err.status === 401) {
    endSession();
    setMessage("Your session has ended. Please sign in again.", "error");
  } else if (err.status) {
    setMessage(err.message, "error");
  } else {
    console.error(err);
    setMessage("Could not reach SeatDesk", "error");
  }
}

// ---------------------------------------------------------------- loading

const LOADERS = { passenger: loadPassenger, operator: loadOperator, conductor: loadConductor };
const RENDERERS = { passenger: renderPassenger, operator: renderOperator, conductor: renderConductor };

function loadDesk() {
  if (!desk.user || !LOADERS[desk.user.role]) return Promise.resolve();
  const run = ++deskRun;
  deskBody.setAttribute("aria-busy", "true");
  return LOADERS[desk.user.role](getToken()).then(data => {
    if (run !== deskRun) return;
    desk.data = data;
    renderDesk();
  }).catch(err => { if (run === deskRun) deskError(err); })
    .finally(() => { if (run === deskRun) deskBody.removeAttribute("aria-busy"); });
}

// Redraws from desk.data, keeping keyboard focus on the same control when it still exists.
function renderDesk() {
  const active = document.activeElement;
  const hadFocus = deskSection.contains(active);
  const key = hadFocus ? active.dataset.key : null;
  const caret = key && active.matches("input") ? active.selectionStart : null;

  deskSection.hidden = false;
  RENDERERS[desk.user.role](desk.data);

  if (!hadFocus) return;
  const again = key && deskSection.querySelector('[data-key="' + key + '"]:not([disabled])');
  (again || deskTitle).focus({ preventScroll: true });
  if (again && caret !== null) again.setSelectionRange(caret, caret);
}

function setHead(kicker, title, sub, actions) {
  deskKicker.textContent = kicker;
  deskTitle.textContent = title;
  deskSub.textContent = sub;
  deskActions.replaceChildren(...actions);
}

function clockLabel() { return formatDay(desk.now) + " · " + clock(desk.now); }

// ---------------------------------------------------------------- actions

// For boarding, where a conductor taps down a list: shows the new status at once, saves it in
// the background, and puts it back if the API refuses.
const saving = new Map(); // booking id -> its save still in flight

function moveBooking(id, from, to) {
  const owner = desk.user;
  const token = getToken();
  stopLoading(); // an answer already on its way would show the old status
  showStatus(id, from, to);
  const save = (saving.get(id) || Promise.resolve()).then(() => ok(setBookingStatus(id, to, token)));
  saving.set(id, save);
  const finished = () => { if (saving.get(id) === save) saving.delete(id); };
  save.then(() => {
    finished();
    if (desk.user !== owner) return;
    setMessage("Booking #" + id + (to === "boarded" ? " is on board" : " is completed"), "success");
    if (saving.size === 0) loadDesk();
  }, err => {
    finished();
    if (desk.user !== owner) return;
    showStatus(id, to, from);
    const refresh = err.status && err.status !== 401 ? loadDesk() : Promise.resolve();
    refresh.then(() => { if (desk.user === owner) deskError(err); });
  });
}

// Changes one booking in the data on screen. Does nothing if it is no longer at `from`.
function showStatus(id, from, to) {
  const data = desk.data;
  if (data.manifest) {
    const row = data.manifest.rows.find(r => r.booking_id === id && r.status === from);
    if (!row) return;
    row.status = to;
    const change = row.seats * (isOnBoard({ status: to }) - isOnBoard({ status: from }));
    [data.manifest.trip, data.trips.items.find(t => t.id === data.manifest.trip.id)]
      .forEach(trip => { if (trip) trip.seats_boarded += change; });
  } else if (data.bookings) {
    const row = data.bookings.items.find(b => b.id === id && b.status === from);
    if (!row) return;
    row.status = to;
    const counts = data.summary.bookings_by_status;
    counts[from] -= 1;
    counts[to] = (counts[to] || 0) + 1;
  }
  renderDesk();
}

function stopLoading() {
  deskRun += 1;
  deskBody.removeAttribute("aria-busy");
}

// Runs one API call for a button: blocks a second press, reports, then reloads.
function act(button, request, successText) {
  if (button.getAttribute("aria-disabled") === "true") return;
  button.setAttribute("aria-disabled", "true");
  button.classList.add("is-busy");
  const owner = desk.user;
  const passenger = owner.role === "passenger";
  ok(request(getToken())).then(data => {
    if (desk.user !== owner) return;
    setMessage(successText(data), "success");
    if (passenger) loadTrips(false); // seats left may have changed
    loadDesk().then(() => {
      button.removeAttribute("aria-disabled");
      button.classList.remove("is-busy");
    });
  }).catch(err => {
    button.removeAttribute("aria-disabled");
    button.classList.remove("is-busy");
    if (desk.user !== owner) return;
    // A refused action usually means the booking changed elsewhere: show its current state.
    const refresh = err.status && err.status !== 401 ? loadDesk() : Promise.resolve();
    refresh.then(() => deskError(err));
  });
}

// Asks before anything that cannot be undone. Resolves to true or false.
function ask(title, text, yes) {
  document.getElementById("confirm-title").textContent = title;
  document.getElementById("confirm-text").textContent = text;
  document.getElementById("confirm-yes").textContent = yes;
  confirmDialog.showModal();
  return new Promise(resolve => {
    const answered = new AbortController();
    const answer = agreed => { answered.abort(); resolve(agreed); };
    const options = { signal: answered.signal };
    confirmDialog.addEventListener("submit", event => answer(event.submitter.value === "yes"), options);
    confirmDialog.addEventListener("close", () => answer(false), options); // Escape, or signed out
  });
}

function askThen(button, title, text, yes, request, successText) {
  ask(title, text, yes).then(agreed => { if (agreed) act(button, request, successText); });
}

// Buttons name what they do with data-do; one listener on the dashboard runs it.
const DESK_ACTIONS = {
  pay(button, id) {
    act(button, token => payBooking(id, token),
      b => "Paid: booking #" + b.id + " is confirmed, " + money(b.amount_inr));
  },
  cancel(button, id) {
    const b = desk.data.items.find(item => item.id === id);
    const refund = b.status === "held" ? "It has not been paid, so there is nothing to refund."
      : b.refund_inr > 0 ? "You get " + money(b.refund_inr) + " back (" + b.refund_percent + "%)."
        : "You will not get a refund: it departs in under 12 hours.";
    askThen(button, "Cancel booking #" + id + "?",
      routeName(b) + ", " + formatWhen(b.departure_at) + ". " + refund, "Cancel booking",
      token => cancelBooking(id, token),
      r => "Booking #" + r.id + " cancelled" + (r.refund_inr ? ", " + money(r.refund_inr) + " refunded" : ""));
  },
  board(button, id) {
    moveBooking(id, "confirmed", "boarded");
  },
  complete(button, id) {
    moveBooking(id, "boarded", "completed");
  },
  release(button) {
    const stale = desk.data.stale.total;
    askThen(button, "Release " + plural(stale, "stale hold") + "?",
      "These unpaid bookings are cancelled and their seats go back on sale. This cannot be undone.",
      "Release", token => releaseStaleHolds(token),
      r => "Released " + plural(r.released, "stale hold"));
  },
  completeTrip(button, id) {
    const trip = desk.data.manifest.trip;
    askThen(button, "Complete this trip?",
      "Every boarded passenger on " + routeName(trip) + " is marked completed. This cannot be undone.",
      "Complete trip",
      // Passengers just boarded must be saved first, or they would be left out.
      token => Promise.allSettled([...saving.values()]).then(() => completeTrip(id, token)),
      r => "Trip complete: " + plural(r.completed, "booking") + " closed");
  },
  refresh() {
    loadDesk();
  },
  filter(button) {
    desk.filter = button.dataset.value;
    desk.page = 1;
    if (desk.user.role === "passenger") renderDesk();
    else loadDesk();
  },
  page(button) {
    desk.page = Number(button.dataset.value);
    loadDesk();
  },
  view(button) {
    desk.view = button.dataset.value;
    renderDesk();
    window.scrollTo(0, 0);
  },
  tab(button) {
    desk.tab = button.dataset.value;
    renderDesk();
  },
  trip(button, id) {
    desk.tripId = id;
    Object.assign(desk, { view: "manifest", tab: "confirmed", find: "" });
    saveDeskTrip(id);
    loadDesk();
    window.scrollTo(0, 0);
  },
  signOut() {
    signOutBtn.click();
  },
};

deskSection.addEventListener("click", event => {
  const button = event.target.closest("[data-do]");
  if (button) DESK_ACTIONS[button.dataset.do](button, Number(button.dataset.id));
});

// {do, id, value} describe the action; `key` keeps focus on the control after a redraw.
function actionButton(className, action, children, extra) {
  const a = Object.assign({}, extra);
  return el("button", Object.assign({
    class: className,
    "data-do": action.do,
    "data-id": action.id,
    "data-value": action.value,
    "data-key": [action.do, action.id, action.value].filter(x => x !== undefined).join("-"),
  }, a), children);
}

function filterChips(options) {
  return el("div", { class: "filters", role: "group", "aria-label": "Filter bookings" },
    options.map(([value, text]) => actionButton("filter", { do: "filter", value: value }, text,
      { "aria-pressed": String(desk.filter === value) })));
}

function table(label, headings, rows) {
  return el("div", { class: "panel table-wrap", role: "region", "aria-label": label, tabindex: "0" },
    el("table", "t",
      el("thead", null, el("tr", null, headings.map(([text, cls]) =>
        el("th", { scope: "col", class: cls }, text)))),
      el("tbody", null, rows)));
}

// ---------------------------------------------------------------- passenger

function loadPassenger(token) {
  return ok(deskBookings(token, { limit: 50 }));
}

function renderPassenger(data) {
  desk.now = data.desk_now;
  const open = data.items
    .filter(b => ["held", "confirmed", "boarded"].includes(b.status) && b.departure_at >= data.desk_now)
    .sort((a, b) => a.departure_at.localeCompare(b.departure_at) || a.id - b.id);
  const holds = open.filter(b => b.status === "held");
  const booked = open.filter(b => b.status !== "held");
  const next = booked[0];
  const later = booked.slice(1);

  const hour = Number(clock(data.desk_now).slice(0, 2));
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const sub = [];
  if (holds.length) sub.push(plural(holds.length, "booking") + " waiting for payment");
  if (booked.length) sub.push(plural(booked.length, "trip") + " coming up");
  setHead("Traveller desk · " + clockLabel(),
    greeting + ", " + desk.user.full_name.split(" ")[0] + ".",
    sub.length ? capital(sub.join(" and ")) + "." : "No trips coming up. Find one below.",
    [el("a", { class: "dbtn solid", href: "#search" }, icon("search"), "Book a new trip")]);

  deskBody.replaceChildren(
    ...holds.map(holdBanner),
    el("div", "cols",
      el("section", { class: "col-main", "aria-labelledby": "next-title" },
        el("h2", { id: "next-title" }, "Next departure"),
        next ? [boardingPass(next), refundLadder(next)]
          : el("p", "blank", "Pay for a held seat or book a trip and your boarding pass appears here."),
        roadCard(data.items)),
      el("section", { class: "col-side", "aria-labelledby": "later-title" },
        el("h2", { id: "later-title" }, "Later"),
        later.length ? later.slice(0, 2).map(laterCard) : el("p", "blank", "Nothing else confirmed yet."),
        later.length > 2 && el("a", { href: "#bookings" }, "See " + plural(later.length - 2, "more trip")))),
    myBookings(data, open));
}

function holdBanner(b) {
  const warning = b.is_stale
    ? "It has been held for over 15 minutes, so the operator may release it at any time."
    : "Pay to confirm it: unpaid holds can be released by the operator.";
  return el("section", { class: "hold", "aria-label": "Booking " + b.id + " on hold" },
    el("span", "hold-icon", icon("clock")),
    el("div", "hold-text",
      el("p", "strong", "Booking #" + b.id + " is on hold, not yet paid"),
      el("p", null, [routeName(b), formatWhen(b.departure_at), coach(b), plural(b.seats, "seat")].join(" · ") + ". " + warning)),
    el("div", "row-btns",
      actionButton("dbtn ink", { do: "pay", id: b.id }, "Pay " + money(b.amount_inr)),
      actionButton("dbtn line", { do: "cancel", id: b.id }, "Cancel hold")));
}

function fact(label, value) {
  return el("div", null, el("dt", null, label), el("dd", null, value));
}

function boardingPass(b) {
  const minutes = minutesBetween(desk.now, b.departure_at);
  const hours = Math.floor(minutes / 60);
  const pad = n => String(n).padStart(2, "0");
  return el("article", "pass",
    el("div", "pass-main",
      el("p", "pass-top", el("span", null, "Booking #" + b.id + " · " + b.status), el("span", null, b.operator)),
      el("div", "pass-route",
        el("div", null, el("span", null, "From"), el("strong", null, b.origin)),
        icon("arrow"),
        el("div", null, el("span", null, "To"), el("strong", null, b.destination))),
      el("dl", "facts",
        fact("Departs", formatWhen(b.departure_at)), fact("Coach", b.bus_type),
        fact("Seats", String(b.seats)), fact("Paid", money(b.amount_inr)))),
    el("div", "pass-stub",
      el("p", "mono-label", "Leaves in"),
      hours < 100 ? flapClock(pad(hours) + ":" + pad(minutes % 60), hours + " hours " + (minutes % 60) + " minutes")
        : el("strong", "big", Math.floor(hours / 24) + " days"),
      el("p", null, "Show booking #" + b.id + " to the conductor when you board.")));
}

function refundLadder(b) {
  if (b.status !== "confirmed") return null;
  const steps = [[90, "90% back", "24 h or more before"], [50, "50% back", "12 to 24 h before"], [0, "No refund", "Under 12 h before"]];
  return el("section", { class: "panel pad", "aria-label": "Cancelling booking " + b.id },
    el("div", "split",
      el("h3", null, "If you cancel #" + b.id + " now"),
      el("p", "strong", b.refund_inr ? money(b.refund_inr) + " back" : "No refund")),
    el("ol", "ladder", steps.map(([percent, title, when]) =>
      el("li", { class: "step step-" + percent, "aria-current": percent === b.refund_percent ? "step" : null },
        el("strong", null, title + (percent === b.refund_percent ? " · you are here" : "")),
        el("span", null, when)))),
    el("div", "row-btns end", actionButton("dbtn line bad", { do: "cancel", id: b.id }, "Cancel booking")));
}

function laterCard(b) {
  const note = b.refund_inr ? "Cancel now for " + money(b.refund_inr) + " back (" + b.refund_percent + "%)" : "No refund if cancelled now";
  return el("article", "panel pad stack",
    el("div", "split", el("span", "mono", "#" + b.id), chip(b.status)),
    el("h3", "route-name", routeName(b)),
    el("p", "soft", [formatWhen(b.departure_at), coach(b), plural(b.seats, "seat"), money(b.amount_inr)].join(" · ")),
    b.status === "confirmed" && el("p", "small", note),
    b.status === "confirmed" && el("div", "row-btns", cancelButton(b, "card")));
}

// `place` tells apart two buttons for the same booking on one page.
function cancelButton(b, place) {
  return actionButton("dbtn line small-btn", { do: "cancel", id: b.id, value: place }, "Cancel",
    { "aria-label": "Cancel booking " + b.id });
}

function roadCard(items) {
  const done = items.filter(b => b.status === "completed");
  const km = done.reduce((sum, b) => sum + b.distance_km, 0);
  return el("div", "road-card",
    el("p", "mono-label", "Your road so far"),
    el("strong", "big", km.toLocaleString("en-IN") + " km"),
    el("p", null, "across " + plural(done.length, "completed trip") + " with SeatDesk"));
}

function myBookings(data, open) {
  const past = data.items.filter(b => !open.includes(b));
  const groups = { all: data.items, upcoming: open, past: past };
  const rows = groups[desk.filter].map(b => el("tr", null,
    el("th", { scope: "row", class: "mono" }, "#" + b.id),
    el("td", "strong", routeName(b)),
    el("td", null, formatWhen(b.departure_at)),
    el("td", "soft", coach(b)),
    el("td", "num", String(b.seats)),
    el("td", "num", b.amount_inr.toLocaleString("en-IN")),
    el("td", null, chip(b.status, b.status === "cancelled" && b.refunded_inr
      ? "Cancelled · " + money(b.refunded_inr) + " back" : null)),
    el("td", null, open.includes(b) && el("div", "row-btns",
      b.status === "held" && actionButton("dbtn solid small-btn", { do: "pay", id: b.id, value: "row" }, "Pay", { "aria-label": "Pay for booking " + b.id }),
      b.status !== "boarded" && cancelButton(b, "row")))));
  return el("section", { class: "stack", id: "bookings", "aria-labelledby": "bookings-title" },
    el("div", "split",
      el("h2", { id: "bookings-title" }, "All my bookings"),
      filterChips([["all", "All " + data.items.length], ["upcoming", "Upcoming " + open.length], ["past", "Past " + past.length]])),
    rows.length
      ? table("My bookings", [["Booking"], ["Route"], ["Departs"], ["Operator · coach"], ["Seats", "num"], ["INR", "num"], ["Status"], ["Action"]], rows)
      : el("p", "blank", "No bookings here yet."),
    data.total > data.items.length && el("p", "soft", "Showing your latest " + data.items.length + " of " + data.total + "."));
}

// ---------------------------------------------------------------- operator

function loadOperator(token) {
  const status = desk.filter === "all" ? "" : desk.filter;
  return Promise.all([
    ok(operatorSummary(token)),
    ok(deskBookings(token, { status: status, page: desk.page, limit: PAGE_SIZE })),
    ok(deskBookings(token, { stale: true, limit: 50 })),
    ok(deskTrips(token)),
  ]).then(([summary, bookings, stale, trips]) => {
    if (bookings.items.length === 0 && desk.page > 1) { // the last row of this page moved away
      desk.page -= 1;
      return loadOperator(token);
    }
    return { summary: summary, bookings: bookings, stale: stale, trips: trips };
  });
}

function renderOperator(data) {
  desk.now = data.trips.desk_now;
  const count = status => data.summary.bookings_by_status[status] || 0;
  const total = STATUSES.reduce((sum, s) => sum + count(s), 0);
  const onSale = data.trips.items.filter(t => !t.departed);
  const unique = list => [...new Set(list)];
  const operators = unique(onSale.map(t => t.operator));
  const routes = unique(onSale.map(routeName));
  const stale = data.stale.total;

  setHead("Control room · desk clock " + clockLabel(), "Operations overview",
    [operators.join(" and "), plural(routes.length, "route"), plural(onSale.length, "trip") + " on sale"].join(" · "),
    [actionButton("dbtn line", { do: "refresh" }, [icon("refresh"), "Refresh"]),
      stale > 0 && actionButton("dbtn warn", { do: "release" }, "Release " + plural(stale, "stale hold"))].filter(Boolean));

  deskBody.replaceChildren(
    el("section", { class: "kpis", "aria-label": "Key figures" },
      kpi("Revenue, net of refunds", money(data.summary.revenue_inr), "ledger charges minus refunds"),
      kpi("Confirmed bookings", String(count("confirmed")), "paid and waiting to board"),
      kpi("Holds waiting for payment", String(count("held")), stale + " older than 15 min", stale > 0),
      kpi("Busiest route", data.summary.busiest_route || "None yet", plural(data.summary.busiest_route_seats, "seat") + " booked")),
    el("div", "cols",
      statusMix(count, total),
      stalePanel(data.stale)),
    departures(data.trips),
    allBookings(data.bookings, count, total));
}

function kpi(label, value, note, warn) {
  return el("div", "panel pad kpi" + (warn ? " is-warn" : ""),
    el("p", "small soft", label), el("strong", null, value), el("p", "small", note));
}

function statusMix(count, total) {
  return el("section", { class: "panel pad stack col-main", "aria-labelledby": "mix-title" },
    el("div", "split", el("h2", { id: "mix-title" }, "Bookings by status"), el("span", "soft", total + " in total")),
    bar(STATUSES.map(s => [count(s), "fill-" + s]), total, STATUSES.map(s => s + " " + count(s)).join(", ")),
    el("dl", "legend", STATUSES.map(s => el("div", null,
      el("dt", null, el("i", "dot fill-" + s), capital(s)), el("dd", null, String(count(s)))))));
}

function stalePanel(stale) {
  const shown = stale.items.slice(0, 4);
  const seats = stale.items.reduce((sum, b) => sum + b.seats, 0);
  if (!stale.total) {
    return el("section", { class: "panel pad stack col-side", "aria-labelledby": "stale-title" },
      el("h2", { id: "stale-title" }, "Stale holds"),
      el("p", "soft", "None. Every unpaid hold is under 15 minutes old."));
  }
  return el("section", { class: "panel pad stack col-side stale", "aria-labelledby": "stale-title" },
    el("h2", { id: "stale-title" }, "Stale holds · older than 15 min"),
    el("ul", null, shown.map(b => el("li", "split",
      el("span", null, el("span", "mono", "#" + b.id), " " + routeName(b)),
      el("span", null, "held " + minutesBetween(b.created_at, desk.now) + " min")))),
    el("p", "small", (stale.total > shown.length ? "And " + (stale.total - shown.length) + " more. " : "")
      + "Releasing cancels them" + (stale.total <= stale.items.length ? " and frees " + plural(seats, "seat") : "")
      + ". They were never charged, so no refund is due."));
}

function departures(trips) {
  const today = trips.items.filter(t => !t.departed && t.departure_at.slice(0, 10) === trips.desk_now.slice(0, 10));
  return el("section", { class: "panel pad stack dep-board", id: "departures", "aria-labelledby": "dep-title" },
    el("div", "split", el("h2", { id: "dep-title" }, "Today's departures"), el("span", "mono-label", "Seats taken / seats")),
    today.length ? el("ol", null, today.map(t => {
      const share = t.seats_taken / t.total_seats;
      const level = share >= .9 ? "high" : share >= .5 ? "mid" : "low";
      return el("li", "load-" + level,
        flapClock(clock(t.departure_at)),
        el("strong", null, t.origin + " → " + t.destination),
        el("span", "dep-coach", coach(t)),
        bar([[t.seats_taken, "fill-load"]], t.total_seats, Math.round(share * 100) + "% full"),
        el("span", "dep-load", share >= 1 ? "FULL" : t.seats_taken + "/" + t.total_seats));
    })) : el("p", "soft", "No more departures today."));
}

function allBookings(page, count, total) {
  const rows = page.items.map(b => el("tr", null,
    el("th", { scope: "row", class: "mono" }, "#" + b.id),
    el("td", null, b.passenger_name),
    el("td", null, el("span", "strong", routeName(b)), el("br"), el("span", "small soft", formatWhen(b.departure_at))),
    el("td", "num", String(b.seats)),
    el("td", "num", b.amount_inr.toLocaleString("en-IN")),
    el("td", null, chip(b.status, b.is_stale ? "Held · stale" : null)),
    el("td", null, bookingAction(b))));
  const first = (page.page - 1) * page.limit + 1;
  return el("section", { class: "stack", id: "bookings", "aria-labelledby": "bookings-title" },
    el("div", "split",
      el("h2", { id: "bookings-title" }, "All bookings"),
      filterChips([["all", "All " + total]].concat(STATUSES.map(s => [s, capital(s) + " " + count(s)])))),
    rows.length
      ? table("All bookings", [["Booking"], ["Passenger"], ["Trip"], ["Seats", "num"], ["INR", "num"], ["Status"], ["Action"]], rows)
      : el("p", "blank", "No " + (desk.filter === "all" ? "" : desk.filter + " ") + "bookings."),
    rows.length > 0 && el("div", "split",
      el("span", "soft", "Showing " + first + " to " + (first + rows.length - 1) + " of " + page.total),
      el("div", "row-btns",
        page.page > 1 && actionButton("dbtn line small-btn", { do: "page", value: page.page - 1 }, "Previous"),
        first + rows.length - 1 < page.total && actionButton("dbtn line small-btn", { do: "page", value: page.page + 1 }, "Next"))));
}

function bookingAction(b) {
  if (b.status === "confirmed") {
    return actionButton("dbtn line small-btn", { do: "board", id: b.id }, "Mark boarded", { "aria-label": "Mark booking " + b.id + " boarded" });
  }
  if (b.status === "boarded") {
    return actionButton("dbtn line small-btn", { do: "complete", id: b.id }, "Mark completed", { "aria-label": "Mark booking " + b.id + " completed" });
  }
  const notes = {
    held: b.is_stale ? "Release with stale holds" : "Waiting for payment",
    completed: "No action",
    cancelled: b.refunded_inr ? "Refunded " + money(b.refunded_inr) : "No refund",
  };
  return el("span", "small soft", notes[b.status] || "");
}

// ---------------------------------------------------------------- conductor

function loadConductor(token) {
  // Ask for the likely trip together with the list instead of waiting for the list first.
  const guess = desk.tripId || getDeskTrip();
  const guessed = guess ? ok(tripManifest(guess, token)) : null;
  if (guessed) guessed.catch(() => {}); // a trip that no longer exists is simply not used
  return ok(deskTrips(token)).then(trips => {
    const known = id => trips.items.some(t => t.id === id);
    const upcoming = trips.items.filter(t => !t.departed);
    const usual = upcoming.find(t => t.seats_paid > 0) || upcoming[0] || trips.items[0];
    if (!known(desk.tripId)) desk.tripId = known(getDeskTrip()) ? getDeskTrip() : usual ? usual.id : null;
    if (desk.tripId === null) return { trips: trips, manifest: null };
    const wanted = desk.tripId === guess ? guessed : ok(tripManifest(desk.tripId, token));
    return wanted.then(manifest => ({ trips: trips, manifest: manifest }));
  });
}

function renderConductor(data) {
  desk.now = data.trips.desk_now;
  const titles = { manifest: "On board, " + desk.user.full_name, trips: "Pick a trip", account: "Account" };
  setHead((desk.view === "manifest" ? "Boarding · " : "On board · ") + clockLabel(), titles[desk.view], "", []);
  const views = { manifest: manifestView, trips: tripsView, account: accountView };
  deskBody.replaceChildren(...views[desk.view](data), tabBar());
}

function tabBar() {
  return el("nav", { class: "tabbar", "aria-label": "Conductor" },
    [["manifest", "Manifest", "list"], ["trips", "Trips", "bus"], ["account", "Account", "person"]].map(([value, text, name]) =>
      actionButton("tabbar-btn", { do: "view", value: value }, [icon(name), text],
        { "aria-current": desk.view === value ? "page" : null })));
}

const isOnBoard = row => row.status === "boarded" || row.status === "completed";

function manifestView(data) {
  if (!data.manifest) return [el("p", "blank", "There are no trips yet.")];
  const trip = data.manifest.trip;
  const rows = data.manifest.rows;
  const boarded = rows.filter(r => r.status === "boarded").length;
  const list = el("ul", { class: "manifest", "aria-live": "polite" });
  const find = el("input", {
    id: "find", type: "text", "data-key": "find", autocomplete: "off",
    placeholder: "Booking number or name",
  });
  find.value = desk.find;
  find.addEventListener("input", () => {
    desk.find = find.value;
    fillManifest(list, rows);
  });
  fillManifest(list, rows);

  const tabs = [
    ["confirmed", "To board", rows.filter(r => r.status === "confirmed").length],
    ["boarded", "Boarded", rows.filter(isOnBoard).length],
    ["held", "Not paid", rows.filter(r => r.status === "held").length],
  ];
  const left = trip.seats_paid - trip.seats_boarded;
  return [
    el("section", { class: "trip-now", "aria-label": "Current trip" },
      el("div", "trip-now-head", flapClock(clock(trip.departure_at)), el("strong", null, trip.origin + " → " + trip.destination)),
      el("p", null, formatDay(trip.departure_at) + " · " + coach(trip) + " · " + trip.total_seats + " seats"),
      el("div", "split", el("strong", null, trip.seats_boarded + " of " + plural(trip.seats_paid, "seat") + " boarded"), el("span", null, left ? left + " to go" : "")),
      bar([[trip.seats_boarded, "fill-load"]], trip.seats_paid, trip.seats_boarded + " of " + trip.seats_paid + " seats boarded"),
      actionButton("link-btn", { do: "view", value: "trips" }, "Switch trip", { "data-key": "switch" })),
    el("div", "find", el("label", { for: "find" }, "Find a booking"), el("div", "find-box", icon("search"), find)),
    el("div", { class: "seg", role: "group", "aria-label": "Show passengers" }, tabs.map(([value, text, n]) =>
      actionButton("seg-btn", { do: "tab", value: value }, text + " " + n, { "aria-pressed": String(desk.tab === value) }))),
    list,
    el("div", "finish",
      actionButton("dbtn ink tall", { do: "completeTrip", id: trip.id }, "Arrived in " + trip.destination + " · complete trip", { disabled: boarded === 0 }),
      el("p", "small soft", boarded ? "Marks " + plural(boarded, "boarded booking") + " as completed" : "Available once someone has boarded")),
  ];
}

// A search looks through everyone on the trip; otherwise the chosen tab decides.
function fillManifest(list, rows) {
  const query = desk.find.trim().toLowerCase().replace(/^#/, "");
  const shown = rows.filter(r => {
    if (query) return String(r.booking_id).startsWith(query) || r.passenger_name.toLowerCase().includes(query);
    return desk.tab === "boarded" ? isOnBoard(r) : r.status === desk.tab;
  });
  const empty = query ? "Nobody on this trip matches that."
    : { confirmed: "Everyone who paid is on board.", boarded: "Nobody has boarded yet.", held: "No unpaid holds." }[desk.tab];
  list.replaceChildren(...(shown.length ? shown.map(manifestRow)
    : [el("li", "blank", rows.length || query ? empty : "Nobody has booked this trip yet.")]));
}

function manifestRow(r) {
  const head = el("div", "split", el("strong", "pax", r.passenger_name), el("span", "mono", "#" + r.booking_id));
  if (r.status === "confirmed") {
    return el("li", "pax-card", head,
      el("p", "soft", plural(r.seats, "seat") + " · paid " + money(r.amount_inr)),
      actionButton("dbtn solid tall", { do: "board", id: r.booking_id }, [icon("arrow"), "Board " + plural(r.seats, "seat")],
        { "aria-label": "Board " + r.passenger_name + ", booking " + r.booking_id + ", " + plural(r.seats, "seat") }));
  }
  if (r.status === "held") {
    return el("li", "pax-card is-held", head,
      el("p", "strong", "Held, not paid · cannot board"),
      el("p", "soft", "Ask the passenger to pay in SeatDesk first."));
  }
  return el("li", "pax-card is-on", el("span", "tick", icon("check")),
    el("div", null, head, el("p", "strong", (r.status === "completed" ? "Completed" : "Boarded") + " · " + plural(r.seats, "seat"))));
}

function tripsView(data) {
  const days = [...new Set(data.trips.items.map(t => t.departure_at.slice(0, 10)))];
  const today = data.trips.desk_now.slice(0, 10);
  // Today first, then the days ahead, then departed trips.
  days.sort((a, b) => (a < today) - (b < today) || a.localeCompare(b));
  return days.map(day => el("section", "stack",
    el("h2", null, formatDay(day + " 00:00:00") + (day === today ? " · today" : day < today ? " · departed" : "")),
    el("div", "trip-pick", data.trips.items.filter(t => t.departure_at.startsWith(day)).map(t =>
      actionButton("pick", { do: "trip", id: t.id }, [
        el("span", "mono", clock(t.departure_at)),
        el("span", null, el("strong", null, t.origin + " → " + t.destination), el("small", null, coach(t))),
        el("span", "mono", t.seats_boarded + "/" + t.seats_paid),
      ], { "aria-current": t.id === desk.tripId ? "true" : null,
        "aria-label": clock(t.departure_at) + " " + routeName(t) + ", " + coach(t) + ", " + t.seats_boarded + " of " + t.seats_paid + " seats boarded" })))));
}

function accountView() {
  return [el("section", "panel pad stack",
    el("h2", null, desk.user.full_name),
    el("p", "soft", desk.user.email),
    el("p", null, "Signed in as a conductor."),
    actionButton("dbtn ink tall", { do: "signOut" }, "Sign out"))];
}
