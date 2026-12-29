from datetime import datetime
from typing import Literal

from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatCreate(BaseModel):
    chat_type: Literal["private", "group"] = Field(default="private")
    users_ids: list[PydanticObjectId]
    title: str
    description: str
    avatar_url: str | None = None

    @field_validator("chat_type")
    @classmethod
    def validate_chat_type(cls, v):
        if v not in ("private", "group"):
            raise ValueError(f"chat_type must be 'private' or 'group', got '{v}'")
        return v


class ChatUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    avatar_url: str | None = None


class ChatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: PydanticObjectId
    chat_type: Literal["private", "group"]
    users_ids: list[PydanticObjectId]
    owner_id: PydanticObjectId
    created_at: datetime
    updated_at: datetime
    title: str | None = None
    description: str | None = None
    avatar_url: str | None = None
    admin_ids: list[PydanticObjectId]
    last_message_id: PydanticObjectId | None = None
    last_message_sender_id: PydanticObjectId | None = None
