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
