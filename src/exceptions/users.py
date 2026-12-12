from src.exceptions.base import NotFoundError, UnauthorizedError, ConflictError

class UserNotFoundError(NotFoundError):
    detail = "Пользователь не найден"

class IncorrectPasswordError(UnauthorizedError):
    detail = "Неверный пароль"

class UserAlreadyExistsError(ConflictError):
    detail = "Пользователь с таким логином или почтой уже существует"