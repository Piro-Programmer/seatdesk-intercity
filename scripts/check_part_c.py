"""Part C checkpoints.

Usage (on a freshly loaded database):
    python load_seed.py
    uvicorn main:app --port 8000          (in another terminal, for the endpoint checks)
    python scripts/check_part_c.py

The algorithm checks (C1) run without the server; the endpoint checks need it.
"""
import os
import sys

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import seed_data  # noqa: E402
from app.algorithms import (duplicate_bookings, merge_sorted,  # noqa: E402
                            pairs_for_budget_hashed, pairs_for_budget_nested,
                            second_highest_fare)

BASE = os.getenv("SEATDESK_API", "http://127.0.0.1:8000")
failures = []


def check(step, description, actual, expected):
    ok = actual == expected
    if not ok:
        failures.append(step)
    print(f"{step} {description} -> {actual!r}  [{'PASS' if ok else 'FAIL'}]")
    if not ok:
        print(f"      expected {expected!r}")


def c1_algorithms():
    check("C1", "merge_sorted([360, 540, 1320], [375, 540, 900])",
          merge_sorted([360, 540, 1320], [375, 540, 900]), [360, 375, 540, 540, 900, 1320])
    check("C1", "merge_sorted([], [5])", merge_sorted([], [5]), [5])
    check("C1", "merge_sorted tuples, key=t[0] (ties take a first)",
          merge_sorted([(1, "a"), (2, "a")], [(1, "b"), (2, "b")], key=lambda t: t[0]),
          [(1, "a"), (1, "b"), (2, "a"), (2, "b")])

    check("C1", "second_highest_fare([920, 700, 920, 690, 700])",
          second_highest_fare([920, 700, 920, 690, 700]), 700)
    check("C1", "second_highest_fare([500, 500])", second_highest_fare([500, 500]), None)
    check("C1", "second_highest_fare([])", second_highest_fare([]), None)

    small = [{"passenger_id": 1, "trip_id": 2}, {"passenger_id": 1, "trip_id": 2},
             {"passenger_id": 1, "trip_id": 2}, {"passenger_id": 3, "trip_id": 2}]
    check("C1", "duplicate_bookings(small example)", duplicate_bookings(small), [(1, 2)])

    data = seed_data.build()
    fares = [t["fare_inr"] for t in data["trips"]]
    check("C1", "max(fares) on seed data", max(fares), 1530)
    check("C1", "second_highest_fare(seed fares)", second_highest_fare(fares), 1500)
    check("C1", "duplicate_bookings(seed bookings)", duplicate_bookings(data["bookings"]),
          [(6, 15), (15, 48), (18, 47), (20, 43)])

    pairs_1000 = [(0, 25), (2, 24), (23, 42), (27, 42)]
    pairs_1500 = [(0, 34), (2, 33), (17, 29), (20, 30), (20, 43), (25, 40), (35, 45), (35, 47),
                  (42, 44), (45, 46), (46, 47)]
    for budget, expected_pairs in ((1000, pairs_1000), (1500, pairs_1500)):
        check("C1", f"pairs_for_budget_nested(fares, {budget})",
              pairs_for_budget_nested(fares, budget), (expected_pairs, 1225))
        check("C1", f"pairs_for_budget_hashed(fares, {budget})",
              pairs_for_budget_hashed(fares, budget), (expected_pairs, 50))


def c2_timetable(client):
    def timetable(route_id, a, b):
        r = client.get(f"/routes/{route_id}/timetable", params={"operator_a": a, "operator_b": b})
        return r.status_code, r.json()

    status, items = timetable(1, "Coastline Express", "Highway Kings")
    check("C2", "route 1 Coastline Express + Highway Kings -> status, trip ids",
          (status, [i["trip_id"] for i in items]), (200, [2, 3, 4, 5]))
    check("C2", "route 1 operators in merged order", [i["operator"] for i in items],
          ["Highway Kings", "Coastline Express", "Highway Kings", "Coastline Express"])
    check("C2", "route 1 departures", [i["departure_at"] for i in items],
          ["2026-12-01 18:00:00", "2026-12-02 06:15:00", "2026-12-02 21:45:00",
           "2026-12-03 10:00:00"])
    swapped = timetable(1, "Highway Kings", "Coastline Express")
    check("C2", "route 1 with operators swapped is identical", swapped, (status, items))
    status, items = timetable(1, "Highway Kings", "Nobody")
    check("C2", "route 1 Highway Kings + Nobody -> status, trip ids",
          (status, [i["trip_id"] for i in items]), (200, [2, 4]))
    r = client.get("/routes/999/timetable",
                   params={"operator_a": "Coastline Express", "operator_b": "Highway Kings"})
    check("C2", "/routes/999/timetable -> status", r.status_code, 404)
    r = client.get("/routes/1/timetable", params={"operator_a": "Highway Kings"})
    check("C2", "/routes/1/timetable without operator_b -> status", r.status_code, 422)


def main():
    c1_algorithms()

    client = httpx.Client(base_url=BASE, timeout=10)
    try:
        client.get("/health")
    except httpx.HTTPError:
        print(f"\nServer not reachable at {BASE}: endpoint checks skipped.")
        failures.append("SERVER")
    else:
        c2_timetable(client)

    print()
    print("ALL PASS" if not failures else f"FAILED: {', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
