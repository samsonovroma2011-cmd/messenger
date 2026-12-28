from src.exceptions.base import NotFoundError, UnauthorizedError, ConflictError


class UserNotFoundError(NotFoundError):
    detail = "Пользователь не найден"


class IncorrectPasswordError(UnauthorizedError):
    detail = "Неверный пароль"


class UserNameAlreadyTakenError(ConflictError):
    detail = "user_name уже занят"


class EmailAlreadyTakenError(ConflictError):
    detail = "email уже зарегистрирован"