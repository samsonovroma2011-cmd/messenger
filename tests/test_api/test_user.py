from httpx import AsyncClient, Response
from typing import Callable, Awaitable
from beanie import PydanticObjectId
from src.schemas.users import UserCreate, UserUpdate

async def test_get_user_by_id_success(
    register_fixture: Callable[[UserCreate], Awaitable[Response]],
    ac: AsyncClient
) -> None:
    create_data = UserCreate(
        nick_name="test_nick",
        user_name="test_name",
        email="test@example.com",
        password="test_password"
    )
    register_response = await register_fixture(create_data)
    assert register_response.status_code == 201
    register_data = register_response.json()

    response = await ac.get(f"/users/{register_data['id']}")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == register_data["id"]
    assert data["nick_name"] == register_data["nick_name"]
    assert data["user_name"] == register_data["user_name"]
    assert data["email"] == register_data["email"]
    assert "hashed_password" not in data
    assert "password" not in data

async def test_get_user_by_id_not_found(ac: AsyncClient) -> None:
    fake_id = PydanticObjectId()
    response = await ac.get(f"/users/{fake_id}")

    assert response.status_code == 404
    data = response.json()
    assert data["error"] == "UserNotFoundError"

async def test_get_user_by_id_invalid_id(ac: AsyncClient) -> None:
    response = await ac.get("/users/fake_id")

    assert response.status_code == 422
    data = response.json()
    assert data["detail"][0]["type"] == "value_error"

async def test_get_users_list(
    register_fixture: Callable[[UserCreate], Awaitable[Response]],
    ac: AsyncClient
) -> None:
    for user in range(5):
        await register_fixture(UserCreate(
            nick_name=f"nick_{user}",
            user_name=f"name_{user}",
            email=f"email_{user}@example.com",
            password="test_password"
        ))

    response = await ac.get("/users/")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5
    assert "password" not in data[0]

async def test_get_users_filter_by_user_name(
    register_fixture: Callable[[UserCreate], Awaitable[Response]],
    ac: AsyncClient
) -> None:
    await register_fixture(UserCreate(
        nick_name="Bob", user_name="bob1234", email="bob@example.com", password="pass"
    ))
    await register_fixture(UserCreate(
        nick_name="Mark", user_name="mark1234", email="mark@example.com", password="pass"
    ))

    response = await ac.get("/users/", params={"user_name": "bob1234"})

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["user_name"] == "bob1234"

async def test_get_users_filter_by_nick_name(
    register_fixture: Callable[[UserCreate], Awaitable[Response]],
    ac: AsyncClient
) -> None:
    await register_fixture(UserCreate(
        nick_name="alice_nick", user_name="name1", email="e1@example.com", password="pass"
    ))
    await register_fixture(UserCreate(
        nick_name="bob_nick", user_name="name2", email="e2@example.com", password="pass"
    ))

    response = await ac.get("/users/", params={"nick_name": "alice_nick"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["nick_name"] == "alice_nick"

async def test_get_users_empty_result(ac: AsyncClient) -> None:
    response = await ac.get("/users/", params={"user_name": "nonexistent"})

    assert response.status_code == 200
    assert response.json() == []

async def test_update_user_success(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(UserCreate(
        nick_name="old_nick", user_name="old_name", email="old@example.com", password="pass"
    ))
    login_resp = await ac.post("/auth/login", data={"username": "old_name", "password": "pass"})
    token = login_resp.json()["access_token"]

    response = await ac.patch(
        "/users/me",
        json=UserUpdate(nick_name="new_nick", email="new@example.com").model_dump(exclude_unset=True),
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["nick_name"] == "new_nick"
    assert data["email"] == "new@example.com"
    assert data["user_name"] == "old_name"

async def test_update_user_partial(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(UserCreate(
        nick_name="test", user_name="test_name", email="test@example.com", password="pass"
    ))
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass"})
    token = login_resp.json()["access_token"]

    response = await ac.patch(
        "/users/me",
        json=UserUpdate(nick_name="updated").model_dump(exclude_unset=True),
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["nick_name"] == "updated"
    assert response.json()["email"] == "test@example.com"

async def test_update_user_unauthorized(ac: AsyncClient) -> None:
    response = await ac.patch("/users/me", json=UserUpdate(nick_name="new").model_dump())
    assert response.status_code == 401

async def test_update_user_invalid_data(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(UserCreate(
        nick_name="test", user_name="test_name", email="test@example.com", password="pass"
    ))
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass"})
    token = login_resp.json()["access_token"]

    response = await ac.patch(
        "/users/me",
        json={"email": "invalid_email"},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
    data = response.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("email" in str(err.get("loc", [])) for err in data["detail"])

async def test_delete_user_success(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    reg_resp = await register_fixture(UserCreate(
        nick_name="test", user_name="test_name", email="test@example.com", password="pass"
    ))
    user_id = reg_resp.json()["id"]

    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass"})
    token = login_resp.json()["access_token"]

    response = await ac.delete("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 204

    get_resp = await ac.get(f"/users/{user_id}")
    assert get_resp.status_code == 404

async def test_delete_user_unauthorized(ac: AsyncClient) -> None:
    response = await ac.delete("/users/me")
    assert response.status_code == 401

async def test_delete_user_cannot_access_after(
    ac: AsyncClient,
    register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(UserCreate(
        nick_name="test", user_name="test_name", email="test@example.com", password="pass"
    ))
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass"})
    token = login_resp.json()["access_token"]

    await ac.delete("/users/me", headers={"Authorization": f"Bearer {token}"})

    me_resp = await ac.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code in [401, 404]