import re

from beanie import PydanticObjectId
from pymongo.errors import DuplicateKeyError

from src.exceptions.users import EmailAlreadyTakenError, UserNameAlreadyTakenError
from src.models.users import User
from src.repositories.base import BaseRepository


class UsersRepository(BaseRepository[User]):
    def __init__(self) -> None:
        super().__init__(model=User)

    async def create(self, user: User) -> User:
        try:
            await user.insert()
            return user
        except DuplicateKeyError as e:
            key_pattern = (e.details or {}).get("keyPattern", {})
            if "user_name" in key_pattern:
                raise UserNameAlreadyTakenError()
            elif "email" in key_pattern:
                raise EmailAlreadyTakenError()
            raise

    async def add(self, data: dict) -> User:
        user = self.model(**data)
        return await self.create(user)

    async def edit(self, id: PydanticObjectId, data: dict) -> None:
        try:
            await self.model.find_one(self.model.id == id).update(data)
        except DuplicateKeyError as e:
            key_pattern = (e.details or {}).get("keyPattern", {})
            if "user_name" in key_pattern:
                raise UserNameAlreadyTakenError()
            elif "email" in key_pattern:
                raise EmailAlreadyTakenError()
            raise

    async def get_users(
        self, user_name: str | None = None, nick_name: str | None = None, email: str | None = None
    ) -> list[User]:
        filters: dict[str, dict[str, str]] = {}

        if user_name:
            filters["user_name"] = {"$regex": re.escape(user_name), "$options": "i"}
        if nick_name:
            filters["nick_name"] = {"$regex": re.escape(nick_name), "$options": "i"}
        if email:
            filters["email"] = {"$regex": re.escape(email), "$options": "i"}

        if not filters:
            return await self.model.find({}).limit(50).to_list()

        users = await self.model.find(filters).limit(50).to_list()
        return users

    async def get_users_by_ids(self, users: list[str]) -> list[User]:
        object_ids = [PydanticObjectId(u) for u in users]
        return await self.model.find({"_id": {"$in": object_ids}}).to_list()
