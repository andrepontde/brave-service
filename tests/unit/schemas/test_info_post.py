from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import ValidationError

from brave_service.api.v1.schemas.info_post import (
    InfoPostCreate,
    InfoPostResponse,
    InfoPostUpdate,
)


def test_info_post_create_accepts_title_and_content() -> None:
    post = InfoPostCreate(title="Visa renewal", content="Visit the local office.")

    assert post.title == "Visa renewal"
    assert post.content == "Visit the local office."


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "content": "Information"},
        {"title": "Information", "content": ""},
        {"title": "x" * 256, "content": "Information"},
    ],
)
def test_info_post_create_rejects_invalid_fields(
    payload: dict[str, str],
) -> None:
    with pytest.raises(ValidationError):
        InfoPostCreate(**payload)


def test_info_post_update_allows_partial_changes() -> None:
    update = InfoPostUpdate(content="Updated information")

    assert update.title is None
    assert update.content == "Updated information"


def test_info_post_response_reads_attributes() -> None:
    response = InfoPostResponse.model_validate(
        SimpleNamespace(
            id=UUID("c013c8c0-6a1a-4f3d-bbf2-d9c5d3776752"),
            title="Lawyer",
            content="Contact details",
        )
    )

    assert response.id == UUID("c013c8c0-6a1a-4f3d-bbf2-d9c5d3776752")
    assert response.title == "Lawyer"
    assert response.content == "Contact details"
