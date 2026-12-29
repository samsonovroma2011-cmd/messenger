import logging
from datetime import datetime

from beanie import PydanticObjectId

import src.exceptions as ex
from src.models.messages import Message
from src.repositories.messages import MessagesRepository
from src.schemas.messages import MessageCreate, MessageUpdate
from src.services.chats import ChatsService
from src.services.users import UsersService

logger = logging.getLogger(__name__)


class MessagesService:
    def __init__(self, users: UsersService, chats: ChatsService, messages: MessagesRepository):
        self.users = users
        self.chats = chats
        self.messages = messages

    async def get_messages_in_chat(
        self,
        user_id: PydanticObjectId,
        chat_id: PydanticObjectId,
        before: datetime | None = None,
        limit: int = 50,
    ) -> list[Message]:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        return await self.messages.get_messages_paginated(
            chat_id=chat_id, before=before, limit=limit
        )

    async def send_message(
        self,
        sender_id: PydanticObjectId,
        chat_id: PydanticObjectId,
        message_data: MessageCreate,
    ) -> Message:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if sender_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        if message_data.reply_to_id:
            reply_message = await self.messages.get_by_id(message_data.reply_to_id)
            if not reply_message or reply_message.chat_id != chat_id:
                raise ex.MessageNotFoundError()

        new_message = await self.messages.add(
            {
                "chat_id": chat_id,
                "sender_id": sender_id,
                "text": message_data.text,
                "reply_to_id": message_data.reply_to_id,
            }
        )

        await self.chats.update_last_activity(chat_id, new_message.created_at)

        return new_message

    async def delete_message(
        self,
        message_id: PydanticObjectId,
        user_id: PydanticObjectId,
        chat_id: PydanticObjectId,
    ) -> None:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        message = await self.messages.get_by_id(message_id)
        if not message:
            raise ex.MessageNotFoundError()

        if message.chat_id != chat_id:
            raise ex.MessageNotFoundError()

        if message.sender_id != user_id and user_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        await self.messages.delete(message_id)

        logger.info(f"🗑️ Пользователь {user_id} удалил сообщение {message_id} в чате {chat_id}")

        latest_message = await self.messages.get_latest_message(chat_id)

        if latest_message:
            await self.chats.update_last_activity(chat_id, latest_message.created_at)
        else:
            await self.chats.update_last_activity(chat_id, chat.created_at)

    async def edit_message(
        self,
        chat_id: PydanticObjectId,
        user_id: PydanticObjectId,
        message_id: PydanticObjectId,
        message_data: MessageUpdate,
    ) -> Message:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        message = await self.messages.get_by_id(message_id)
        if not message:
            raise ex.MessageNotFoundError()

        if message.chat_id != chat_id:
            raise ex.MessageNotFoundError()

        if message.sender_id != user_id:
            raise ex.PermissionDeniedError()

        update_data = message_data.model_dump(exclude_unset=True)

        if not update_data:
            raise ex.BadRequestError()

        updated_message = await self.messages.edit(message_id, {"$set": update_data})
        if updated_message is None:
            raise ex.MessageNotFoundError()

        logger.info(
            f"✏️ Пользователь {user_id} отредактировал сообщение {message_id} в чате {chat_id}"
        )

        return updated_message
