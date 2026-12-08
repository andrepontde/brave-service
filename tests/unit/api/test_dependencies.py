from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import UUID

import jwt
import pytest
from fastapi import HTTPException

from brave_service.api.v1.dependencies import get_current_admin
from brave_service.database.models import Admin
from brave_service.services.auth.jwt import create_access_token

JWT_TEST_SECRET = "test-secret-key-for-unit-tests-only-32bytes"


def test_get_current_admin_looks_up_admin_by_uuid(
    db_session: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_id = UUID("6ab2ad01-357c-4c0e-b3df-c340da7c0e98")
    admin = Admin(
        id=admin_id,
        email="admin@example.com",
        password_hash="unused",
    )
    db_session.query.return_value.filter.return_value.first.return_value = admin
    monkeypatch.setenv("JWT_SECRET_KEY", JWT_TEST_SECRET)

    result = get_current_admin(create_access_token(admin_id), db_session)

    assert result is admin
    db_session.query.assert_called_once_with(Admin)


def test_get_current_admin_rejects_non_uuid_subject(
    db_session: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = JWT_TEST_SECRET
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": "1",
            "jti": "test-token",
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "iss": "brave-service",
        },
        secret,
        algorithm="HS256",
    )

    with pytest.raises(HTTPException) as error:
        get_current_admin(token, db_session)

    assert error.value.status_code == 401
