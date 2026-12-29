from typing import Any

from beanie import PydanticObjectId
from fastapi import APIRouter, Query, status

from src.api.dependencies import CurrentUserDep, ServicesDep
from src.schemas.users import UserFilter, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["Пользователи"])


@router.get("/", response_model=list[UserResponse])
async def get_users(service: ServicesDep, search_users: UserFilter = Query()) -> Any:
    return await service.users.get_users(search_users)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(service: ServicesDep, user_id: PydanticObjectId) -> Any:
    return await service.users.get_by_id(user_id)


@router.patch("/me", response_model=UserResponse)
async def update_user(
    user_data: UserUpdate, service: ServicesDep, current_user: CurrentUserDep
) -> Any:
    assert current_user.id is not None
    return await service.users.update_user(current_user.id, user_data)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(service: ServicesDep, current_user: CurrentUserDep) -> None:
    assert current_user.id is not None
    await service.users.delete_user(current_user.id)
