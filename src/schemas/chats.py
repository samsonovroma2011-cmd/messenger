from pydantic import BaseModel, Field
from beanie import PydanticObjectId

class ChatCreate(BaseModel):
    chat_type: str = Field(default="private")
    users_ids: list[PydanticObjectId]
    title: str
    description: str
    avatar_url: str | None = None


class ChatUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    avatar_url: str | None = None