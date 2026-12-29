from datetime import UTC, datetime

from beanie import Document, PydanticObjectId
from pydantic import Field


class Chat(Document):
    chat_type: str = Field(default="private")
    users_ids: list[PydanticObjectId]
    owner_id: PydanticObjectId
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    title: str | None = None
    description: str | None = None
    avatar_url: str | None = None
    admin_ids: list[PydanticObjectId] = Field(default_factory=list)
    last_message_id: PydanticObjectId | None = None
    last_message_sender_id: PydanticObjectId | None = None

    class Settings:
        name = "chats"
        indexes = ["users_ids", "updated_at"]
