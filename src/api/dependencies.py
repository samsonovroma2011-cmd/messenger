from dataclasses import dataclass
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from src.exceptions import UnauthorizedError, UserNotFoundError
from src.models.users import User
from src.repositories.chats import ChatsRepository
from src.repositories.messages import MessagesRepository
from src.repositories.users import UsersRepository
from src.security import security
from src.services.chats import ChatsService
from src.services.messages import MessagesService
from src.services.users import UsersService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


@dataclass
class Services:
    users: UsersService
    chats: ChatsService
    messages: MessagesService


def get_services() -> Services:
    users_service = UsersService(UsersRepository())
    chats_service = ChatsService(ChatsRepository(), users_service)
    messages_service = MessagesService(users_service, chats_service, MessagesRepository())
    return Services(
        users=users_service,
        chats=chats_service,
        messages=messages_service,
    )


ServicesDep = Annotated[Services, Depends(get_services)]


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    service: ServicesDep,
) -> User:
    payload = security.decode_token(token)
    if payload is None:
        raise UnauthorizedError()

    user_id_raw = payload.get("sub")
    if not user_id_raw:
        raise UnauthorizedError()

    try:
        user_id = PydanticObjectId(user_id_raw)
    except Exception:
        raise UnauthorizedError() from None

    user = await service.users.get_by_id(user_id)
    if not user:
        raise UserNotFoundError()

    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


async def get_current_user_id(current_user: CurrentUserDep) -> PydanticObjectId:
    if current_user.id is None:
        raise UnauthorizedError()
    return current_user.id


CurrentUserIdDep = Annotated[PydanticObjectId, Depends(get_current_user_id)]
