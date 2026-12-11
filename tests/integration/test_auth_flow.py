import pytest
from sqlalchemy.orm import Session

from brave_service.database.models import Admin
from brave_service.services.auth.auth_service import PASSWORD_HASHER

JWT_TEST_SECRET = "test-secret-key-for-integration-tests-only"
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "correct-password"


def create_admin(database_engine, email: str = ADMIN_EMAIL) -> None:
    with Session(database_engine) as db:
        db.add(
            Admin(
                email=email,
                password_hash=PASSWORD_HASHER.hash(ADMIN_PASSWORD),
            )
        )
        db.commit()


def test_admin_login_token_access_and_logout(
    database_engine,
    api_request,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", JWT_TEST_SECRET)
    create_admin(database_engine)

    login_response = api_request(
        "POST",
        "/api/v1/auth/login",
        payload={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    admin_response = api_request(
        "GET",
        "/api/v1/admin/bookings",
        headers=auth_headers,
    )
    assert admin_response.status_code == 200
    assert admin_response.json() == []

    logout_response = api_request(
        "POST",
        "/api/v1/auth/logout",
        headers=auth_headers,
    )
    assert logout_response.status_code == 204

    revoked_response = api_request(
        "GET",
        "/api/v1/admin/bookings",
        headers=auth_headers,
    )
    assert revoked_response.status_code == 401


@pytest.mark.parametrize(
    ("email", "password"),
    [
        (ADMIN_EMAIL, "incorrect-password"),
        ("unknown@example.com", ADMIN_PASSWORD),
    ],
)
def test_admin_login_rejects_invalid_credentials(
    database_engine,
    api_request,
    monkeypatch: pytest.MonkeyPatch,
    email: str,
    password: str,
) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", JWT_TEST_SECRET)
    create_admin(database_engine)

    response = api_request(
        "POST",
        "/api/v1/auth/login",
        payload={"email": email, "password": password},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"
