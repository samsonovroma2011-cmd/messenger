from typing import Annotated
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from src.repositories.chats import ChatsRepository
from src.services.chats import ChatsService
from src.models.users import User
from src.services.users import UsersService
from src.repositories.users import UsersRepository
from src.repositories.messages import MessagesRepository
from src.services.messages import MessagesService
from src.security import security


class Services:
    def __init__(self):
        self.users_repository = UsersRepository()
        self.chats_repository = ChatsRepository()
        self.messages_repository = MessagesRepository()

        self.users = UsersService(self.users_repository)
        self.chats = ChatsService(self.chats_repository, self.users_repository)
        self.messages = MessagesService(self.users_repository, self.chats_repository, self.messages_repository)


def get_services():
    return Services()


ServicesDep = Annotated[Services, Depends(get_services)]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

class CurrentUser:
    async def __call__(self, token: str = Depends(oauth2_scheme)) -> User:
        payload = security.decode_token(token)

        user_id: str = payload.get("sub")

        user = await UsersRepository().get_by_id(user_id)

        return user

get_current_user = CurrentUser()


CurrentUserDep = Annotated[User, Depends(get_current_user)]