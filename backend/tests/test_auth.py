from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select, update

from app.config import get_settings
from app.main import app
from app.models import LoginFailure, User

from .conftest import PASSWORD


def login(client, email="asha@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_register_creates_a_student_with_a_hashed_password(student, db):
    me = student.get("/api/auth/me").json()
    assert (me["role"], me["level"], me["xp"]) == ("STUDENT", 1, 0)
    assert db.scalar(select(User.password_hash)).startswith("$argon2")


def test_a_role_cannot_be_chosen_at_registration(client):
    body = {"name": "Eve", "email": "eve@example.com", "password": PASSWORD, "role": "ADMIN"}
    assert client.post("/api/auth/register", json=body).status_code == 422


@pytest.mark.parametrize("password", ["short1", "onlyletters", "12345678"])
def test_weak_passwords_are_rejected(client, password):
    body = {"name": "Eve", "email": "eve@example.com", "password": password}
    assert client.post("/api/auth/register", json=body).status_code == 422


def test_duplicate_email_is_rejected_whatever_the_case(student, client):
    body = {"name": "Asha", "email": "ASHA@example.com", "password": PASSWORD}
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_wrong_email_and_wrong_password_look_the_same(student, client):
    unknown, wrong = login(client, "nobody@example.com"), login(client, password="wrong-pass1")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_login_is_blocked_after_five_failures_and_opens_again(student, client, db):
    for _ in range(5):
        assert login(client, password="wrong-pass1").status_code == 401
    assert login(client).status_code == 429
    db.execute(update(LoginFailure).values(at=datetime.now(timezone.utc) - timedelta(minutes=16)))
    db.commit()
    assert login(client).status_code == 200


def test_refresh_uses_an_http_only_cookie(student, client):
    cookie = login(client).headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    token = client.post("/api/auth/refresh").json()["access_token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_logout_ends_access_and_refresh_tokens(student):
    cookie = student.cookies.get("refresh_token")
    assert student.post("/api/auth/logout").status_code == 204
    assert student.get("/api/auth/me").status_code == 401
    student.cookies.set("refresh_token", cookie)
    assert student.post("/api/auth/refresh").status_code == 401


def test_tokens_cannot_be_forged_expired_or_swapped(student, client, db):
    user, settings = db.scalar(select(User)), get_settings()
    claims = {"sub": str(user.id), "kind": "access", "ver": 0, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}

    def status(secret=settings.jwt_secret, **changes):
        token = jwt.encode(claims | changes, secret, algorithm="HS256")
        return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code

    assert status() == 200
    assert status(secret="x" * 40) == 401
    assert status(exp=datetime.now(timezone.utc) - timedelta(seconds=1)) == 401
    assert status(kind="refresh") == 401


def test_deactivated_users_are_locked_out(student, client, db):
    db.execute(update(User).values(is_active=False))
    db.commit()
    assert student.get("/api/auth/me").status_code == 401
    assert login(client).status_code == 401


def test_every_other_endpoint_needs_a_login(client):
    open_paths = {"/api/health", "/api/auth/register", "/api/auth/login", "/api/auth/refresh"}
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in open_paths:
            continue
        for method in methods:
            url = path.format(attempt_id=1, dataset_id=1, case_id=1, challenge_id=1, column="x")
            assert client.request(method.upper(), url).status_code == 401, (method, path)
            checked += 1
    assert checked >= 14


def test_administrators_cannot_play_cases(admin):
    assert admin.get("/api/cases").status_code == 403
