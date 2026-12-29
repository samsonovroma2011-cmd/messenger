import logging
from collections import defaultdict

from beanie import PydanticObjectId
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[PydanticObjectId, list[WebSocket]] = defaultdict(list)

    async def connect(self, websocket: WebSocket, chat_id: PydanticObjectId):
        self.active_connections[chat_id].append(websocket)
        logger.info(
            f"🔌 Новое подключение к чату {chat_id}. Всего в сети: {len(self.active_connections[chat_id])}"
        )

    def disconnect(self, websocket: WebSocket, chat_id: PydanticObjectId):
        if websocket in self.active_connections[chat_id]:
            self.active_connections[chat_id].remove(websocket)
            logger.info(
                f"❌ Отключение от чата {chat_id}. Осталось: {len(self.active_connections[chat_id])}"
            )

            if not self.active_connections[chat_id]:
                del self.active_connections[chat_id]
                logger.info(f"🗑️ Чат {chat_id} пуст, удален из памяти.")

    async def broadcast_to_chat(self, chat_id: PydanticObjectId, message: str):
        if chat_id in self.active_connections:
            for connection in list(self.active_connections[chat_id]):
                try:
                    await connection.send_text(message)
                except Exception:
                    self.disconnect(connection, chat_id)


manager = ConnectionManager()
