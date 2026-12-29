from beanie import PydanticObjectId
from pydantic import BaseModel, Field


class MessageCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    reply_to_id: PydanticObjectId | None = None


class MessageUpdate(BaseModel):
    text: str | None = Field(None, min_length=1, max_length=2000)
    reply_to_id: PydanticObjectId | None = None
