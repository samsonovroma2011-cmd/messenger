from datetime import datetime
from fastapi import APIRouter, Query, status
from beanie import PydanticObjectId
from src.models.messages import Message
from src.api.dependencies import CurrentUserDep, ServicesDep
from src.schemas.messages import MessageCreate, MessageUpdate

router = APIRouter(prefix="/chats/{chat_id}/messages", tags=["Сообщения"])

@router.get("", response_model=list[Message])
async def get_messages(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
        before:datetime | None = None,
        limit: int = Query(50, le=100)
) -> list[Message]:
    return await service.messages.get_messages_in_chat(current_user.id, chat_id, before, limit)

@router.post("", response_model=Message, status_code=status.HTTP_201_CREATED)
async def send_message(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
        data: MessageCreate
):
    sent_message = await service.messages.send_message(current_user.id, chat_id, data)
    return sent_message

@router.delete("/{message_id}")
async def delete_message(
        chat_id: PydanticObjectId,
        message_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
) -> None:
    await service.messages.delete_message(message_id, current_user.id, chat_id)

@router.patch("/{message_id}", response_model=Message)
async def update_message(
        chat_id: PydanticObjectId,
        message_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
        data: MessageUpdate
) -> Message:
    return await service.messages.edit_message(chat_id, current_user.id, message_id, data)