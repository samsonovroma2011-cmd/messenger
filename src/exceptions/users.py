from src.exceptions.base import NotFoundError

class UserNotFoundError(NotFoundError):
    detail = "Пользователь не найден"