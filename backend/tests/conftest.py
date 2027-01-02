"""Tests run against a real PostgreSQL database, named by TEST_DATABASE_URL. It is wiped on each run."""

import os

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://casecracker:casecracker@localhost:5432/casecracker_test")
os.environ["ENVIRONMENT"] = "test"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db import SessionLocal, engine
from app.main import app
from app.models import Case, User
from app.security import hash_password
from app.seed import seed_achievements, seed_cases

PASSWORD = "detective1"


@pytest.fixture(scope="session", autouse=True)
def database():
    if not engine.url.database.endswith("_test"):
        pytest.exit("The test database name must end in _test, because it is wiped.")
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    with SessionLocal() as session:
        seed_cases(session)
        seed_achievements(session)


@pytest.fixture(autouse=True)
def clean_users(database):
    yield
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM case_attempts; DELETE FROM users; DELETE FROM login_failures"))


@pytest.fixture
def db(database):
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def new_student():
    """Return a function that registers a student and gives a logged-in client."""
    def make(email="asha@example.com", name="Asha"):
        client = TestClient(app)
        reply = client.post("/api/auth/register", json={"name": name, "email": email, "password": PASSWORD})
        assert reply.status_code == 201, reply.text
        client.headers["Authorization"] = f"Bearer {reply.json()['access_token']}"
        return client
    return make


@pytest.fixture
def student(new_student):
    return new_student()


@pytest.fixture
def admin(db):
    db.add(User(name="Admin", email="admin@example.com", password_hash=hash_password(PASSWORD), role="ADMIN"))
    db.commit()
    client = TestClient(app)
    token = client.post("/api/auth/login", json={"email": "admin@example.com", "password": PASSWORD}).json()
    client.headers["Authorization"] = f"Bearer {token['access_token']}"
    return client


@pytest.fixture
def cafe(db):
    return db.scalar(select(Case).where(Case.title == "Café Crisis"))


@pytest.fixture
def attempt_id(student, cafe):
    return student.post(f"/api/cases/{cafe.id}/attempts").json()["attempt_id"]
