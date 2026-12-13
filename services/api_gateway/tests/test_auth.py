"""Tests HTTP sur une socket locale et sur la base temporaire migrée de la suite."""

from datetime import UTC, datetime, timedelta
import secrets
import socket
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

from fastapi import Depends, FastAPI
import httpx
import jwt
import pytest
from sqlalchemy import create_engine, select
import uvicorn

from services.api_gateway.app import provision_admin
from services.api_gateway.app.core.config import Settings
from services.api_gateway.app.core.database import database_engine, transaction
from services.api_gateway.app.core.security import ISSUER, auth_settings, passwords, require_role
from services.api_gateway.app.main import app
from services.api_gateway.app.models.entities import User


@pytest.fixture(scope="module")
def settings():
    return Settings(jwt_secret=secrets.token_urlsafe(48), jwt_ttl_minutes=30)


@pytest.fixture(scope="module")
def client(db, settings):
    # Ces deux routes existent uniquement dans l’application de test.
    harness = FastAPI()
    for role in ("ADMIN", "STUDENT"):
        harness.add_api_route(f"/test/{role}", lambda: {"ok": True},
                              dependencies=[Depends(require_role(role))])
    harness.mount("/", app)
    overrides = {database_engine: lambda: db, auth_settings: lambda: settings}
    harness.dependency_overrides.update(overrides)
    app.dependency_overrides.update(overrides)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(harness, log_level="error", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 10
            while not server.started and thread.is_alive() and monotonic() < deadline:
                sleep(0.02)
            assert server.started
            with httpx.Client(base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", trust_env=False) as http:
                yield http
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            for key in overrides:
                app.dependency_overrides.pop(key)


ROOT = "/api/v1/auth"


def new_student(client):
    payload = {"name": "  Lina  ", "email": f"{uuid4()}@example.org", "password": secrets.token_urlsafe(24)}
    response = client.post(f"{ROOT}/register", json=payload)
    assert response.status_code == 201
    return payload, response.json()


def test_registration_and_duplicate(client, db):
    payload, profile = new_student(client)
    assert set(profile) == {"user_id", "email", "name", "role"}
    assert (profile["role"], profile["name"]) == ("STUDENT", "Lina")
    with transaction(db) as session:
        user = session.scalar(select(User).where(User.email == payload["email"]))
        assert user.password_hash.startswith("$argon2id$")
        assert passwords.verify(payload["password"], user.password_hash)
    assert client.post(f"{ROOT}/register", json={**payload, "email": payload["email"].upper()}).status_code == 409


@pytest.mark.parametrize("change", [
    {"role": "ADMIN"}, {"name": " "}, {"email": "invalide"}, {"password": "court"},
])
def test_invalid_registration(client, change):
    data = {"name": "Lina", "email": f"{uuid4()}@example.org", "password": secrets.token_urlsafe(24)}
    assert client.post(f"{ROOT}/register", json={**data, **change}).status_code == 422


@pytest.mark.parametrize("role,other", [("ADMIN", "STUDENT"), ("STUDENT", "ADMIN")])
def test_login_profile_and_role(client, db, monkeypatch, role, other):
    if role == "ADMIN":
        email, password = f"{uuid4()}@example.org", secrets.token_urlsafe(24)
        monkeypatch.setattr(provision_admin, "transaction", lambda: transaction(db))
        monkeypatch.setattr(provision_admin.sys.stdin, "isatty", lambda: True)
        monkeypatch.setattr("builtins.input", lambda _: email)
        monkeypatch.setattr(provision_admin.getpass, "getpass", lambda _: password)
        assert provision_admin.main() == 0
    else:
        payload, _ = new_student(client)
        email, password = payload["email"], payload["password"]
    response = client.post(f"{ROOT}/login", json={"email": email.upper(), "password": password})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access_token", "expires_in", "role", "token_type"}
    assert (body["expires_in"], body["role"], body["token_type"]) == (1800, role, "Bearer")
    headers = {"Authorization": "Bearer " + body["access_token"]}
    profile = client.get(f"{ROOT}/me", headers=headers)
    assert profile.status_code == 200
    assert set(profile.json()) == {"email", "user_id", "name", "role"}
    assert (profile.json()["email"], profile.json()["role"]) == (email, role)
    assert client.get(f"/test/{role}", headers=headers).status_code == 200
    assert client.get(f"/test/{other}", headers=headers).status_code == 403
    # Un changement de rôle en base prend effet même pour un jeton déjà émis.
    with transaction(db) as session:
        session.scalar(select(User).where(User.email == email)).role = other
    assert client.get(f"/test/{role}", headers=headers).status_code == 403


def test_wrong_password(client):
    payload, _ = new_student(client)
    response = client.post(f"{ROOT}/login", json={"email": payload["email"], "password": secrets.token_urlsafe(24)})
    assert response.status_code == 401


@pytest.mark.parametrize("case", ["missing", "malformed", "wrong_signature", "expired"])
def test_rejected_credentials(client, settings, case):
    _, profile = new_student(client)
    key = settings.jwt_secret.get_secret_value() if case == "expired" else secrets.token_urlsafe(48)
    now = datetime.now(UTC)
    token = jwt.encode({"sub": profile["user_id"], "iss": ISSUER, "iat": now - timedelta(minutes=5),
                        "exp": now + timedelta(seconds=-1 if case == "expired" else 60)}, key, algorithm="HS256")
    headers = {} if case == "missing" else {"Authorization": "Bearer " + ("invalid" if case == "malformed" else token)}
    response = client.get(f"{ROOT}/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_database_outage(client, db, monkeypatch):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        unavailable = create_engine(db.url.set(host="127.0.0.1", port=reserved.getsockname()[1]),
                                    connect_args={"connect_timeout": 2})
        monkeypatch.setitem(app.dependency_overrides, database_engine, lambda: unavailable)
        try:
            response = client.post(f"{ROOT}/login", json={"email": "demo@example.org", "password": "unused"})
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
            assert client.get("/health").status_code == 200
        finally:
            unavailable.dispose()
