import asyncio
from unittest.mock import Mock
from uuid import UUID

import httpx

from brave_service.database.connection import get_db
from brave_service.database.models import InfoPost
from brave_service.main import app

POST_ID = UUID("c013c8c0-6a1a-4f3d-bbf2-d9c5d3776752")


async def send_public_info_posts_request(db_session: Mock) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)

    def override_get_db() -> Mock:
        return db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.get("/api/v1/info-posts")
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_public_info_board_is_readable_without_admin_auth(
    db_session: Mock,
) -> None:
    db_session.query.return_value.order_by.return_value.all.return_value = [
        InfoPost(
            id=POST_ID,
            title="Getting settled in Ireland",
            content="Find your local community centre and ask about newcomer events.",
        )
    ]

    response = asyncio.run(send_public_info_posts_request(db_session))

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(POST_ID),
            "title": "Getting settled in Ireland",
            "content": "Find your local community centre and ask about newcomer events.",
        }
    ]


def test_public_info_board_reports_database_errors(db_session: Mock) -> None:
    db_session.query.return_value.order_by.return_value.all.side_effect = OSError(
        "database unavailable"
    )

    response = asyncio.run(send_public_info_posts_request(db_session))

    assert response.status_code == 500
    assert response.json()["detail"] == "Unexpected error occurred while listing info posts"
