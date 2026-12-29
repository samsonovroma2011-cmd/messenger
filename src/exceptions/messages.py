from src.exceptions.base import NotFoundError


class MessageNotFoundError(NotFoundError):
    detail = "Сообщение не найдено"
