"""Reference walkthrough against a running server.

Usage (on a freshly loaded database):
    python load_seed.py
    uvicorn main:app --port 8000          (in another terminal)
    python scripts/walkthrough.py

Each step prints the request, the status and key values, and PASS/FAIL against the brief.
"""
import base64
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv("SEATDESK_API", "http://127.0.0.1:8000")
PASSWORD = "SeatDesk@2026"
client = httpx.Client(base_url=BASE, timeout=10)
_tokens = {}
failures = []


def token_for(email):
    if email not in _tokens:
        r = client.post("/auth/login", json={"email": email, "password": PASSWORD})
        r.raise_for_status()
        _tokens[email] = r.json()["access_token"]
    return _tokens[email]


def call(method, path, as_user=None, token=None, **kwargs):
    headers = kwargs.pop("headers", {})
    if as_user:
        token = token_for(as_user)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return client.request(method, path, headers=headers, **kwargs)


def check(step, description, response, expected_status, extra_ok=True, show=None):
    ok = response.status_code == expected_status and extra_ok
    if not ok:
        failures.append(step)
    body = show if show is not None else _short(response)
    print(f"{step} {description} -> {response.status_code} {body}  [{'PASS' if ok else 'FAIL'}]")
    return response


def _short(response):
    try:
        return json.dumps(response.json())
    except ValueError:
        return response.text[:200]


def page_ok(body, total, page, limit, ids):
    return (body["total"], body["page"], body["limit"], [i["id"] for i in body["items"]]) == \
        (total, page, limit, ids)


def page_summary(body):
    return (f"total {body['total']}, page {body['page']}, limit {body['limit']}, "
            f"ids {[i['id'] for i in body['items']]}")


NOTIFICATIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "notifications.log")


def read_notifications():
    if not os.path.exists(NOTIFICATIONS):
        return []
    with open(NOTIFICATIONS, encoding="utf-8") as f:
        return f.read().splitlines()


def tamper_payload(token):
    """Change the role inside the payload but keep the original signature."""
    header, payload, signature = token.split(".")
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    data["role"] = "operator"
    new_payload = base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()
    return f"{header}.{new_payload}.{signature}"


def main():
    aarav = "aarav@mail.test"

    # W01
    check("W01", "GET /health", call("GET", "/health"), 200)

    # W02
    r = client.post("/auth/login", json={"email": aarav, "password": "wrong-password"})
    check("W02", "POST /auth/login aarav wrong password", r, 401,
          r.json().get("detail") == "Wrong email or password")

    # W03
    r = call("GET", "/auth/me", as_user=aarav)
    expected = {"id": 5, "email": "aarav@mail.test", "full_name": "Aarav Rao", "role": "passenger"}
    check("W03", "GET /auth/me (aarav)", r, 200,
          r.json() == expected and "password_hash" not in r.text)

    # W04
    check("W04", "GET /auth/me no token", call("GET", "/auth/me"), 401)

    # W05
    new_user = {"email": "new.user@mail.test", "password": "Passw0rd!", "full_name": "New User"}
    r = client.post("/auth/register", json=new_user)
    body = r.json()
    check("W05", "POST /auth/register new.user", r, 201,
          "access_token" in body and body.get("token_type") == "bearer",
          show=json.dumps({"access_token": "<jwt>", "token_type": body.get("token_type")}))

    # W06
    check("W06", "POST /auth/register same again", client.post("/auth/register", json=new_user), 400)

    # W07
    short = dict(new_user, email="short.pw@mail.test", password="short")
    check("W07", "POST /auth/register password 'short'", client.post("/auth/register", json=short), 422,
          show="(validation error)")

    # W08
    r = call("GET", "/trips")
    b = r.json()
    first = {"id": 2, "origin": "Bengaluru", "destination": "Chennai", "operator": "Highway Kings",
             "departure_at": "2026-12-01 18:00:00", "bus_type": "AC Sleeper", "fare_inr": 920,
             "seats_left": 26}
    check("W08", "GET /trips", r, 200,
          page_ok(b, 40, 1, 10, [2, 3, 4, 5, 7, 8, 9, 10, 12, 13]) and b["items"][0] == first
          and "x-process-time" in r.headers,
          show=page_summary(b) + f" first={json.dumps(b['items'][0])}"
               f" X-Process-Time={r.headers.get('x-process-time')}")

    # W09 - W12
    for step, query, total, page, limit, expected_ids in [
        ("W09", "origin=Pune&destination=Goa", 4, 1, 10, [42, 43, 44, 45]),
        ("W10", "max_fare=600", 12, 1, 10, [5, 8, 9, 10, 22, 23, 24, 25, 27, 28]),
        ("W11", "origin=pune&destination=goa&max_fare=800", 2, 1, 10, [42, 43]),
        ("W12", "page=2&limit=15", 40, 2, 15,
         [20, 22, 23, 24, 25, 27, 28, 29, 30, 32, 33, 34, 35, 37, 38]),
    ]:
        r = call("GET", f"/trips?{query}")
        check(step, f"GET /trips?{query}", r, 200,
              page_ok(r.json(), total, page, limit, expected_ids), show=page_summary(r.json()))

    # W13
    check("W13", "GET /trips?max_fare=0", call("GET", "/trips?max_fare=0"), 422, show="(validation error)")
    check("W13", "GET /trips?limit=51", call("GET", "/trips?limit=51"), 422, show="(validation error)")

    # W14
    r = call("GET", "/trips/22")
    t = r.json()
    check("W14", "GET /trips/22", r, 200,
          (t["origin"], t["destination"], t["departure_at"], t["bus_type"], t["fare_inr"], t["seats_left"])
          == ("Pune", "Mumbai", "2026-12-01 18:00:00", "AC Seater", 280, 35))
    check("W14", "GET /trips/999", call("GET", "/trips/999"), 404)

    # W15
    check("W15", "GET /operator/summary (aarav)", call("GET", "/operator/summary", as_user=aarav), 403)

    # W16
    check_summary("W16", 182705, {"confirmed": 62, "cancelled": 18, "held": 14, "completed": 16},
                  "Goa to Mumbai", 38)

    # W17
    stale_ids = [8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107]
    r = call("POST", "/operator/release-stale-holds", as_user=OPS)
    check("W17", "POST /operator/release-stale-holds (ops.manager)", r, 200,
          r.json() == {"released": 12, "booking_ids": stale_ids})
    r = call("POST", "/operator/release-stale-holds", as_user=OPS)
    check("W17", "POST /operator/release-stale-holds again", r, 200,
          r.json() == {"released": 0, "booking_ids": []})

    # W18
    check_summary("W18", 182705, {"confirmed": 62, "cancelled": 30, "held": 2, "completed": 16},
                  "Goa to Mumbai", 34)

    # W19
    log_before = read_notifications()
    r = call("POST", "/bookings", as_user=aarav, json={"trip_id": 22, "seats": 3})
    expected = {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840,
                "status": "held", "created_at": "2026-12-01 09:00:00"}
    check("W19", "POST /bookings trip 22 seats 3 (aarav)", r, 201, r.json() == expected)
    time.sleep(0.3)  # the background task runs just after the response
    new_lines = read_notifications()[len(log_before):]
    line = next((x for x in new_lines if x.startswith("booking 111:")), None)
    print(f"W19 notifications.log -> {line!r}  [{'PASS' if line else 'FAIL'}]")
    if not line:
        failures.append("W19")
    r = call("GET", "/trips/22")
    check("W19", "GET /trips/22 seats_left", r, 200, r.json()["seats_left"] == 32,
          show=f"seats_left {r.json()['seats_left']}")

    # W20
    for body, user, expected_status, label in [
        ({"trip_id": 22, "seats": 0}, aarav, 422, "seats 0"),
        ({"trip_id": 22, "seats": 7}, aarav, 422, "seats 7"),
        ({"trip_id": 999, "seats": 1}, aarav, 404, "trip_id 999"),
        ({"trip_id": 1, "seats": 1}, aarav, 400, "trip_id 1 (departed)"),
        ({"trip_id": 22, "seats": 1}, "ops.manager@seatdesk.test", 403, "valid body as ops.manager"),
        ({"trip_id": 22, "seats": 1}, None, 401, "valid body, no token"),
    ]:
        r = call("POST", "/bookings", as_user=user, json=body)
        check("W20", f"POST /bookings {label}", r, expected_status,
              show="(validation error)" if r.status_code == 422 else None)

    # W21 relies on W17 having released stale holds #14 and #63 on trip 15 (4 seats).
    run_w21(aarav)
    run_w22(aarav)

    # W23
    check_summary("W23", 183545, {"confirmed": 63, "cancelled": 30, "held": 6, "completed": 16},
                  "Bengaluru to Hyderabad", 47)

    run_w24(aarav)
    run_w25()
    run_w26_w27(aarav)

    # W28
    check_summary("W28", 180771, {"confirmed": 59, "cancelled": 34, "completed": 17, "held": 5},
                  "Bengaluru to Hyderabad", 45)
    check_ledger(105, 14)

    return finish_extra_checks(aarav)


OPS = "ops.manager@seatdesk.test"
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "seatdesk.db")


def check_summary(step, revenue, by_status, route, route_seats):
    r = call("GET", "/operator/summary", as_user=OPS)
    b = r.json()
    check(step, "GET /operator/summary (ops.manager)", r, 200,
          b.get("revenue_inr") == revenue and b.get("bookings_by_status") == by_status
          and b.get("busiest_route") == route and b.get("busiest_route_seats") == route_seats)


def check_ledger(rows, refunds):
    """Read the ledger straight from the SQLite file the server uses."""
    import sqlite3
    with sqlite3.connect(DB_PATH) as conn:
        total = conn.execute("SELECT COUNT(*) FROM ledger").fetchone()[0]
        refund_rows = conn.execute("SELECT COUNT(*) FROM ledger WHERE entry_type = 'refund'").fetchone()[0]
    ok = (total, refund_rows) == (rows, refunds)
    if not ok:
        failures.append("LEDGER")
    print(f"LEDGER after W28 -> {total} rows, {refund_rows} refunds  [{'PASS' if ok else 'FAIL'}]")


def run_w22(aarav):
    check("W22", "POST /bookings/111/pay (diya)",
          call("POST", "/bookings/111/pay", as_user="diya@mail.test"), 403)
    r = call("POST", "/bookings/111/pay", as_user=aarav)
    check("W22", "POST /bookings/111/pay (aarav)", r, 200, r.json().get("status") == "confirmed")
    check("W22", "POST /bookings/111/pay (aarav) again",
          call("POST", "/bookings/111/pay", as_user=aarav), 400)


def run_w24(aarav):
    conductor = "conductor.one@seatdesk.test"
    path = "/bookings/111/status"
    for user, new_status, expected, label in [
        (aarav, "boarded", 403, "as aarav {boarded}"),
        (conductor, "completed", 400, "as conductor.one {completed}"),
        (conductor, "held", 422, "as conductor.one {held}"),
        (conductor, "boarded", 200, "as conductor.one {boarded}"),
        (conductor, "boarded", 400, "as conductor.one {boarded} again"),
        (conductor, "completed", 200, "as conductor.one {completed}"),
    ]:
        r = call("PATCH", path, as_user=user, json={"status": new_status})
        extra = r.json().get("status") == new_status if expected == 200 else True
        check("W24", f"PATCH {path} {label}", r, expected, extra,
              show="(validation error)" if r.status_code == 422 else None)
    check("W24", "POST /bookings/111/cancel (aarav) on a completed booking",
          call("POST", "/bookings/111/cancel", as_user=aarav), 400)


def run_w25():
    for booking_id, user, expected, refund, label in [
        (3, "dev@mail.test", 200, 740, "dev, 21.25 h -> 50% of 1480"),
        (18, "ishaan@mail.test", 200, 2034, "ishaan, 36.75 h -> 90% of 2260"),
        (1, "rohan@mail.test", 200, 0, "rohan, 9 h -> 0%"),
        (1, "rohan@mail.test", 400, None, "rohan again"),
        (6, "kabir@mail.test", 200, 0, "kabir, held booking"),
        (2, "rohan@mail.test", 403, None, "rohan, not his booking"),
    ]:
        r = call("POST", f"/bookings/{booking_id}/cancel", as_user=user)
        extra = r.json().get("refund_inr") == refund if expected == 200 else True
        check("W25", f"POST /bookings/{booking_id}/cancel ({label})", r, expected, extra)


def run_w26_w27(aarav):
    r = call("GET", "/bookings?status=held", as_user="ops.manager@seatdesk.test")
    check("W26", "GET /bookings?status=held (ops.manager)", r, 200,
          r.json()["total"] == 5 and [b["id"] for b in r.json()["items"]] == [38, 112, 113, 114, 115],
          show=page_summary(r.json()))
    r = call("GET", "/bookings", as_user=aarav)
    check("W27", "GET /bookings (aarav)", r, 200,
          r.json()["total"] == 15
          and [b["id"] for b in r.json()["items"]] == [22, 27, 28, 35, 41, 62, 72, 82, 91, 106],
          show=page_summary(r.json()))
    check("W27", "GET /bookings (conductor.one)",
          call("GET", "/bookings", as_user="conductor.one@seatdesk.test"), 403)
    r = call("GET", "/bookings", as_user="ops.manager@seatdesk.test")
    check("W27", "GET /bookings (ops.manager)", r, 200, r.json()["total"] == 115,
          show=f"total {r.json()['total']}")


def run_w21(aarav):
    for expected_id in (112, 113, 114, 115):
        r = call("POST", "/bookings", as_user=aarav, json={"trip_id": 15, "seats": 6})
        check("W21", "POST /bookings trip 15 seats 6 (aarav)", r, 201,
              r.json().get("id") == expected_id and r.json().get("amount_inr") == 8940,
              show=f"id {r.json().get('id')} amount_inr {r.json().get('amount_inr')}")
    r = call("GET", "/trips/15")
    check("W21", "GET /trips/15", r, 200, r.json()["seats_left"] == 0,
          show=f"seats_left {r.json()['seats_left']}")
    r = call("POST", "/bookings", as_user=aarav, json={"trip_id": 15, "seats": 1})
    check("W21", "POST /bookings trip 15 seats 1 (aarav)", r, 400,
          "0 seats" in str(r.json().get("detail", "")))


def finish_extra_checks(aarav):

    # Token tampering evidence
    good = token_for(aarav)
    check("T1", "GET /auth/me altered payload (role->operator)",
          call("GET", "/auth/me", token=tamper_payload(good)), 401)
    check("T2", "GET /auth/me altered signature",
          call("GET", "/auth/me", token=good[:-4] + ("AAAA" if not good.endswith("AAAA") else "BBBB")), 401)
    other = jwt.encode({"sub": "5", "role": "passenger",
                        "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                       "a-completely-different-secret-of-32-chars!", algorithm="HS256")
    check("T3", "GET /auth/me token signed with a different secret",
          call("GET", "/auth/me", token=other), 401)
    expired = jwt.encode({"sub": "5", "role": "passenger",
                          "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                         os.getenv("JWT_SECRET", ""), algorithm="HS256")
    check("T4", "GET /auth/me expired token", call("GET", "/auth/me", token=expired), 401)
    long_pw = client.post("/auth/login", json={"email": aarav, "password": "x" * 80})
    check("T5", "POST /auth/login 80-byte password", long_pw, 401)

    # CORS evidence
    pre = {"Access-Control-Request-Method": "POST"}
    r = client.options("/bookings", headers={**pre, "Origin": "http://localhost:5500"})
    allow = r.headers.get("access-control-allow-origin")
    check("CORS1", "OPTIONS /bookings Origin http://localhost:5500", r, 200,
          allow == "http://localhost:5500", show=f"access-control-allow-origin: {allow}")
    r = client.options("/bookings", headers={**pre, "Origin": "http://evil.test"})
    allow = r.headers.get("access-control-allow-origin")
    check("CORS2", "OPTIONS /bookings Origin http://evil.test", r, 400,
          allow is None, show=f"access-control-allow-origin: {allow}")

    print()
    print("ALL PASS" if not failures else f"FAILED: {', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
