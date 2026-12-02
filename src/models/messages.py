from beanie import Document, PydanticObjectId
from pydantic import Field
from datetime import datetime, timezone


class Message(Document):
    chat_id: PydanticObjectId
    sender_id: PydanticObjectId

    text: str = Field(..., min_length=1, max_length=2000)
    reply_to_id: PydanticObjectId | None = None

    is_deleted: bool = False
    deleted_for: list[PydanticObjectId] = Field(default_factory=list)
    read_by: list[PydanticObjectId] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime | None = None

    is_edited: bool = False

    class Settings:
        name = "messages"
        indexes = [
            [("chat_id", 1), ("created_at", -1)],
            [("chat_id", 1), ("text", "text")],
        ]