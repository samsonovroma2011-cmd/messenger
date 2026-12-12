import logging
from pymongo import AsyncMongoClient
from src.models.chats import Chat
from src.models.users import User
from src.models.messages import Message
from src.config import settings
from beanie import init_beanie

logger = logging.getLogger(__name__)

class MongoConnector:
    def __init__(self):
        self.client: AsyncMongoClient = AsyncMongoClient(settings.MONGO_URL)
        self.db = self.client[settings.MONGO_NAME]

    async def connect(self):
        try:
            await init_beanie(
                database=self.db,
                document_models=[User, Chat, Message]
            )
            logger.info(f"🗄️ Успешное подключение к MongoDB: {settings.MONGO_NAME}")
        except Exception as e:
            logger.critical(f"🔥 КРИТИЧЕСКАЯ ОШИБКА подключения к MongoDB: {e}")
            raise e

    def disconnect(self):
        if self.client:
            self.client.close()
            logger.info(f"🔌 Отключено от MongoDB: {settings.MONGO_NAME}")

mongo_connector = MongoConnector()