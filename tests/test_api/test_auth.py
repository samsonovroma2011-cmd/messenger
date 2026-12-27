from httpx import Response, AsyncClient
from typing import Callable, Awaitable
from pymongo.asynchronous.database import AsyncDatabase
from src.schemas.users import UserCreate
from src.models.users import User

async def test_register_success(register_fixture: Callable[[UserCreate], Awaitable[Response]]) -> None:
    create_data = UserCreate(
            nick_name="test_nick",
            user_name="test_name",
            email="test@example.com",
            password="test_password"
    )
    register_response = await register_fixture(create_data)
    
    assert register_response.status_code == 201
    data = register_response.json()
    assert data["user_name"] == "test_name"
    assert "id" in data
    assert "created_at" in data
    assert "password" not in data
    assert "hashed_password" not in data

    register_user = await User.find_one(User.user_name == "test_name")
    assert register_user is not None
    assert register_user.hashed_password is not None
    assert register_user.hashed_password.startswith("$argon2id$")
    assert register_user.created_at is not None
    assert register_user.nick_name == "test_nick"
    assert register_user.email == "test@example.com"

async def test_register_duplicate(ac: AsyncClient, db: AsyncDatabase) -> None:
    response_first = await ac.post(
        "/auth/register",
        json={
            "nick_name": "test_nick",
            "user_name": "test_name",
            "email": "test@example.com",
            "password": "test_password"
        }
    )
    assert response_first.status_code == 201

    response_second = await ac.post(
        "/auth/register",
        json={
            "nick_name": "test_nick",
            "user_name": "test_name",
            "email": "test@example.com",
            "password": "test_password"
        }
    )
    assert response_second.status_code == 409
    data = response_second.json()
    assert data["error"] == "UserAlreadyExistsError"
    assert "detail" in data
    assert data["detail"] and isinstance(data["detail"], str)

    count = await User.find(User.user_name == "test_name").count()
    assert count == 1

async def test_login_success(login_response: Response) -> None:
    assert login_response.status_code == 200

    data = login_response.json()
    assert isinstance(data["access_token"], str) and data["access_token"]
    assert "id" in data["user"]
    assert data["user"]["nick_name"] == "test_nick"
    assert data["user"]["user_name"] == "test_name"
    assert data["user"]["email"] == "test@example.com"
    assert isinstance(data["user"]["created_at"], str) and data["user"]["created_at"]
    assert "password" not in data["user"]
    assert "hashed_password" not in data["user"]
    assert data["token_type"] == "bearer"

async def test_login_wrong_password(register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient) -> None:
    create_data = UserCreate(
            nick_name="test_nick",
            user_name="test_name",
            email="test@example.com",
            password="test_password"
    )
    register_response = await register_fixture(create_data)
    
    assert register_response.status_code == 201

    login_response = await ac.post(
        "/auth/login",
        data={
            "username": "test_name",
            "password": "wrong_password"
        }
    )

    assert login_response.status_code == 401
    data = login_response.json()
    assert data["error"] == "IncorrectPasswordError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert "access_token" not in data
    assert "user" not in data

async def test_login_unknown_user(ac: AsyncClient) -> None:
    login_response = await ac.post(
            "/auth/login",
            data={
                "username": "unknown_name",
                "password": "unknown_password"
            }
        )
    assert login_response.status_code == 404
    data = login_response.json()
    assert data["error"] == "UserNotFoundError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert "access_token" not in data
    assert "user" not in data

async def test_me_success(login_response: Response, ac: AsyncClient) -> None:
    assert login_response.status_code == 200
    login_data = login_response.json()

    me_response = await ac.get(
        "/auth/me",
        headers={"Authorization": f"{login_data["token_type"]} {login_data["access_token"]}"}
    )

    assert me_response.status_code == 200
    me_data = me_response.json()
    assert me_data["id"]
    assert me_data["id"] == login_data["user"]["id"]
    assert me_data["nick_name"] == login_data["user"]["nick_name"]
    assert me_data["user_name"] == login_data["user"]["user_name"]
    assert me_data["email"] == login_data["user"]["email"]
    assert me_data["created_at"] == login_data["user"]["created_at"]
    assert "password" not in me_data
    assert "hashed_password" not in me_data

async def test_me_unauthorized(ac: AsyncClient) -> None:
    response = await ac.get("/auth/me")

    assert response.status_code == 401
    data = response.json()
    assert data["detail"]
    assert "error" not in data
    assert "access_token" not in data
    assert "user" not in data