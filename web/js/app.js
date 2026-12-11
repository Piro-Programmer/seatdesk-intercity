// SeatDesk page logic: search, render trip cards, sign in, and book a seat.
// Uses the functions from api.js. API data is only ever written with textContent.

const searchForm = document.getElementById("search-form");
const originInput = document.getElementById("origin");
const destinationInput = document.getElementById("destination");
const maxFareInput = document.getElementById("max-fare");
const searchBtn = document.getElementById("search-btn");
const message = document.getElementById("message");
const tripList = document.getElementById("trip-list");

const loginDialog = document.getElementById("login-dialog");
const loginForm = document.getElementById("login-form");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const loginBtn = document.getElementById("login-btn");
const dialogNote = document.getElementById("dialog-note");

const signInBtn = document.getElementById("sign-in-btn");
const signOutBtn = document.getElementById("sign-out-btn");
const who = document.getElementById("who");

const boardRows = document.getElementById("board-rows");
const boardScope = document.getElementById("board-scope");
const metaCount = document.getElementById("meta-count");
const metaFare = document.getElementById("meta-fare");
const metaFirst = document.getElementById("meta-first");

const LOW_SEATS = 5;
let lastQuery = { origin: "", destination: "", maxFare: "" };
const booking = new Set(); // trip ids with a booking request in flight

// ---------------------------------------------------------------- messages

function setMessage(text, kind) {
  message.dataset.kind = kind || "info";
  message.textContent = text;
  quietMessage(kind);
  // While the sign-in dialog covers the page, repeat the text inside it.
  if (loginDialog.open) {
    dialogNote.dataset.kind = kind || "info";
    dialogNote.textContent = text;
  }
}

// On a dashboard the message floats over the page, so it steps aside once it has been read.
// The text itself stays; only the look changes (see .is-quiet in desk.css).
let quietTimer = 0;
function quietMessage(kind) {
  clearTimeout(quietTimer);
  message.classList.remove("is-quiet");
  if (kind !== "error" && kind !== "wait") quietTimer = setTimeout(() => message.classList.add("is-quiet"), 6000);
}

// A sleeping server can take most of a minute to answer. Say so rather than look frozen.
const SLOW_TEXT = "Still loading. The server may be waking up, which can take up to a minute.";
function noticeIfSlow(request) {
  const timer = setTimeout(() => setMessage(SLOW_TEXT, "wait"), 3000);
  return request.finally(() => {
    clearTimeout(timer);
    if (message.textContent === SLOW_TEXT) setMessage("", "info");
  });
}

function detailText(data, fallback) {
  if (data && typeof data.detail === "string") return data.detail;
  if (data && Array.isArray(data.detail) && data.detail.length && data.detail[0].msg) {
    return data.detail[0].msg;
  }
  return fallback;
}

// ---------------------------------------------------------------- rendering

function shortTime(departureAt) {
  return String(departureAt).slice(0, 16); // "2026-12-02 18:00:00" -> "2026-12-02 18:00"
}

function buildCard(trip) {
  const card = document.createElement("article");
  card.className = "trip-card";
  if (trip.seats_left === 0) card.classList.add("is-out");
  else if (trip.seats_left <= LOW_SEATS) card.classList.add("is-low");

  const title = document.createElement("h3");
  title.textContent = trip.origin + " to " + trip.destination;

  const operator = document.createElement("p");
  operator.className = "trip-op";
  operator.textContent = trip.operator + " - " + trip.bus_type;

  const time = document.createElement("p");
  time.className = "trip-time";
  time.textContent = shortTime(trip.departure_at);

  const fare = document.createElement("p");
  fare.className = "trip-fare";
  fare.textContent = "INR " + trip.fare_inr;

  const seats = document.createElement("p");
  seats.className = "trip-seats";
  seats.textContent = trip.seats_left + " seats left";

  const button = document.createElement("button");
  button.type = "button";
  button.className = "book-btn";
  button.dataset.tripId = trip.id;
  button.textContent = "Book";
  button.setAttribute("aria-label",
    "Book " + trip.origin + " to " + trip.destination + ", " + shortTime(trip.departure_at));

  card.appendChild(title);
  card.appendChild(operator);
  card.appendChild(time);
  card.appendChild(fare);
  card.appendChild(seats);
  card.appendChild(button);
  return card;
}

function renderTrips(items) {
  const fragment = document.createDocumentFragment();
  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "No trips found";
    fragment.appendChild(empty);
  } else {
    items.forEach(trip => fragment.appendChild(buildCard(trip)));
  }
  tripList.replaceChildren(fragment);
}

function renderMeta(data) {
  const items = data.items;
  metaCount.textContent = items.length + " of " + data.total;
  if (items.length === 0) {
    metaFare.textContent = "–";
    metaFirst.textContent = "–";
    return;
  }
  const lowest = Math.min(...items.map(t => t.fare_inr));
  metaFare.textContent = "INR " + lowest;
  metaFirst.textContent = shortTime(items[0].departure_at).slice(11);
}

// The split-flap board shows the first departures of the current results.
function renderBoard(items) {
  boardScope.textContent = lastQuery.origin ? "from " + lastQuery.origin : "all routes";
  const fragment = document.createDocumentFragment();
  if (items.length === 0) {
    const li = document.createElement("li");
    li.className = "board-empty";
    li.textContent = "No departures match this search.";
    fragment.appendChild(li);
  }
  const byDeparture = items.slice().sort((a, b) => a.departure_at.localeCompare(b.departure_at));
  byDeparture.slice(0, 6).forEach(trip => {
    const row = document.createElement("li");
    row.className = "row";

    const flaps = document.createElement("span");
    flaps.className = "flaps";
    flaps.setAttribute("aria-label", shortTime(trip.departure_at));
    shortTime(trip.departure_at).slice(11).split("").forEach(ch => {
      const flap = document.createElement("span");
      flap.setAttribute("aria-hidden", "true");
      flap.textContent = ch;
      flaps.appendChild(flap);
    });

    const dest = document.createElement("span");
    dest.className = "dest";
    dest.textContent = trip.destination;

    const status = document.createElement("span");
    status.className = "status";
    if (trip.seats_left === 0) {
      status.classList.add("full");
      status.textContent = "FULL";
    } else if (trip.seats_left <= LOW_SEATS) {
      status.classList.add("low");
      status.textContent = trip.seats_left + " LEFT";
    } else {
      status.textContent = trip.seats_left + " SEATS";
    }

    row.appendChild(flaps);
    row.appendChild(dest);
    row.appendChild(status);
    fragment.appendChild(row);
  });
  boardRows.replaceChildren(fragment);
}

// ---------------------------------------------------------------- search

function setBusy(isBusy) {
  tripList.setAttribute("aria-busy", isBusy ? "true" : "false");
  searchBtn.classList.toggle("is-busy", isBusy);
}

// announce = true for searches the user started (page load, form submit);
// false for the reload after a booking, which must leave #message alone.
function loadTrips(announce) {
  setBusy(true);
  const url = buildTripsUrl(lastQuery.origin, lastQuery.destination, lastQuery.maxFare);
  return noticeIfSlow(searchTrips(url, data => {
    setBusy(false);
    if (!data || !Array.isArray(data.items)) {
      setMessage(detailText(data, "Could not reach SeatDesk"), "error");
      return;
    }
    renderTrips(data.items);
    renderMeta(data);
    renderBoard(data.items);
    if (announce) setMessage(data.total + " trips found", "info");
  }, () => {
    setBusy(false);
    setMessage("Could not reach SeatDesk", "error");
  }));
}

function isPositiveWholeNumber(value) {
  return /^\d+$/.test(value) && Number(value) > 0;
}

searchForm.addEventListener("submit", event => {
  event.preventDefault();
  const origin = originInput.value.trim();
  const destination = destinationInput.value.trim();
  const maxFare = maxFareInput.value.trim();

  if (maxFare !== "" && !isPositiveWholeNumber(maxFare)) {
    maxFareInput.setAttribute("aria-invalid", "true");
    setMessage("Max fare must be a positive whole number", "error");
    maxFareInput.focus();
    return; // no request is sent
  }
  maxFareInput.removeAttribute("aria-invalid");
  lastQuery = { origin: origin, destination: destination, maxFare: maxFare };
  loadTrips(true);
});

maxFareInput.addEventListener("input", () => maxFareInput.removeAttribute("aria-invalid"));

// "Popular" route shortcuts fill the form and run the normal search.
document.querySelector(".sign-foot").addEventListener("click", event => {
  const chip = event.target.closest(".route-chip");
  if (!chip) return;
  originInput.value = chip.dataset.origin;
  destinationInput.value = chip.dataset.destination;
  maxFareInput.value = "";
  searchForm.requestSubmit();
});

// ---------------------------------------------------------------- sign in

function showSignedIn(email) {
  who.textContent = email;
  who.hidden = false;
  signInBtn.hidden = true;
  signOutBtn.hidden = false;
}

function showSignedOut() {
  who.textContent = "";
  who.hidden = true;
  signInBtn.hidden = false;
  signOutBtn.hidden = true;
  closeDesk();
}

// Forgets the session and goes back to the public page.
function endSession() {
  clearSession();
  showSignedOut();
  loadTrips(false); // a staff dashboard never loaded the trip cards
}

function openLogin(note, kind) {
  dialogNote.dataset.kind = kind || "info";
  dialogNote.textContent = note || "";
  if (!loginDialog.open) loginDialog.showModal();
  emailInput.focus();
}

let signInForBooking = false; // true when the dialog was opened by a Book button

signInBtn.addEventListener("click", () => {
  signInForBooking = false;
  openLogin();
});
document.getElementById("close-login").addEventListener("click", () => loginDialog.close());
loginDialog.addEventListener("click", event => {
  if (event.target === loginDialog) loginDialog.close(); // click on the backdrop
});

signOutBtn.addEventListener("click", () => {
  endSession();
  setMessage("Signed out", "info");
  signInBtn.focus();
});

loginForm.addEventListener("submit", event => {
  event.preventDefault();
  if (loginBtn.classList.contains("is-busy")) return;
  const email = emailInput.value.trim();
  const password = passwordInput.value;

  loginBtn.classList.add("is-busy");
  noticeIfSlow(login(email, password))
    .then(result => {
      loginBtn.classList.remove("is-busy");
      if (result.status === 200 && result.data.access_token) {
        saveSession(result.data.access_token, email);
        passwordInput.value = "";
        loginDialog.close();
        showSignedIn(email);
        setMessage("Logged in as " + email, "success");
        openDesk().then(() => {
          // Signed in halfway through booking: stay at the trips, not at the new dashboard above.
          if (signInForBooking && desk.user && desk.user.role === "passenger") {
            document.getElementById("results").scrollIntoView();
          } else {
            window.scrollTo(0, 0);
          }
          signInForBooking = false;
        });
      } else {
        setMessage(detailText(result.data, "Sign in failed"), "error");
        passwordInput.select();
      }
    })
    .catch(() => {
      loginBtn.classList.remove("is-busy");
      setMessage("Could not reach SeatDesk", "error");
    });
});

// ---------------------------------------------------------------- booking

// Exactly one click listener on #trip-list handles every Book button.
tripList.addEventListener("click", event => {
  const button = event.target;
  if (!button.classList.contains("book-btn")) return;

  const tripId = Number(button.dataset.tripId);
  if (booking.has(tripId)) return; // a request for this trip is already running

  const token = getToken();
  if (!token) {
    setMessage("Please log in first", "error");
    signInForBooking = true;
    openLogin("Please log in first", "error");
    return; // no request is sent
  }

  booking.add(tripId);
  button.classList.add("is-busy");
  button.setAttribute("aria-disabled", "true");

  bookTrip(tripId, token)
    .then(result => {
      booking.delete(tripId);
      if (result.status === 201) {
        const text = "Seat held: booking #" + result.data.id + ", INR " + result.data.amount_inr;
        // Reload the cards without announcing a count, then write the booking message.
        return Promise.all([loadTrips(false), loadDesk()]).then(() => {
          setMessage(text, "success");
          const again = tripList.querySelector('[data-trip-id="' + tripId + '"]');
          if (again) again.focus();
        });
      }
      button.classList.remove("is-busy");
      button.removeAttribute("aria-disabled");
      if (result.status === 401) {
        endSession();
      }
      setMessage(detailText(result.data, "Booking failed"), "error");
    })
    .catch(() => {
      booking.delete(tripId);
      button.classList.remove("is-busy");
      button.removeAttribute("aria-disabled");
      setMessage("Could not reach SeatDesk", "error");
    });
});

// ---------------------------------------------------------------- start

const savedEmail = getSavedEmail();
if (getToken() && savedEmail) {
  showSignedIn(savedEmail);
  setRole(getSavedRole());
  openDesk();
} else {
  showSignedOut();
}

// Staff dashboards have no trip cards, so there is nothing to search for.
const startRole = getToken() ? getSavedRole() : null;
if (startRole !== "operator" && startRole !== "conductor") loadTrips(!startRole);
