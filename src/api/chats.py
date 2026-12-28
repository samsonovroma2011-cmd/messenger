from fastapi import APIRouter, status, Body
from beanie import PydanticObjectId
from src.api.dependencies import CurrentUserDep, ServicesDep
from src.schemas.chats import ChatCreate, ChatUpdate, ChatResponse
from src.models.chats import Chat

router = APIRouter(prefix="/chats", tags=["Чаты"])

@router.post(
    "/",
    response_model=ChatResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_chat(
        chat_data: ChatCreate,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> ChatResponse:
    return await service.chats.create_chat(chat_data, current_user.id)

@router.get(
    "/",
    response_model=list[ChatResponse]
)
async def get_user_chats(current_user: CurrentUserDep, service: ServicesDep) -> list[ChatResponse]:
    return await service.chats.get_user_chats(current_user.id)

@router.get(
    "/{chat_id}",
    response_model=ChatResponse
)
async def get_chat_by_id(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> ChatResponse:
    return await service.chats.get_chat_by_id(chat_id, current_user.id)

@router.patch(
    "/{chat_id}",
    response_model=ChatResponse
)
async def update_chat(
        chat_id: PydanticObjectId,
        chat_data: ChatUpdate,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> ChatResponse:
    return await service.chats.update_chat(chat_id, current_user.id, chat_data)

@router.delete(
    "/{chat_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_chat(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> None:
    await service.chats.delete_chat(chat_id, current_user.id)

@router.post(
    "/{chat_id}/members",
    response_model=ChatResponse
)
async def add_user_to_chat(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
        new_user_id: PydanticObjectId = Body(..., embed=True)
) -> ChatResponse:
    return await service.chats.add_user_to_chat(chat_id, current_user.id, new_user_id)

@router.delete(
    "/{chat_id}/members/{target_user_id}",
    response_model=ChatResponse
)
async def remove_user_from_chat(
        chat_id: PydanticObjectId,
        target_user_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> ChatResponse:
    return await service.chats.remove_user_from_chat(chat_id, current_user.id, target_user_id)

@router.delete(
    "/{chat_id}/leave",
    status_code=status.HTTP_204_NO_CONTENT
)
async def leave_from_chat(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> None:
    await service.chats.leave_from_chat(chat_id, current_user.id)

@router.post(
    "/{chat_id}/admins",
    response_model=ChatResponse
)
async def promote_to_admin(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
        target_user_id: PydanticObjectId = Body(..., embed=True)
) -> ChatResponse:
    return await service.chats.promote_to_admin(chat_id, current_user.id, target_user_id)

@router.delete(
    "/{chat_id}/admins/{target_user_id}",
    response_model=ChatResponse
)
async def demote_from_admin(
        chat_id: PydanticObjectId,
        target_user_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep
) -> ChatResponse:
    return await service.chats.demote_from_admin(chat_id, current_user.id, target_user_id)

@router.patch(
    "/{chat_id}/owner",
    response_model=ChatResponse,
)
async def transfer_ownership(
        chat_id: PydanticObjectId,
        current_user: CurrentUserDep,
        service: ServicesDep,
        new_owner_id: PydanticObjectId = Body(..., embed=True)
) -> ChatResponse:
    return await service.chats.transfer_ownership(chat_id, current_user.id, new_owner_id)