import os
os.environ["ENVIRONMENT"] = "test"
from typing import AsyncGenerator
from pytest import fixture
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from beanie import init_beanie
from httpx import ASGITransport, AsyncClient, Response 
from src.main import app
from src.config import settings
from src.models.users import User
from src.models.chats import Chat
from src.models.messages import Message

@fixture
async def db() -> AsyncGenerator[AsyncDatabase, None]:
    async with AsyncMongoClient(settings.MONGO_URL) as client:
        await client.drop_database(settings.MONGO_NAME)
        db = client[settings.MONGO_NAME]

        await init_beanie(
            database=db,
            document_models=[User, Chat, Message]
        )

        yield db

@fixture
async def ac(db: AsyncDatabase) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(base_url="http://test", transport=transport) as client:
        yield client

@fixture
async def register_response(ac: AsyncClient) -> Response:
    return await ac.post(
        "/auth/register",
        json={
            "nick_name": "test_nick",
            "user_name": "test_name",
            "email": "test@example.com",
            "password": "test_password"
        }
    )

@fixture
async def login_response(ac: AsyncClient, register_response: Response) -> Response:
    return await ac.post(
        "/auth/login",
        data={
            "username": "test_name",
            "password": "test_password"
        }
    )