import logging
from datetime import datetime

from beanie import PydanticObjectId

import src.exceptions as ex
from src.models.chats import Chat
from src.repositories.chats import ChatsRepository
from src.schemas.chats import ChatCreate, ChatUpdate
from src.services.users import UsersService

logger = logging.getLogger(__name__)


class ChatsService:
    def __init__(self, chats: ChatsRepository, users: UsersService):
        self.chats = chats
        self.users = users

    async def get_by_id(self, chat_id: PydanticObjectId) -> Chat | None:
        return await self.chats.get_by_id(chat_id)

    async def update_last_activity(
        self, chat_id: PydanticObjectId, last_activity: datetime
    ) -> None:
        await self.chats.edit_chat(chat_id, {"$set": {"updated_at": last_activity}})

    async def create_chat(self, chat_data: ChatCreate, creator_id: PydanticObjectId) -> Chat:
        creator_id = PydanticObjectId(creator_id)

        all_users_ids = list(
            set([PydanticObjectId(uid) for uid in chat_data.users_ids] + [creator_id])
        )

        users = await self.users.get_users_by_ids(all_users_ids)

        if len(users) != len(all_users_ids):
            raise ex.UserNotFoundError()

        if chat_data.chat_type == "private":
            if len(all_users_ids) != 2:
                raise ex.PrivateChatLimitError()
            if not await self.chats.chat_uniqueness_check(all_users_ids):
                raise ex.ChatAlreadyExistsError()

        if chat_data.chat_type == "group" and not chat_data.title:
            raise ex.MissingChatTitleError()

        chat_dict = {
            "chat_type": chat_data.chat_type,
            "title": chat_data.title,
            "description": chat_data.description,
            "avatar_url": chat_data.avatar_url,
            "users_ids": all_users_ids,
            "owner_id": creator_id,
            "admin_ids": [creator_id] if chat_data.chat_type == "group" else [],
        }

        new_chat = await self.chats.add(chat_dict)
        logger.info(
            f"🆕 Пользователь {creator_id} создал чат '{new_chat.title}' "
            f"(Тип: {new_chat.chat_type}, ID: {new_chat.id})"
        )

        return new_chat

    async def get_chat_by_id(
        self, chat_id: PydanticObjectId, current_user_id: PydanticObjectId
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if current_user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        return chat

    async def get_user_chats(self, current_user_id: PydanticObjectId) -> list[Chat]:
        return await self.chats.get_user_chats(current_user_id)

    async def add_user_to_chat(
        self,
        chat_id: PydanticObjectId,
        admin_id: PydanticObjectId,
        new_user_id: PydanticObjectId,
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if admin_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        if new_user_id in chat.users_ids:
            raise ex.UserAlreadyInChatError()

        if chat.chat_type == "private":
            raise ex.InvalidChatDataError("Нельзя добавить пользователя в приватный чат")

        user = await self.users.get_by_id(new_user_id)
        if not user:
            raise ex.UserNotFoundError()

        updated_chat = await self.chats.edit_chat(
            chat_id, {"$addToSet": {"users_ids": new_user_id}}
        )

        if not updated_chat:
            raise ex.ChatNotFoundError()

        logger.info(
            f"➕ Пользователь {new_user_id} добавлен в чат {chat_id} администратором {admin_id}"
        )

        return updated_chat

    async def remove_user_from_chat(
        self,
        chat_id: PydanticObjectId,
        admin_id: PydanticObjectId,
        target_user_id: PydanticObjectId,
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if admin_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        if target_user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        if target_user_id == chat.owner_id:
            raise ex.InvalidChatDataError("Нельзя удалить владельца чата")

        if target_user_id in chat.admin_ids:
            raise ex.UserIsAdminError()

        if target_user_id == admin_id:
            raise ex.InvalidChatDataError("Нельзя удалить самого себя. Используйте метод выхода")

        updated_chat = await self.chats.edit_chat(
            chat_id, {"$pull": {"users_ids": target_user_id, "admin_ids": target_user_id}}
        )
        if not updated_chat:
            raise ex.ChatNotFoundError()

        logger.info(
            f"➖ Пользователь {target_user_id} удален из чата {chat_id} администратором {admin_id}"
        )

        return updated_chat

    async def leave_from_chat(
        self, chat_id: PydanticObjectId, current_user_id: PydanticObjectId
    ) -> None:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if current_user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        if current_user_id == chat.owner_id:
            raise ex.InvalidChatDataError(
                "Владелец не может выйти из чата. Сначала передайте права или удалите чат."
            )

        await self.chats.edit_chat(
            chat_id, {"$pull": {"users_ids": current_user_id, "admin_ids": current_user_id}}
        )

        logger.info(f"🚪 Пользователь {current_user_id} самостоятельно вышел из чата {chat_id}")

    async def update_chat(
        self,
        chat_id: PydanticObjectId,
        admin_id: PydanticObjectId,
        update_data: ChatUpdate,
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if chat.chat_type == "private":
            raise ex.InvalidChatDataError("Нельзя изменить приватный чат")

        if admin_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        updated_chat = await self.chats.edit_chat(
            chat_id, update_data.model_dump(exclude_none=True)
        )

        if not updated_chat:
            raise ex.ChatNotFoundError()

        logger.info(f"✏️ Чат {chat_id} обновлен администратором {admin_id}")

        return updated_chat

    async def delete_chat(self, chat_id: PydanticObjectId, admin_id: PydanticObjectId) -> None:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if admin_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        if admin_id != chat.owner_id:
            raise ex.UserNotOwnerError()

        await self.chats.delete(chat_id)

        logger.info(f"🗑️ Чат {chat_id} удален владельцем {admin_id}")

    async def promote_to_admin(
        self,
        chat_id: PydanticObjectId,
        current_admin_id: PydanticObjectId,
        target_user_id: PydanticObjectId,
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if current_admin_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        if target_user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        if target_user_id in chat.admin_ids:
            raise ex.UserAlreadyAdminError()

        updated_chat = await self.chats.edit_chat(chat_id, {"$push": {"admin_ids": target_user_id}})
        if not updated_chat:
            raise ex.ChatNotFoundError()

        logger.info(
            f"👑 Пользователь {target_user_id} назначен администратором в чате {chat_id} "
            f"(кем: {current_admin_id})"
        )

        return updated_chat

    async def demote_from_admin(
        self,
        chat_id: PydanticObjectId,
        admin_id: PydanticObjectId,
        user_id: PydanticObjectId,
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if user_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        if admin_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        if user_id == chat.owner_id:
            raise ex.InvalidChatDataError("Нельзя снять права с владельца чата")

        if user_id not in chat.admin_ids:
            raise ex.UserNotAdminError()

        updated_chat = await self.chats.edit_chat(chat_id, {"$pull": {"admin_ids": user_id}})

        if not updated_chat:
            raise ex.ChatNotFoundError()

        logger.info(
            f"👤 Пользователь {user_id} лишен прав администратора в чате {chat_id} (кем: {admin_id})"
        )

        return updated_chat

    async def transfer_ownership(
        self,
        chat_id: PydanticObjectId,
        current_owner_id: PydanticObjectId,
        new_owner_id: PydanticObjectId,
    ) -> Chat:
        chat = await self.chats.get_by_id(chat_id)
        if not chat:
            raise ex.ChatNotFoundError()

        if chat.chat_type == "private":
            raise ex.InvalidChatDataError("Нельзя передать владельца приватного чата")

        if current_owner_id != chat.owner_id:
            raise ex.UserNotOwnerError()

        if new_owner_id not in chat.users_ids:
            raise ex.UserNotInChatError()

        if new_owner_id == current_owner_id:
            raise ex.InvalidChatDataError("Пользователь уже является владельцем")

        updated_chat = await self.chats.edit_chat(
            chat_id,
            {
                "$set": {"owner_id": new_owner_id},
                "$addToSet": {"admin_ids": new_owner_id},
            },
        )

        if not updated_chat:
            raise ex.ChatNotFoundError()

        logger.info(
            f"👑 Права владельца чата {chat_id} переданы от {current_owner_id} к {new_owner_id}"
        )

        return updated_chat
