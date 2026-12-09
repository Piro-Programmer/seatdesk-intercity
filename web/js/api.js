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
  } catch (err) { /* nothing to clear */ }
}
