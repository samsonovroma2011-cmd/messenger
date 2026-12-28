import os

os.environ["ENVIRONMENT"] = "test"

from typing import AsyncGenerator, Callable, Awaitable
from pytest import fixture
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from beanie import init_beanie
from httpx import ASGITransport, AsyncClient, Response

from src.schemas.users import UserCreate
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
async def register_fixture(
    ac: AsyncClient
) -> Callable[[UserCreate], Awaitable[Response]]:

    async def _register_response(user_data: UserCreate) -> Response:
        return await ac.post(
            "/auth/register",
            json=user_data.model_dump()
        )

    return _register_response


@fixture
async def login_response(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> Response:
    create_data = UserCreate(
        nick_name="test_nick",
        user_name="test_name",
        email="test@example.com",
        password="test_password"
    )

    await register_fixture(create_data)

    return await ac.post(
        "/auth/login",
        data={
            "username": create_data.user_name,
            "password": create_data.password
        }
    )


@fixture
async def chat_pair(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> dict:
    alice_data = UserCreate(
        nick_name="Alice",
        user_name="alice_chat",
        email="alice_chat@example.com",
        password="pass123"
    )
    bob_data = UserCreate(
        nick_name="Bob",
        user_name="bob_chat",
        email="bob_chat@example.com",
        password="pass123"
    )
    carol_data = UserCreate(
        nick_name="Carol",
        user_name="carol_chat",
        email="carol_chat@example.com",
        password="pass123"
    )

    for data in (alice_data, bob_data, carol_data):
        r = await register_fixture(data)
        assert r.status_code == 201

    async def _login(user_name: str) -> str:
        resp = await ac.post(
            "/auth/login",
            data={"username": user_name, "password": "pass123"}
        )
        assert resp.status_code == 200
        return resp.json()["access_token"]

    alice_token = await _login("alice_chat")
    bob_token = await _login("bob_chat")
    carol_token = await _login("carol_chat")

    alice = await User.find_one(User.user_name == "alice_chat")
    bob = await User.find_one(User.user_name == "bob_chat")
    carol = await User.find_one(User.user_name == "carol_chat")
    assert alice is not None
    assert bob is not None
    assert carol is not None

    chat_resp = await ac.post(
        "/chats/",
        json={
            "chat_type": "private",
            "users_ids": [str(alice.id), str(bob.id)],
            "title": "Alice and Bob",
            "description": "private chat"
        },
        headers={"Authorization": f"Bearer {alice_token}"}
    )
    assert chat_resp.status_code == 201
    chat = chat_resp.json()

    return {
        "chat": chat,
        "chat_id": chat["id"],
        "alice": alice,
        "bob": bob,
        "carol": carol,
        "alice_id": str(alice.id),
        "bob_id": str(bob.id),
        "carol_id": str(carol.id),
        "alice_token": alice_token,
        "bob_token": bob_token,
        "carol_token": carol_token,
    }