from src.repositories.base import BaseRepository
from src.models.messages import Message
from beanie import PydanticObjectId
from datetime import datetime

class MessagesRepository(BaseRepository):
    def __init__(self):
        super().__init__(model=Message)

    async def get_messages_paginated(
            self,
            chat_id: PydanticObjectId,
            before: datetime | None = None,
            limit: int = 50
    ) -> list[Message]:
        query = self.model.find(self.model.chat_id == chat_id)

        if before:
            query = query.find(self.model.created_at < before)

        messages = await query.sort(-self.model.created_at).limit(limit).to_list()

        return messages

    async def get_latest_message(self, chat_id: PydanticObjectId) -> Message:
        return await self.model.find(
            self.model.chat_id == chat_id
        ).sort(-self.model.created_at).first_or_none()