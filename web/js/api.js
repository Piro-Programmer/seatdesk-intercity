// SeatDesk API client: the API base address and every function that calls fetch.
// Loaded before app.js as a classic script, so app.js can use these names directly.

// Run locally (http://localhost:5500) the page talks to the local API; the hosted copy
// of the page talks to the hosted API.
const LOCAL_API = "http://127.0.0.1:8000";
const HOSTED_API = "https://seatdesk-intercity.onrender.com";
const IS_LOCAL = ["localhost", "127.0.0.1", ""].includes(location.hostname);
const API_BASE = IS_LOCAL ? LOCAL_API : HOSTED_API;
const TOKEN_KEY = "seatdesk_token";
const EMAIL_KEY = "seatdesk_email"; // only used to show who is signed in
const ROLE_KEY = "seatdesk_role"; // only picks the look before /auth/me answers; the API checks the real role
const TRIP_KEY = "seatdesk_trip"; // the trip a conductor last opened

// GET /trips with the non-empty filters, in the order origin, destination, max_fare.
function buildTripsUrl(origin, destination, maxFare) {
  const params = [];
  if (origin) params.push("origin=" + encodeURIComponent(origin));
  if (destination) params.push("destination=" + encodeURIComponent(destination));
  if (maxFare) params.push("max_fare=" + encodeURIComponent(maxFare));
  return API_BASE + "/trips" + (params.length ? "?" + params.join("&") : "");
}

// Search trips: onData gets the parsed body {items, total, page, limit};
// onError runs when the API cannot be reached at all.
function searchTrips(url, onData, onError) {
  return fetch(url)
    .then(res => res.json())
    .then(onData)
    .catch(onError);
}

// POST JSON and hand back both the status code and the parsed body,
// because login and booking need the status (200 / 201) to decide what to show.
function postJson(path, body, token) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = "Bearer " + token;
  return fetch(API_BASE + path, { method: "POST", headers: headers, body: JSON.stringify(body) })
    .then(res => res.json().then(data => ({ status: res.status, data: data })));
}

// POST /auth/login -> 200 {access_token, token_type} or 401 {detail}
function login(email, password) {
  return postJson("/auth/login", { email: email, password: password });
}

// POST /bookings -> 201 {id, trip_id, seats, amount_inr, status, ...} or an error {detail}
function bookTrip(tripId, token) {
  return postJson("/bookings", { trip_id: tripId, seats: 1 }, token);
}

// Token storage helpers (localStorage can throw in private modes).
function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch (err) { return null; }
}
function saveSession(token, email) {
  try {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(EMAIL_KEY, email);
  } catch (err) { /* storage unavailable: the user stays signed out */ }
}
function getSavedEmail() {
  try { return localStorage.getItem(EMAIL_KEY); } catch (err) { return null; }
}
function clearSession() {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(EMAIL_KEY);
    localStorage.removeItem(ROLE_KEY);
    localStorage.removeItem(TRIP_KEY);
  } catch (err) { /* nothing to clear */ }
}

function getSavedRole() {
  try { return localStorage.getItem(ROLE_KEY); } catch (err) { return null; }
}
function saveRole(role) {
  try { localStorage.setItem(ROLE_KEY, role); } catch (err) { /* nothing to save */ }
}
function getDeskTrip() {
  try { return Number(localStorage.getItem(TRIP_KEY)); } catch (err) { return 0; }
}
function saveDeskTrip(id) {
  try { localStorage.setItem(TRIP_KEY, id); } catch (err) { /* nothing to save */ }
}

// ---------------------------------------------------------------- role dashboards

// Generic JSON request that returns {status, data} like postJson.
function requestJson(method, path, token, body) {
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  const init = { method: method, headers: headers };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  return fetch(API_BASE + path, init)
    .then(res => res.json().then(data => ({ status: res.status, data: data })));
}

// GET /auth/me -> {id, email, full_name, role}
function getMe(token) { return requestJson("GET", "/auth/me", token); }

// GET /bookings (passengers see their own, operators see all)
function listBookings(token, status, limit) {
  const params = ["limit=" + (limit || 50)];
  if (status) params.push("status=" + encodeURIComponent(status));
  return requestJson("GET", "/bookings?" + params.join("&"), token);
}

function payBooking(id, token) { return requestJson("POST", "/bookings/" + id + "/pay", token); }
function cancelBooking(id, token) { return requestJson("POST", "/bookings/" + id + "/cancel", token); }

// PATCH /bookings/{id}/status with "boarded" or "completed" (operator, conductor)
function setBookingStatus(id, status, token) {
  return requestJson("PATCH", "/bookings/" + id + "/status", token, { status: status });
}

function operatorSummary(token) { return requestJson("GET", "/operator/summary", token); }
function releaseStaleHolds(token) { return requestJson("POST", "/operator/release-stale-holds", token); }

// GET /desk/bookings: bookings with their trip details. options: {status, stale, page, limit}
function deskBookings(token, options) {
  const params = Object.entries(options).filter(([, value]) => value)
    .map(([name, value]) => name + "=" + encodeURIComponent(value));
  return requestJson("GET", "/desk/bookings?" + params.join("&"), token);
}

// GET /desk/trips and one trip's passengers (operator, conductor)
function deskTrips(token) { return requestJson("GET", "/desk/trips", token); }
function tripManifest(id, token) { return requestJson("GET", "/desk/trips/" + id + "/manifest", token); }

// Completes every boarded booking on a trip, each through PATCH /bookings/{id}/status.
// Answers with the first refusal, or {completed: n} when all of them were accepted.
function completeTrip(id, token) {
  return tripManifest(id, token).then(result => {
    if (result.status !== 200) return result;
    const boarded = result.data.rows.filter(row => row.status === "boarded");
    return Promise.all(boarded.map(row => setBookingStatus(row.booking_id, "completed", token)))
      .then(answers => answers.find(answer => answer.status !== 200)
        || { status: 200, data: { completed: boarded.length } });
  });
}
