import logging
from beanie import PydanticObjectId
from src.repositories.users import UsersRepository
from src.models.users import User
from src.schemas.users import UserCreate, UserUpdate, UserFilter
from src.security import security
import src.exceptions as ex

logger = logging.getLogger(__name__)


class UsersService:
    def __init__(self, users: UsersRepository):
        self.users = users

    async def get_users(self, user_data: UserFilter) -> list[User]:
        filters = user_data.model_dump(exclude_none=True)

        logger.info(f"🔍 Поиск пользователей. Фильтры: {filters}")

        return await self.users.get_users(
            user_name=user_data.user_name,
            nick_name=user_data.nick_name,
            email=user_data.email
        )

    async def get_by_id(self, user_id: PydanticObjectId) -> User:
        user = await self.users.get_by_id(user_id)
        if not user:
            raise ex.UserNotFoundError()

        return user

    async def get_users_by_ids(self, users_ids: list[PydanticObjectId]) -> list[User]:
        return await self.users.get_users_by_ids([str(uid) for uid in users_ids])

    async def register_user(self, user_data: UserCreate) -> User:
        existing_login = await self.users.get_one(user_name=user_data.user_name)
        if existing_login:
            logger.warning(f"⚠️ Попытка регистрации с занятым логином: {user_data.user_name}")
            raise ex.UserNameAlreadyTakenError()

        existing_email = await self.users.get_one(email=user_data.email)
        if existing_email:
            logger.warning(f"⚠️ Попытка регистрации с занятым email: {user_data.email}")
            raise ex.EmailAlreadyTakenError()

        data = user_data.model_dump()
        password = data.pop("password")
        data["hashed_password"] = security.get_password_hash(password)

        user = await self.users.add(data)

        logger.info(f"👤 Зарегистрирован новый пользователь: {user.user_name} (ID: {user.id})")
        return user

    async def login_user(self, user_name: str, password: str) -> tuple[User, str] | None:
        user = await self.users.get_one(user_name=user_name)

        if not user:
            logger.warning(f"⚠️ Попытка входа: пользователь '{user_name}' не найден")
            raise ex.UserNotFoundError()

        if not security.verify_password(password, user.hashed_password):
            logger.warning(f"⚠️ Неверный пароль для пользователя: {user_name}")
            raise ex.IncorrectPasswordError()

        token = security.create_token(data={"sub": str(user.id)})
        logger.info(f"🔑 Пользователь {user.user_name} (ID: {user.id}) вошел в систему")
        return user, token

    async def delete_user(self, id: PydanticObjectId) -> None:
        await self.users.delete(id)
        logger.info(f"🗑️ Пользователь с ID {id} удалён")

    async def update_user(self, id: PydanticObjectId, data: UserUpdate) -> User | None:
        update_dict = data.model_dump(exclude_unset=True)

        if "email" in update_dict:
            existing_email = await self.users.get_one(email=update_dict["email"])
            if existing_email and existing_email.id != id:
                logger.warning(f"⚠️ Попытка смены email на занятый: {update_dict['email']}")
                raise ex.EmailAlreadyTakenError()

        if "user_name" in update_dict:
            existing_login = await self.users.get_one(user_name=update_dict["user_name"])
            if existing_login and existing_login.id != id:
                logger.warning(f"⚠️ Попытка смены логина на занятый: {update_dict['user_name']}")
                raise ex.UserNameAlreadyTakenError()

        if "password" in update_dict:
            password = update_dict.pop("password")
            update_dict["hashed_password"] = security.get_password_hash(password)

        await self.users.edit(id, {"$set": update_dict})
        logger.info(f"✏️ Профиль пользователя с ID {id} обновлён.")
        return await self.users.get_by_id(id)