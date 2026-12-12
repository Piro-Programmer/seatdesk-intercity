# SeatDesk-Intercity

A seat-booking desk for intercity bus travel: database, secured REST API, small assistant and browser client. All data is fictional.

## Run

From a clean clone, in the repository folder (Windows PowerShell; on macOS or Linux activate with `source .venv/bin/activate`):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
python load_seed.py
uvicorn main:app --port 8000
```

In a second terminal, serve the browser client:

```
cd web
python -m http.server 5500
```

Open `http://localhost:5500` (not `127.0.0.1:5500`, which CORS blocks).

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Passenger | `diya@mail.test` | `SeatDesk@2026` |
| Passenger | `aarav@mail.test` | `SeatDesk@2026` |
| Operator | `ops.manager@seatdesk.test` | `SeatDesk@2026` |
| Operator | `ops.lead@seatdesk.test` | `SeatDesk@2026` |
| Conductor | `conductor.one@seatdesk.test` | `SeatDesk@2026` |
| Conductor | `conductor.two@seatdesk.test` | `SeatDesk@2026` |

## Configuration

Settings are read from `.env`, which is never committed.

| Key | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./seatdesk.db` | Database address; a local SQLite file, no server needed |
| `JWT_SECRET` | development-only value | Signs access tokens |
| `JWT_EXPIRE_MINUTES` | `60` | Token lifetime |
| `LLM_MODE` | `mock` | `mock` runs offline with the supplied `mock_llm.py` |
| `GEMINI_API_KEY` | empty | Only read when `LLM_MODE=gemini` |
| `EXTRA_CORS_ORIGIN` | empty | Optional second browser origin; empty allows only `http://localhost:5500` |

- **Hosted database (optional):** set `DATABASE_URL` to `postgresql+psycopg://user:password@host:5432/dbname`, run `pip install "psycopg[binary]"`, then `python load_seed.py`, which also resets the PostgreSQL id sequences. Results below use SQLite.
- **Hosted model (optional):** set `LLM_MODE=gemini` and `GEMINI_API_KEY`, and run `pip install google-genai`.

## Endpoint table

| Method and path | Who may call it | Success | Failure cases |
|---|---|---|---|
| `GET /health` | anyone | 200 `{"status": "ok"}` | none |
| `POST /auth/register` | anyone | 201 `{"access_token", "token_type": "bearer"}` | 400 email already registered; 422 password shorter than 8 characters or longer than 72 bytes, or a missing field |
| `POST /auth/login` | anyone | 200 same token body | 401 `Wrong email or password` (same text for an unknown email and a wrong password) |
| `GET /auth/me` | any signed-in user | 200 `{id, email, full_name, role}` | 401 missing, invalid or expired token |
| `GET /trips` | anyone | 200 page of upcoming trips (filters `origin`, `destination`, `max_fare`; `page`, `limit`) | 422 invalid query values (`max_fare` not above 0, `limit` above 50) |
| `GET /trips/{trip_id}` | anyone | 200 one trip | 404 unknown trip |
| `POST /bookings` | passenger | 201 the new booking (status `held`) | 401 no token; 403 other roles; 422 seats outside 1-6; 404 unknown trip; 400 trip departed or not enough seats |
| `GET /bookings` | passenger (own bookings), operator (all) | 200 page of bookings (optional `status`) | 401; 403 conductor |
| `POST /bookings/{booking_id}/pay` | passenger who owns it | 200 the booking, now `confirmed` | 401; 403 not the owner or not a passenger; 400 not `held`; 404 |
| `PATCH /bookings/{booking_id}/status` | operator, conductor | 200 the booking | 401; 403 other roles; 400 invalid move; 422 status other than `boarded` or `completed`; 404 |
| `POST /bookings/{booking_id}/cancel` | passenger who owns it | 200 `{"id", "status": "cancelled", "refund_inr"}` | 401; 403 not the owner; 400 not cancellable; 404 |
| `GET /operator/summary` | operator | 200 revenue, bookings by status, busiest route | 401; 403 other roles |
| `POST /operator/release-stale-holds` | operator | 200 `{"released", "booking_ids"}` | 401; 403 other roles |
| `GET /routes/{route_id}/timetable` | anyone | 200 merged list of `{trip_id, operator, departure_at}` | 404 unknown route; 422 `operator_a` or `operator_b` missing |
| `POST /ai/search` | anyone | 200 `{parsed, total, trips}` | 422 missing query; 502 the model's reply was empty or invalid |
| `GET /advisories/search` | anyone | 200 top `top_k` advisories `{id, title, score}` | 422 `q` shorter than 3 characters or `top_k` outside 1-8 |
| `GET /desk/bookings` | passenger (own bookings), operator (all) | 200 page of bookings with passenger name, trip details and refund (optional `status`, `stale`) | 401; 403 conductor |
| `GET /desk/trips` | operator, conductor | 200 every trip with its seats taken, paid and boarded | 401; 403 passenger |
| `GET /desk/trips/{trip_id}/manifest` | operator, conductor | 200 the trip and its passengers | 401; 403 passenger; 404 unknown trip |

The `/desk` endpoints are additions that serve the role dashboards.

## Algorithms

The toolkit is in `app/algorithms.py`, also importable from `algo.py`.

| Function | Time complexity |
|---|---|
| `merge_sorted` | O(n + m): two pointers, one pass |
| `second_highest_fare` | O(n): one pass, no sorting |
| `duplicate_bookings` | O(n): one pass with a dictionary of counts, plus sorting the short result |
| `pairs_for_budget_nested` | O(n^2): two nested loops, **1225** comparisons on the 50 seed fares |
| `pairs_for_budget_hashed` | O(n): one pass, **50** dictionary lookups, plus sorting the short result |

A dictionary lookup does not grow with the list's length because the key is hashed straight to its bucket, so it costs about the same for 5 fares or 5,000.

## Verification log

Produced on a freshly loaded database with `LLM_MODE=mock`. Click a line to open its full output.

<details>
<summary><b>Part A:</b> seed load and SQL reports R1-R5</summary>

`python load_seed.py`

```
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

`python scripts/run_reports.py` (queries in `sql/reports.sql`)

```
R1 - 10 rows
| origin | destination | bookings | seats | amount_inr |
|---|---|---|---|---|
| Bengaluru | Chennai | 6 | 24 | 16440 |
| Bengaluru | Hyderabad | 11 | 27 | 33070 |
| Chennai | Bengaluru | 9 | 21 | 12230 |
| Goa | Mumbai | 16 | 38 | 37440 |
| Hyderabad | Bengaluru | 7 | 21 | 27900 |
| Hyderabad | Pune | 10 | 18 | 14220 |
| Mumbai | Goa | 7 | 17 | 15450 |
| Mumbai | Pune | 10 | 29 | 9730 |
| Pune | Goa | 8 | 24 | 22100 |
| Pune | Mumbai | 8 | 21 | 6620 |

R2 - 2 rows
| bus_type | amount_inr |
|---|---|
| AC Seater | 67750 |
| AC Sleeper | 70000 |

R3 - 4 rows
| id | origin | destination | bookings |
|---|---|---|---|
| 13 | Bengaluru | Hyderabad | 0 |
| 17 | Hyderabad | Bengaluru | 0 |
| 20 | Hyderabad | Bengaluru | 0 |
| 50 | Hyderabad | Pune | 0 |

R4 - 12 rows
| id | created_at |
|---|---|
| 8 | 2026-12-01 08:40:00 |
| 11 | 2026-12-01 08:02:00 |
| 14 | 2026-12-01 08:34:00 |
| 25 | 2026-12-01 08:02:00 |
| 28 | 2026-12-01 08:07:00 |
| 58 | 2026-12-01 08:41:00 |
| 63 | 2026-12-01 08:44:00 |
| 78 | 2026-12-01 08:29:00 |
| 104 | 2026-12-01 08:36:00 |
| 105 | 2026-12-01 08:09:00 |
| 106 | 2026-12-01 08:20:00 |
| 107 | 2026-12-01 08:21:00 |

R5 - 2 rows
| entry_type | entries | amount_inr |
|---|---|---|
| charge | 90 | 195670 |
| refund | 12 | 12965 |
```

</details>

**Interpreting R3.** An `INNER JOIN` between `trips` and `bookings` keeps only trips that have at least one booking, so it would return **46** of the 50 trips and the four trips above would disappear entirely. With the `LEFT JOIN`, each of those four trips still produces one row whose booking columns are all `NULL`; `COUNT(*)` counts that row and would report **1**, while `COUNT(b.id)` skips the `NULL` and correctly reports **0**.

<details>
<summary><b>Part B:</b> API walkthrough W01-W28, token and CORS checks (all pass)</summary>

`python scripts/walkthrough.py` (fresh database, API running)

```
W01 GET /health -> 200 {"status": "ok"}  [PASS]
W02 POST /auth/login aarav wrong password -> 401 {"detail": "Wrong email or password"}  [PASS]
W03 GET /auth/me (aarav) -> 200 {"id": 5, "email": "aarav@mail.test", "full_name": "Aarav Rao", "role": "passenger"}  [PASS]
W04 GET /auth/me no token -> 401 {"detail": "Not authenticated"}  [PASS]
W05 POST /auth/register new.user -> 201 {"access_token": "<jwt>", "token_type": "bearer"}  [PASS]
W06 POST /auth/register same again -> 400 {"detail": "Email already registered"}  [PASS]
W07 POST /auth/register password 'short' -> 422 (validation error)  [PASS]
W08 GET /trips -> 200 total 40, page 1, limit 10, ids [2, 3, 4, 5, 7, 8, 9, 10, 12, 13] first={"id": 2, "origin": "Bengaluru", "destination": "Chennai", "operator": "Highway Kings", "departure_at": "2026-12-01 18:00:00", "bus_type": "AC Sleeper", "fare_inr": 920, "seats_left": 26} X-Process-Time=0.010184  [PASS]
W09 GET /trips?origin=Pune&destination=Goa -> 200 total 4, page 1, limit 10, ids [42, 43, 44, 45]  [PASS]
W10 GET /trips?max_fare=600 -> 200 total 12, page 1, limit 10, ids [5, 8, 9, 10, 22, 23, 24, 25, 27, 28]  [PASS]
W11 GET /trips?origin=pune&destination=goa&max_fare=800 -> 200 total 2, page 1, limit 10, ids [42, 43]  [PASS]
W12 GET /trips?page=2&limit=15 -> 200 total 40, page 2, limit 15, ids [20, 22, 23, 24, 25, 27, 28, 29, 30, 32, 33, 34, 35, 37, 38]  [PASS]
W13 GET /trips?max_fare=0 -> 422 (validation error)  [PASS]
W13 GET /trips?limit=51 -> 422 (validation error)  [PASS]
W14 GET /trips/22 -> 200 {"id": 22, "origin": "Pune", "destination": "Mumbai", "operator": "Highway Kings", "departure_at": "2026-12-01 18:00:00", "bus_type": "AC Seater", "fare_inr": 280, "seats_left": 35}  [PASS]
W14 GET /trips/999 -> 404 {"detail": "Trip not found"}  [PASS]
W15 GET /operator/summary (aarav) -> 403 {"detail": "Not allowed for your role"}  [PASS]
W16 GET /operator/summary (ops.manager) -> 200 {"revenue_inr": 182705, "bookings_by_status": {"cancelled": 18, "completed": 16, "confirmed": 62, "held": 14}, "busiest_route": "Goa to Mumbai", "busiest_route_seats": 38}  [PASS]
W17 POST /operator/release-stale-holds (ops.manager) -> 200 {"released": 12, "booking_ids": [8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107]}  [PASS]
W17 POST /operator/release-stale-holds again -> 200 {"released": 0, "booking_ids": []}  [PASS]
W18 GET /operator/summary (ops.manager) -> 200 {"revenue_inr": 182705, "bookings_by_status": {"cancelled": 30, "completed": 16, "confirmed": 62, "held": 2}, "busiest_route": "Goa to Mumbai", "busiest_route_seats": 34}  [PASS]
W19 POST /bookings trip 22 seats 3 (aarav) -> 201 {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "held", "created_at": "2026-12-01 09:00:00"}  [PASS]
W19 notifications.log -> 'booking 111: passenger 5 held 3 seat(s) on trip 22 for INR 840'  [PASS]
W19 GET /trips/22 seats_left -> 200 seats_left 32  [PASS]
W20 POST /bookings seats 0 -> 422 (validation error)  [PASS]
W20 POST /bookings seats 7 -> 422 (validation error)  [PASS]
W20 POST /bookings trip_id 999 -> 404 {"detail": "Trip not found"}  [PASS]
W20 POST /bookings trip_id 1 (departed) -> 400 {"detail": "This trip has already departed"}  [PASS]
W20 POST /bookings valid body as ops.manager -> 403 {"detail": "Not allowed for your role"}  [PASS]
W20 POST /bookings valid body, no token -> 401 {"detail": "Not authenticated"}  [PASS]
W21 POST /bookings trip 15 seats 6 (aarav) -> 201 id 112 amount_inr 8940  [PASS]
W21 POST /bookings trip 15 seats 6 (aarav) -> 201 id 113 amount_inr 8940  [PASS]
W21 POST /bookings trip 15 seats 6 (aarav) -> 201 id 114 amount_inr 8940  [PASS]
W21 POST /bookings trip 15 seats 6 (aarav) -> 201 id 115 amount_inr 8940  [PASS]
W21 GET /trips/15 -> 200 seats_left 0  [PASS]
W21 POST /bookings trip 15 seats 1 (aarav) -> 400 {"detail": "Only 0 seats left on this trip"}  [PASS]
W22 POST /bookings/111/pay (diya) -> 403 {"detail": "This booking belongs to another passenger"}  [PASS]
W22 POST /bookings/111/pay (aarav) -> 200 {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "confirmed", "created_at": "2026-12-01 09:00:00"}  [PASS]
W22 POST /bookings/111/pay (aarav) again -> 400 {"detail": "Only a held booking can be paid"}  [PASS]
W23 GET /operator/summary (ops.manager) -> 200 {"revenue_inr": 183545, "bookings_by_status": {"cancelled": 30, "completed": 16, "confirmed": 63, "held": 6}, "busiest_route": "Bengaluru to Hyderabad", "busiest_route_seats": 47}  [PASS]
W24 PATCH /bookings/111/status as aarav {boarded} -> 403 {"detail": "Not allowed for your role"}  [PASS]
W24 PATCH /bookings/111/status as conductor.one {completed} -> 400 {"detail": "Cannot move a booking from confirmed to completed"}  [PASS]
W24 PATCH /bookings/111/status as conductor.one {held} -> 422 (validation error)  [PASS]
W24 PATCH /bookings/111/status as conductor.one {boarded} -> 200 {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "boarded", "created_at": "2026-12-01 09:00:00"}  [PASS]
W24 PATCH /bookings/111/status as conductor.one {boarded} again -> 400 {"detail": "Cannot move a booking from boarded to boarded"}  [PASS]
W24 PATCH /bookings/111/status as conductor.one {completed} -> 200 {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "completed", "created_at": "2026-12-01 09:00:00"}  [PASS]
W24 POST /bookings/111/cancel (aarav) on a completed booking -> 400 {"detail": "A completed booking cannot be cancelled"}  [PASS]
W25 POST /bookings/3/cancel (dev, 21.25 h -> 50% of 1480) -> 200 {"id": 3, "status": "cancelled", "refund_inr": 740}  [PASS]
W25 POST /bookings/18/cancel (ishaan, 36.75 h -> 90% of 2260) -> 200 {"id": 18, "status": "cancelled", "refund_inr": 2034}  [PASS]
W25 POST /bookings/1/cancel (rohan, 9 h -> 0%) -> 200 {"id": 1, "status": "cancelled", "refund_inr": 0}  [PASS]
W25 POST /bookings/1/cancel (rohan again) -> 400 {"detail": "A cancelled booking cannot be cancelled"}  [PASS]
W25 POST /bookings/6/cancel (kabir, held booking) -> 200 {"id": 6, "status": "cancelled", "refund_inr": 0}  [PASS]
W25 POST /bookings/2/cancel (rohan, not his booking) -> 403 {"detail": "This booking belongs to another passenger"}  [PASS]
W26 GET /bookings?status=held (ops.manager) -> 200 total 5, page 1, limit 10, ids [38, 112, 113, 114, 115]  [PASS]
W27 GET /bookings (aarav) -> 200 total 15, page 1, limit 10, ids [22, 27, 28, 35, 41, 62, 72, 82, 91, 106]  [PASS]
W27 GET /bookings (conductor.one) -> 403 {"detail": "Not allowed for your role"}  [PASS]
W27 GET /bookings (ops.manager) -> 200 total 115  [PASS]
W28 GET /operator/summary (ops.manager) -> 200 {"revenue_inr": 180771, "bookings_by_status": {"cancelled": 34, "completed": 17, "confirmed": 59, "held": 5}, "busiest_route": "Bengaluru to Hyderabad", "busiest_route_seats": 45}  [PASS]
LEDGER after W28 -> 105 rows, 14 refunds  [PASS]
T1 GET /auth/me altered payload (role->operator) -> 401 {"detail": "Invalid or expired token"}  [PASS]
T2 GET /auth/me altered signature -> 401 {"detail": "Invalid or expired token"}  [PASS]
T3 GET /auth/me token signed with a different secret -> 401 {"detail": "Invalid or expired token"}  [PASS]
T4 GET /auth/me expired token -> 401 {"detail": "Invalid or expired token"}  [PASS]
T5 POST /auth/login 80-byte password -> 401 {"detail": "Wrong email or password"}  [PASS]
CORS1 OPTIONS /bookings Origin http://localhost:5500 -> 200 access-control-allow-origin: http://localhost:5500  [PASS]
CORS2 OPTIONS /bookings Origin http://evil.test -> 400 access-control-allow-origin: None  [PASS]

ALL PASS
```

</details>

**CORS evidence.** A preflight from `http://localhost:5500` is answered with `access-control-allow-origin: http://localhost:5500`; a preflight from any other origin (for example `http://evil.test`, or `http://127.0.0.1:5500`) gets a 400 with no allow header.

<details>
<summary><b>Part C:</b> algorithms, timetable, AI search and advisory search (all pass)</summary>

`python scripts/check_part_c.py` (fresh database, API running)

```
C1 merge_sorted([360, 540, 1320], [375, 540, 900]) -> [360, 375, 540, 540, 900, 1320]  [PASS]
C1 merge_sorted([], [5]) -> [5]  [PASS]
C1 merge_sorted tuples, key=t[0] (ties take a first) -> [(1, 'a'), (1, 'b'), (2, 'a'), (2, 'b')]  [PASS]
C1 second_highest_fare([920, 700, 920, 690, 700]) -> 700  [PASS]
C1 second_highest_fare([500, 500]) -> None  [PASS]
C1 second_highest_fare([]) -> None  [PASS]
C1 duplicate_bookings(small example) -> [(1, 2)]  [PASS]
C1 max(fares) on seed data -> 1530  [PASS]
C1 second_highest_fare(seed fares) -> 1500  [PASS]
C1 duplicate_bookings(seed bookings) -> [(6, 15), (15, 48), (18, 47), (20, 43)]  [PASS]
C1 pairs_for_budget_nested(fares, 1000) -> ([(0, 25), (2, 24), (23, 42), (27, 42)], 1225)  [PASS]
C1 pairs_for_budget_hashed(fares, 1000) -> ([(0, 25), (2, 24), (23, 42), (27, 42)], 50)  [PASS]
C1 pairs_for_budget_nested(fares, 1500) -> ([(0, 34), (2, 33), (17, 29), (20, 30), (20, 43), (25, 40), (35, 45), (35, 47), (42, 44), (45, 46), (46, 47)], 1225)  [PASS]
C1 pairs_for_budget_hashed(fares, 1500) -> ([(0, 34), (2, 33), (17, 29), (20, 30), (20, 43), (25, 40), (35, 45), (35, 47), (42, 44), (45, 46), (46, 47)], 50)  [PASS]
C4 cosine_similarity([1, 0], [1, 0]) -> 1.0 (expected 1.0)  [PASS]
C4 cosine_similarity([1, 0], [0, 1]) -> 0.0 (expected 0.0)  [PASS]
C4 cosine_similarity([0, 0], [1, 1]) -> 0.0 (expected 0.0)  [PASS]
C4 cosine_similarity([1, 2, 3], [2, 4, 6]) -> 1.0 (expected 1.0)  [PASS]
C4 cosine_similarity([1, 1, 0], [1, 0, 1]) -> 0.4999999999999999 (expected 0.5)  [PASS]
C2 route 1 Coastline Express + Highway Kings -> status, trip ids -> (200, [2, 3, 4, 5])  [PASS]
C2 route 1 operators in merged order -> ['Highway Kings', 'Coastline Express', 'Highway Kings', 'Coastline Express']  [PASS]
C2 route 1 departures -> ['2026-12-01 18:00:00', '2026-12-02 06:15:00', '2026-12-02 21:45:00', '2026-12-03 10:00:00']  [PASS]
C2 route 1 with operators swapped is identical -> (200, [{'trip_id': 2, 'operator': 'Highway Kings', 'departure_at': '2026-12-01 18:00:00'}, {'trip_id': 3, 'operator': 'Coastline Express', 'departure_at': '2026-12-02 06:15:00'}, {'trip_id': 4, 'operator': 'Highway Kings', 'departure_at': '2026-12-02 21:45:00'}, {'trip_id': 5, 'operator': 'Coastline Express', 'departure_at': '2026-12-03 10:00:00'}])  [PASS]
C2 route 1 Highway Kings + Nobody -> status, trip ids -> (200, [2, 4])  [PASS]
C2 /routes/999/timetable -> status -> 404  [PASS]
C2 /routes/1/timetable without operator_b -> status -> 422  [PASS]
C3 POST /ai/search 'Pune to Goa under 800' -> status, parsed, total, ids -> (200, {'origin': 'Pune', 'destination': 'Goa', 'max_fare_inr': 800, 'bus_type': None}, 2, [42, 43])  [PASS]
C3 POST /ai/search 'I need an AC sleeper from Mumbai to Goa below INR 1,200' -> status, parsed, total, ids -> (200, {'origin': 'Mumbai', 'destination': 'Goa', 'max_fare_inr': 1200, 'bus_type': 'AC Sleeper'}, 0, [])  [PASS]
C3 POST /ai/search 'non ac bus Hyderabad to Pune' -> status, parsed, total, ids -> (200, {'origin': 'Hyderabad', 'destination': 'Pune', 'max_fare_inr': None, 'bus_type': 'Non-AC Seater'}, 2, [47, 48])  [PASS]
C3 POST /ai/search 'anything leaving Chennai' -> status, parsed, total, ids -> (200, {'origin': 'Chennai', 'destination': None, 'max_fare_inr': None, 'bus_type': None}, 4, [7, 8, 9, 10])  [PASS]
C3 POST /ai/search 'cheap bus to Bengaluru within 600 rupees' -> status, parsed, total, ids -> (200, {'origin': None, 'destination': 'Bengaluru', 'max_fare_inr': 600, 'bus_type': None}, 3, [8, 9, 10])  [PASS]
C3 POST /ai/search 'hello there' -> status -> 502  [PASS]
C3 POST /ai/search 'Delhi to Jaipur under 500' -> status -> 502  [PASS]
C3 POST /ai/search with no query -> status -> 422  [PASS]
C4 GET /advisories/search?q='refund for cancelling a ticket' -> [(1, 'Cancellation and refund policy', 0.4042), (3, 'Boarding time', 0.3397), (8, 'Delayed departure', 0.2981)]  [PASS]
C4 GET /advisories/search?q='luggage kg allowance' -> [(2, 'Luggage allowance', 0.6236), (6, 'Rest stops', 0.2722), (3, 'Boarding time', 0.2265)]  [PASS]
C4 GET /advisories/search?q='pay seat hold within minutes' -> [(5, 'Seat hold timer', 0.6025), (7, 'Child fares', 0.2683), (3, 'Boarding time', 0.2631)]  [PASS]
C4 GET /advisories/search?q='child ticket' -> [(7, 'Child fares', 0.4243), (3, 'Boarding time', 0.2774), (8, 'Delayed departure', 0.1826)]  [PASS]
C4 GET /advisories/search?q=ab -> status -> 422  [PASS]
C4 GET /advisories/search top_k=9 -> status -> 422  [PASS]

ALL PASS
```

</details>

<details>
<summary><b>Part D:</b> browser steps F1-F10 (all pass)</summary>

Run in order in the browser on a fresh database, with the API running and the page served at `http://localhost:5500`.

| Step | Action | Observed |
|---|---|---|
| F1 | open the page | 10 cards; message `40 trips found` |
| F2 | origin `Pune`, destination `Goa`, submit | 4 cards; message `4 trips found`; request `/trips?origin=Pune&destination=Goa`; first card title `Pune to Goa` |
| F3 | max fare `abc`, then `0`, submit | message `Max fare must be a positive whole number` both times; no request sent |
| F4 | clear origin and destination, max fare `600`, submit | message `12 trips found`; 10 cards |
| F5 | origin `Delhi`, others empty, submit | no cards; one element with class `empty` reading `No trips found` |
| F6 | search `Pune` to `Goa` again, click a book button while signed out | message `Please log in first`; no request sent |
| F7 | sign in as `diya@mail.test` with a wrong password | message `Wrong email or password`; nothing stored under `seatdesk_token` |
| F8 | sign in as `diya@mail.test` with `SeatDesk@2026` | message `Logged in as diya@mail.test`; a three-part token (two dots) stored under `seatdesk_token` |
| F9 | click the book button of the first Pune to Goa card (trip 42) | after the reload, message still `Seat held: booking #111, INR 620` |
| F10 | look at that card again | its seats-left figure went from `41` to `40` |

</details>
