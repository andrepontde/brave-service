import asyncio
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from brave_service.database.connection import Base, get_db
from brave_service.main import app


@pytest.fixture
def database_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def api_request(database_engine) -> Callable[..., httpx.Response]:
    def send_request(
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        async def send() -> httpx.Response:
            def override_get_db() -> Iterator[Session]:
                with Session(database_engine) as db:
                    yield db

            app.dependency_overrides[get_db] = override_get_db
            try:
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport,
                    base_url="http://test",
                ) as client:
                    return await client.request(
                        method,
                        path,
                        json=payload,
                        headers=headers,
                    )
            finally:
                app.dependency_overrides.pop(get_db, None)

        return asyncio.run(send())

    return send_request
