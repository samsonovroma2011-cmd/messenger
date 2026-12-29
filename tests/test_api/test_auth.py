from collections.abc import Awaitable, Callable

from httpx import AsyncClient, Response

from src.models.users import User
from src.schemas.users import UserCreate


async def test_register_success(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    create_data = UserCreate(
        nick_name="test_nick", user_name="test_name", email="test@example.com", password="pass123"
    )

    response = await register_fixture(create_data)

    assert response.status_code == 201
    data = response.json()
    assert data["nick_name"] == "test_nick"
    assert data["user_name"] == "test_name"
    assert data["email"] == "test@example.com"
    assert "id" in data
    assert "created_at" in data
    assert "password" not in data
    assert "hashed_password" not in data

    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


async def test_register_duplicate_user_name(ac: AsyncClient) -> None:
    response_first = await ac.post(
        "/auth/register",
        json={
            "nick_name": "alice",
            "user_name": "alice_name",
            "email": "alice1@example.com",
            "password": "pass123",
        },
    )
    assert response_first.status_code == 201

    first_user_before = await User.find_one(User.email == "alice1@example.com")
    assert first_user_before is not None
    first_created_at = first_user_before.created_at

    response_second = await ac.post(
        "/auth/register",
        json={
            "nick_name": "alice2",
            "user_name": "alice_name",
            "email": "alice2@example.com",
            "password": "pass123",
        },
    )

    assert response_second.status_code == 409
    data = response_second.json()
    assert data["error"] == "UserNameAlreadyTakenError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "user" not in data

    user = await User.find_one(User.email == "alice2@example.com")
    assert user is None

    first_user_after = await User.find_one(User.email == "alice1@example.com")
    assert first_user_after is not None
    assert first_user_after.created_at == first_created_at


async def test_register_duplicate_email(ac: AsyncClient) -> None:
    response_first = await ac.post(
        "/auth/register",
        json={
            "nick_name": "alice",
            "user_name": "alice_name1",
            "email": "alice@example.com",
            "password": "pass123",
        },
    )
    assert response_first.status_code == 201

    first_user_before = await User.find_one(User.email == "alice@example.com")
    assert first_user_before is not None
    first_created_at = first_user_before.created_at

    response_second = await ac.post(
        "/auth/register",
        json={
            "nick_name": "alice2",
            "user_name": "alice_name2",
            "email": "alice@example.com",
            "password": "pass123",
        },
    )

    assert response_second.status_code == 409
    data = response_second.json()
    assert data["error"] == "EmailAlreadyTakenError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "user" not in data

    user = await User.find_one(User.user_name == "alice_name2")
    assert user is None

    first_user_after = await User.find_one(User.email == "alice@example.com")
    assert first_user_after is not None
    assert first_user_after.created_at == first_created_at


async def test_register_password_too_short(ac: AsyncClient) -> None:
    response = await ac.post(
        "/auth/register",
        json={
            "nick_name": "test",
            "user_name": "test_name",
            "email": "test@example.com",
            "password": "12345",
        },
    )

    assert response.status_code == 422
    data = response.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("password" in str(err.get("loc", [])) for err in data["detail"])

    user = await User.find_one(User.user_name == "test_name")
    assert user is None


async def test_register_invalid_email(ac: AsyncClient) -> None:
    response = await ac.post(
        "/auth/register",
        json={
            "nick_name": "test",
            "user_name": "test_name",
            "email": "invalid",
            "password": "pass123",
        },
    )

    assert response.status_code == 422
    data = response.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("email" in str(err.get("loc", [])) for err in data["detail"])


async def test_login_success(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    create_data = UserCreate(
        nick_name="test_nick", user_name="test_name", email="test@example.com", password="pass123"
    )
    register_resp = await register_fixture(create_data)
    register_data = register_resp.json()

    response = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert "user" in data
    assert data["user"]["id"] == register_data["id"]
    assert data["user"]["nick_name"] == "test_nick"
    assert data["user"]["user_name"] == "test_name"
    assert data["user"]["email"] == "test@example.com"
    assert data["user"]["created_at"]
    assert "password" not in data["user"]
    assert "hashed_password" not in data["user"]


async def test_login_wrong_password(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    create_data = UserCreate(
        nick_name="test_nick", user_name="test_name", email="test@example.com", password="pass123"
    )
    await register_fixture(create_data)

    response = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "wrong_pass123"}
    )

    assert response.status_code == 401
    data = response.json()
    assert data["error"] == "IncorrectPasswordError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0


async def test_login_unknown_user(ac: AsyncClient) -> None:
    response = await ac.post(
        "/auth/login", data={"username": "nonexistent_user", "password": "pass123"}
    )

    assert response.status_code == 404
    data = response.json()
    assert data["error"] == "UserNotFoundError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0


async def test_me_success(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    create_data = UserCreate(
        nick_name="test_nick", user_name="test_name", email="test@example.com", password="pass123"
    )
    await register_fixture(create_data)

    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    token = login_resp.json()["access_token"]

    response = await ac.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()
    assert data["user_name"] == "test_name"
    assert data["email"] == "test@example.com"
    assert "password" not in data
    assert "hashed_password" not in data


async def test_me_unauthorized(ac: AsyncClient) -> None:
    response = await ac.get("/auth/me")

    assert response.status_code == 401
    data = response.json()
    assert "detail" in data
    assert isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "error" not in data
