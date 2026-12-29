class BaseAppError(Exception):
    status_code: int = 500
    detail: str = "Ошибка"

    def __init__(self, detail: str | None = None):
        if detail is not None:
            self.detail = detail
        super().__init__(self.detail)


class BadRequestError(BaseAppError):
    status_code = 400


class UnauthorizedError(BaseAppError):
    status_code = 401


class ForbiddenError(BaseAppError):
    status_code = 403


class PermissionDeniedError(ForbiddenError):
    detail = "У вас нет прав на выполнение этого действия"


class NotFoundError(BaseAppError):
    status_code = 404


class ConflictError(BaseAppError):
    status_code = 409
