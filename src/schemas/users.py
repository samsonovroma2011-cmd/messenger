from datetime import datetime

from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    nick_name: str
    user_name: str = Field(max_length=30)
    email: EmailStr
    password: str = Field(min_length=6)


class UserUpdate(BaseModel):
    nick_name: str | None = None
    user_name: str | None = Field(None, max_length=30)
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=6)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: PydanticObjectId
    nick_name: str
    user_name: str
    email: EmailStr
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserFilter(BaseModel):
    user_name: str | None = None
    nick_name: str | None = None
    email: EmailStr | None = None
