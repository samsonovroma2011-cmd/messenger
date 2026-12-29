from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from src.database import mongo_connector
from src.exceptions.base import BaseAppError
from src.api.users import router as users_router
from src.api.auth import router as auth_router
from src.api.chats import router as chats_router
from src.api.messages import router as messages_router
from src.api.websockets import router as ws_router
from src.logger import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Запуск приложения Messenger API...")
    await mongo_connector.connect()
    yield
    logger.info("🛑 Остановка приложения...")
    await mongo_connector.disconnect()

app = FastAPI(
    title="Messenger API",
    lifespan=lifespan,
    docs_url=None,
)

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        swagger_js_url="/static/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui.css",
    )


@app.exception_handler(BaseAppError)
async def app_http_error_handler(request: Request, exc: BaseAppError):
    logger.warning(f"Бизнес-ошибка: {exc.__class__.__name__} | {exc.detail}")

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.__class__.__name__,
            "detail": exc.detail
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Критическая ошибка при запросе {request.method} {request.url}")

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": exc.__class__.__name__,
            "detail": "Ошибка сервера"
        }
    )


app.include_router(users_router)
app.include_router(auth_router)
app.include_router(chats_router)
app.include_router(messages_router)
app.include_router(ws_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
