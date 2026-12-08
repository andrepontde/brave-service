from dataclasses import dataclass


@dataclass(frozen=True)
class CreateInfoPostCommand:
    title: str
    content: str


@dataclass(frozen=True)
class UpdateInfoPostCommand:
    title: str | None
    content: str | None
