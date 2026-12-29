import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from beanie import PydanticObjectId
from jose import JWTError

from src.websockets.manager import manager
from src.schemas.messages import MessageCreate
from src.security import security
from src.api.dependencies import get_services
from src.exceptions.chats import ChatNotFoundError, UserNotInChatError

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/chats/{chat_id}/ws")
async def websocket_endpoint(
        websocket: WebSocket,
        chat_id: PydanticObjectId,
        token: str = Query(...)
):
    await websocket.accept()
    logger.info(f"🔥 ПОПЫТКА ПОДКЛЮЧЕНИЯ К WS. Чат: {chat_id}")

    try:
        payload = security.decode_token(token)

        if payload is None:
            raise ValueError("Невалидный токен (decode_token вернул None)")

        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("Нет ID в токене")
    except (JWTError, ValueError) as e:
        logger.warning(f"🚨 ОШИБКА АВТОРИЗАЦИИ В WS: {repr(e)}")
        await websocket.send_json({"error": "Невалидный токен"})
        await websocket.close(code=1008)
        return

    services = get_services()

    try:
        await services.chats.get_chat_by_id(chat_id, PydanticObjectId(user_id))
    except (ChatNotFoundError, UserNotInChatError) as e:
        logger.warning(
            f"🚨 ОТКАЗ В ДОСТУПЕ К WS. Чат: {chat_id}, пользователь: {user_id}. "
            f"{e.__class__.__name__}: {e.detail}"
        )
        await websocket.send_json({"error": e.detail})
        await websocket.close(code=1008)
        return

    await manager.connect(websocket, chat_id)

    try:
        while True:
            data = await websocket.receive_json()
            try:
                message_in = MessageCreate(**data)
                new_message = await services.messages.send_message(
                    sender_id=PydanticObjectId(user_id),
                    chat_id=chat_id,
                    message_data=message_in
                )
                await manager.broadcast_to_chat(chat_id, new_message.model_dump_json())
            except Exception as e:
                logger.error(f"Ошибка при обработке сообщения: {e}")
                await websocket.send_json({"error": str(e)})

    except WebSocketDisconnect:
        manager.disconnect(websocket, chat_id)