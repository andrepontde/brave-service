import asyncio
from typing import Any
from unittest.mock import Mock
from uuid import UUID

import httpx

from brave_service.api.v1.dependencies import get_current_admin
from brave_service.database.connection import get_db
from brave_service.database.models import Admin, InfoPost
from brave_service.main import app

POST_ID = UUID("c013c8c0-6a1a-4f3d-bbf2-d9c5d3776752")


async def send_info_post_request(
    db_session: Mock,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    authenticated: bool = True,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)

    def override_get_db() -> Mock:
        return db_session

    app.dependency_overrides[get_db] = override_get_db
    if authenticated:
        app.dependency_overrides[get_current_admin] = lambda: Admin(
            id=1,
            email="admin@example.com",
            password_hash="unused",
        )

    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.request(method, path, json=payload)
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_admin, None)


def test_create_info_post_requires_admin(db_session: Mock) -> None:
    response = asyncio.run(
        send_info_post_request(
            db_session,
            "POST",
            "/api/v1/admin/info-posts",
            {"title": "Visa renewal", "content": "Visit the local office."},
            authenticated=False,
        )
    )

    assert response.status_code == 401


def test_create_info_post_returns_created_post(db_session: Mock) -> None:
    def assign_database_id(post: InfoPost) -> None:
        post.id = POST_ID

    db_session.refresh.side_effect = assign_database_id
    response = asyncio.run(
        send_info_post_request(
            db_session,
            "POST",
            "/api/v1/admin/info-posts",
            {"title": "Visa renewal", "content": "Visit the local office."},
        )
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": str(POST_ID),
        "title": "Visa renewal",
        "content": "Visit the local office.",
    }


def test_list_info_posts_returns_posts(db_session: Mock) -> None:
    db_session.query.return_value.order_by.return_value.all.return_value = [
        InfoPost(id=POST_ID, title="Visa renewal", content="Visit the local office.")
    ]

    response = asyncio.run(
        send_info_post_request(
            db_session,
            "GET",
            "/api/v1/admin/info-posts",
        )
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(POST_ID),
            "title": "Visa renewal",
            "content": "Visit the local office.",
        }
    ]


def test_get_info_post_returns_post(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = (
        InfoPost(id=POST_ID, title="Visa renewal", content="Visit the local office.")
    )

    response = asyncio.run(
        send_info_post_request(
            db_session,
            "GET",
            f"/api/v1/admin/info-posts/{POST_ID}",
        )
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Visa renewal"


def test_update_info_post_updates_post(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = (
        InfoPost(id=POST_ID, title="Old title", content="Old details")
    )

    response = asyncio.run(
        send_info_post_request(
            db_session,
            "PUT",
            f"/api/v1/admin/info-posts/{POST_ID}",
            {"content": "New details"},
        )
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": str(POST_ID),
        "title": "Old title",
        "content": "New details",
    }
    db_session.commit.assert_called_once_with()


def test_delete_info_post_returns_no_content(db_session: Mock) -> None:
    post = InfoPost(id=POST_ID, title="Visa renewal", content="Details")
    db_session.query.return_value.filter.return_value.first.return_value = post

    response = asyncio.run(
        send_info_post_request(
            db_session,
            "DELETE",
            f"/api/v1/admin/info-posts/{POST_ID}",
        )
    )

    assert response.status_code == 204
    db_session.delete.assert_called_once_with(post)
    db_session.commit.assert_called_once_with()


def test_info_post_routes_reject_invalid_uuid(db_session: Mock) -> None:
    response = asyncio.run(
        send_info_post_request(
            db_session,
            "GET",
            "/api/v1/admin/info-posts/not-a-uuid",
        )
    )

    assert response.status_code == 422
