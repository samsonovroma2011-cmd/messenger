from collections.abc import Awaitable, Callable

from beanie import PydanticObjectId
from httpx import AsyncClient, Response

from src.models.users import User
from src.schemas.users import UserCreate, UserUpdate


async def test_get_user_by_id_success(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    create_data = UserCreate(
        nick_name="test_nick", user_name="test_name", email="test@example.com", password="pass123"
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
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "user" not in data


async def test_get_user_by_id_invalid_id(ac: AsyncClient) -> None:
    response = await ac.get("/users/fake_id")

    assert response.status_code == 422
    data = response.json()
    assert isinstance(data["detail"], list)
    assert len(data["detail"]) > 0
    assert "user_id" in data["detail"][0]["loc"]


async def test_get_users_list(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    users_register = set()

    for user in range(5):
        create_data = UserCreate(
            nick_name=f"nick_{user}",
            user_name=f"name_{user}",
            email=f"email_{user}@example.com",
            password="pass123",
        )
        register_response = await register_fixture(create_data)
        assert register_response.status_code == 201
        register_data = register_response.json()
        users_register.add(register_data["user_name"])

    response = await ac.get("/users/")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5

    users_response = set()
    for user in data:
        assert "id" in user
        assert "nick_name" in user
        assert "user_name" in user
        assert "email" in user
        assert "created_at" in user
        assert "password" not in user
        assert "hashed_password" not in user
        users_response.add(user["user_name"])

    assert users_register == users_response


async def test_get_users_filter_by_user_name(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="Bob", user_name="bob1234", email="bob@example.com", password="pass123"
        )
    )
    await register_fixture(
        UserCreate(
            nick_name="Mark", user_name="mark1234", email="mark@example.com", password="pass123"
        )
    )

    response = await ac.get("/users/", params={"user_name": "bob1234"})

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["user_name"] == "bob1234"
    assert data[0]["nick_name"] == "Bob"
    assert "password" not in data[0]
    assert "hashed_password" not in data[0]


async def test_get_users_filter_by_nick_name(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="alice_nick", user_name="name1", email="e1@example.com", password="pass123"
        )
    )
    await register_fixture(
        UserCreate(
            nick_name="bob_nick", user_name="name2", email="e2@example.com", password="pass123"
        )
    )

    response = await ac.get("/users/", params={"nick_name": "alice_nick"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["nick_name"] == "alice_nick"


async def test_get_users_filter_by_email(
    register_fixture: Callable[[UserCreate], Awaitable[Response]], ac: AsyncClient
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="Alice", user_name="alice_name", email="alice@example.com", password="pass123"
        )
    )
    await register_fixture(
        UserCreate(
            nick_name="Bob", user_name="bob_name", email="bob@example.com", password="pass123"
        )
    )

    response = await ac.get("/users/", params={"email": "alice@example.com"})

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["email"] == "alice@example.com"
    assert data[0]["nick_name"] == "Alice"
    assert data[0]["user_name"] == "alice_name"
    assert "password" not in data[0]
    assert "hashed_password" not in data[0]


async def test_get_users_empty_result(ac: AsyncClient) -> None:
    response = await ac.get("/users/", params={"user_name": "nonexistent"})

    assert response.status_code == 200
    assert response.json() == []


async def test_update_user_success(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test_nick",
            user_name="test_name",
            email="test@example.com",
            password="pass123",
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    response = await ac.patch(
        "/users/me",
        json=UserUpdate(nick_name="new_nick", email="new@example.com").model_dump(
            exclude_unset=True
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["nick_name"] == "new_nick"
    assert data["email"] == "new@example.com"
    assert data["user_name"] == "test_name"
    assert "hashed_password" not in data
    assert "password" not in data

    user_id = PydanticObjectId(data["id"])
    db_user = await User.find_one(User.id == user_id)
    assert db_user is not None
    assert db_user.nick_name == "new_nick"
    assert db_user.email == "new@example.com"
    assert db_user.user_name == "test_name"


async def test_update_user_partial(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    user_id = (await User.find_one(User.user_name == "test_name")).id
    db_user_before = await User.find_one(User.id == user_id)
    original_created_at = db_user_before.created_at

    response = await ac.patch(
        "/users/me",
        json=UserUpdate(nick_name="updated").model_dump(exclude_unset=True),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["nick_name"] == "updated"
    assert data["email"] == "test@example.com"
    assert data["user_name"] == "test_name"
    assert "hashed_password" not in data
    assert "password" not in data

    db_user = await User.find_one(User.id == user_id)
    assert db_user is not None
    assert db_user.nick_name == "updated"
    assert db_user.email == "test@example.com"
    assert db_user.user_name == "test_name"
    assert db_user.created_at == original_created_at

    password_login = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "pass123"}
    )
    assert password_login.status_code == 200
    assert "access_token" in password_login.json()


async def test_update_user_unauthorized(ac: AsyncClient) -> None:
    response = await ac.patch("/users/me", json=UserUpdate(nick_name="new").model_dump())
    assert response.status_code == 401
    data = response.json()
    assert "detail" in data
    assert isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "error" not in data


async def test_update_user_invalid_email(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    user_id = (await User.find_one(User.user_name == "test_name")).id
    db_user_before = await User.find_one(User.id == user_id)
    original_email = db_user_before.email
    original_nick_name = db_user_before.nick_name
    original_user_name = db_user_before.user_name
    original_created_at = db_user_before.created_at

    response = await ac.patch(
        "/users/me", json={"email": "invalid_email"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
    data = response.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("email" in str(err.get("loc", [])) for err in data["detail"])

    db_user_after = await User.find_one(User.id == user_id)
    assert db_user_after.email == original_email
    assert db_user_after.nick_name == original_nick_name
    assert db_user_after.user_name == original_user_name
    assert db_user_after.created_at == original_created_at

    invalid_email_count = await User.find(User.email == "invalid_email").count()
    assert invalid_email_count == 0


async def test_update_user_duplicate_user_name(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="alice", user_name="alice_name", email="alice@example.com", password="pass123"
        )
    )
    await register_fixture(
        UserCreate(
            nick_name="bob", user_name="bob_name", email="bob@example.com", password="pass123"
        )
    )

    login_resp = await ac.post(
        "/auth/login", data={"username": "alice_name", "password": "pass123"}
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    alice_before = await User.find_one(User.user_name == "alice_name")
    alice_created_at_before = alice_before.created_at

    bob_before = await User.find_one(User.user_name == "bob_name")
    bob_created_at_before = bob_before.created_at

    response = await ac.patch(
        "/users/me", json={"user_name": "bob_name"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 409
    data = response.json()
    assert data["error"] == "UserNameAlreadyTakenError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "user" not in data

    alice_db = await User.find_one(User.user_name == "alice_name")
    assert alice_db is not None
    assert alice_db.user_name == "alice_name"
    assert alice_db.email == "alice@example.com"
    assert alice_db.nick_name == "alice"
    assert alice_db.created_at == alice_created_at_before

    bob_db = await User.find_one(User.user_name == "bob_name")
    assert bob_db is not None
    assert bob_db.user_name == "bob_name"
    assert bob_db.email == "bob@example.com"
    assert bob_db.nick_name == "bob"
    assert bob_db.created_at == bob_created_at_before

    alice_count = await User.find(User.user_name == "alice_name").count()
    assert alice_count == 1

    bob_count = await User.find(User.user_name == "bob_name").count()
    assert bob_count == 1


async def test_update_user_user_name_max_length(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    user_id = (await User.find_one(User.user_name == "test_name")).id
    db_user_before = await User.find_one(User.id == user_id)
    original_user_name = db_user_before.user_name
    original_nick_name = db_user_before.nick_name
    original_email = db_user_before.email
    original_created_at = db_user_before.created_at

    response = await ac.patch(
        "/users/me", json={"user_name": "a" * 31}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
    data = response.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("user_name" in str(err.get("loc", [])) for err in data["detail"])

    db_user_after = await User.find_one(User.id == user_id)
    assert db_user_after.user_name == original_user_name
    assert db_user_after.nick_name == original_nick_name
    assert db_user_after.email == original_email
    assert db_user_after.created_at == original_created_at

    long_name_count = await User.find(User.user_name == "a" * 31).count()
    assert long_name_count == 0


async def test_update_user_change_login(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test", user_name="old_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "old_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    user_id = (await User.find_one(User.user_name == "old_name")).id
    db_user_before = await User.find_one(User.id == user_id)
    original_created_at = db_user_before.created_at

    response = await ac.patch(
        "/users/me", json={"user_name": "new_name"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["user_name"] == "new_name"

    db_user = await User.find_one(User.id == user_id)
    assert db_user is not None
    assert db_user.user_name == "new_name"
    assert db_user.nick_name == "test"
    assert db_user.email == "test@example.com"
    assert db_user.created_at == original_created_at

    old_login = await ac.post("/auth/login", data={"username": "old_name", "password": "pass123"})
    assert old_login.status_code == 404
    old_data = old_login.json()
    assert old_data["error"] == "UserNotFoundError"
    assert old_data["detail"] and isinstance(old_data["detail"], str)
    assert len(old_data["detail"]) > 0

    new_login = await ac.post("/auth/login", data={"username": "new_name", "password": "pass123"})
    assert new_login.status_code == 200
    new_token = new_login.json()["access_token"]
    assert new_token

    me_with_new_token = await ac.get("/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert me_with_new_token.status_code == 200
    assert me_with_new_token.json()["user_name"] == "new_name"

    me_with_old_token = await ac.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_with_old_token.status_code == 200
    assert me_with_old_token.json()["user_name"] == "new_name"

    patch_with_old_token = await ac.patch(
        "/users/me",
        json={"nick_name": "another_nick"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert patch_with_old_token.status_code == 200
    assert patch_with_old_token.json()["nick_name"] == "another_nick"

    db_user_after_old_token_patch = await User.find_one(User.id == user_id)
    assert db_user_after_old_token_patch is not None
    assert db_user_after_old_token_patch.nick_name == "another_nick"
    assert db_user_after_old_token_patch.user_name == "new_name"
    assert db_user_after_old_token_patch.email == "test@example.com"
    assert db_user_after_old_token_patch.created_at == original_created_at


async def test_update_user_change_password(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test",
            user_name="test_name",
            email="test@example.com",
            password="old_pass123",
        )
    )
    login_resp = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "old_pass123"}
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    response = await ac.patch(
        "/users/me", json={"password": "new_pass123"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert "hashed_password" not in response.json()
    assert "password" not in response.json()

    old_login = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "old_pass123"}
    )
    assert old_login.status_code == 401

    new_login = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "new_pass123"}
    )
    assert new_login.status_code == 200
    assert "access_token" in new_login.json()


async def test_update_user_password_too_short(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    response = await ac.patch(
        "/users/me", json={"password": "12345"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
    data = response.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("password" in str(err.get("loc", [])) for err in data["detail"])

    old_login = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert old_login.status_code == 200
    assert "access_token" in old_login.json()


async def test_delete_user_success(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    reg_resp = await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    user_id = reg_resp.json()["id"]

    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    response = await ac.delete("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 204

    db_user = await User.find_one(User.id == PydanticObjectId(user_id))
    assert db_user is None

    login_after_delete = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "pass123"}
    )
    assert login_after_delete.status_code == 404
    login_data = login_after_delete.json()
    assert login_data["error"] == "UserNotFoundError"
    assert login_data["detail"] and isinstance(login_data["detail"], str)
    assert len(login_data["detail"]) > 0


async def test_delete_user_unauthorized(ac: AsyncClient) -> None:
    response = await ac.delete("/users/me")
    assert response.status_code == 401
    data = response.json()
    assert "detail" in data
    assert isinstance(data["detail"], str)
    assert len(data["detail"]) > 0
    assert "error" not in data


async def test_delete_user_cannot_access_after(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    await ac.delete("/users/me", headers={"Authorization": f"Bearer {token}"})

    me_resp = await ac.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 404
    me_data = me_resp.json()
    assert me_data["error"] == "UserNotFoundError"
    assert me_data["detail"] and isinstance(me_data["detail"], str)
    assert len(me_data["detail"]) > 0


async def test_login_consistency_after_delete(
    ac: AsyncClient, register_fixture: Callable[[UserCreate], Awaitable[Response]]
) -> None:
    unknown_login = await ac.post(
        "/auth/login", data={"username": "nonexistent_user", "password": "pass123"}
    )
    assert unknown_login.status_code == 404
    unknown_data = unknown_login.json()
    assert unknown_data["error"] == "UserNotFoundError"
    assert unknown_data["detail"] and isinstance(unknown_data["detail"], str)
    assert len(unknown_data["detail"]) > 0

    await register_fixture(
        UserCreate(
            nick_name="test", user_name="test_name", email="test@example.com", password="pass123"
        )
    )
    login_resp = await ac.post("/auth/login", data={"username": "test_name", "password": "pass123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    await ac.delete("/users/me", headers={"Authorization": f"Bearer {token}"})

    deleted_login = await ac.post(
        "/auth/login", data={"username": "test_name", "password": "pass123"}
    )
    assert deleted_login.status_code == 404
    deleted_data = deleted_login.json()
    assert deleted_data["error"] == "UserNotFoundError"
    assert deleted_data["detail"] and isinstance(deleted_data["detail"], str)
    assert len(deleted_data["detail"]) > 0
