import logging

from beanie import init_beanie
from pymongo import AsyncMongoClient

from src.config import settings
from src.models.chats import Chat
from src.models.messages import Message
from src.models.users import User

logger = logging.getLogger(__name__)


class MongoConnector:
    def __init__(self) -> None:
        self.client: AsyncMongoClient | None = None

    async def connect(self) -> None:
        try:
            self.client = AsyncMongoClient(settings.MONGO_URL)
            db = self.client[settings.MONGO_NAME]
            await init_beanie(
                database=db,
                document_models=[User, Chat, Message],
            )
            logger.info("✅ Подключение к MongoDB и Beanie установлено")
        except Exception as e:
            logger.critical(f"🔥 КРИТИЧЕСКАЯ ОШИБКА подключения к MongoDB: {e}")
            raise e

    async def disconnect(self) -> None:
        if self.client is not None:
            await self.client.close()
            self.client = None
            logger.info("🛑 Соединение с MongoDB закрыто")


mongo_connector = MongoConnector()
