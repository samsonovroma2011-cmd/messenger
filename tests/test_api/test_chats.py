import pytest
from httpx import AsyncClient
from src.models.chats import Chat


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def group(ac: AsyncClient, chat_pair) -> dict:
    r = await ac.post("/chats/", json={
        "chat_type": "group",
        "users_ids": [chat_pair["alice_id"], chat_pair["bob_id"]],
        "title": "Group", "description": "group chat",
    }, headers=auth(chat_pair["alice_token"]))
    assert r.status_code == 201
    return {**chat_pair, "gid": r.json()["id"]}


async def test_create_chat_unauthorized(ac: AsyncClient, chat_pair):
    r = await ac.post("/chats/", json={
        "chat_type": "private",
        "users_ids": [chat_pair["alice_id"], chat_pair["carol_id"]],
        "title": "x", "description": "x"})
    assert r.status_code == 401


async def test_create_chat_invalid_type(ac: AsyncClient, chat_pair):
    r = await ac.post("/chats/", json={
        "chat_type": "nope",
        "users_ids": [chat_pair["alice_id"], chat_pair["bob_id"]],
        "title": "x", "description": "x"},
        headers=auth(chat_pair["alice_token"]))
    assert r.status_code == 422


async def test_create_chat_unknown_user(ac: AsyncClient, chat_pair):
    r = await ac.post("/chats/", json={
        "chat_type": "private",
        "users_ids": [chat_pair["alice_id"], "64b7f0c2a1b2c3d4e5f60718"],
        "title": "x", "description": "x"},
        headers=auth(chat_pair["alice_token"]))
    assert r.status_code in (400, 404)


async def test_create_chat_saved_in_db(chat_pair):
    assert await Chat.count() == 1


async def test_list_chats_only_own(ac: AsyncClient, chat_pair):
    r = await ac.get("/chats/", headers=auth(chat_pair["alice_token"]))
    assert r.status_code == 200 and len(r.json()) == 1
    r = await ac.get("/chats/", headers=auth(chat_pair["carol_token"]))
    assert r.json() == []


async def test_get_chat_member_ok(ac: AsyncClient, chat_pair):
    r = await ac.get(f"/chats/{chat_pair['chat_id']}",
                     headers=auth(chat_pair["bob_token"]))
    assert r.status_code == 200
    assert r.json()["id"] == chat_pair["chat_id"]


async def test_get_chat_outsider_forbidden(ac: AsyncClient, chat_pair):
    r = await ac.get(f"/chats/{chat_pair['chat_id']}",
                     headers=auth(chat_pair["carol_token"]))
    assert r.status_code in (403, 404)


async def test_get_chat_not_found(ac: AsyncClient, chat_pair):
    r = await ac.get("/chats/64b7f0c2a1b2c3d4e5f60718",
                     headers=auth(chat_pair["alice_token"]))
    assert r.status_code == 404


async def test_get_chat_invalid_id(ac: AsyncClient, chat_pair):
    r = await ac.get("/chats/not-an-id", headers=auth(chat_pair["alice_token"]))
    assert r.status_code == 422


async def test_update_chat_by_owner(ac: AsyncClient, group):
    r = await ac.patch(f"/chats/{group['gid']}", json={"title": "New"},
                       headers=auth(group["alice_token"]))
    assert r.status_code == 200
    assert r.json()["title"] == "New"


async def test_update_chat_by_regular_member_forbidden(ac: AsyncClient, group):
    r = await ac.patch(f"/chats/{group['gid']}", json={"title": "Hack"},
                       headers=auth(group["bob_token"]))
    assert r.status_code == 403


async def test_delete_chat_by_owner(ac: AsyncClient, group):
    r = await ac.delete(f"/chats/{group['gid']}", headers=auth(group["alice_token"]))
    assert r.status_code == 204
    r = await ac.get(f"/chats/{group['gid']}", headers=auth(group["alice_token"]))
    assert r.status_code == 404


async def test_delete_chat_by_member_forbidden(ac: AsyncClient, group):
    r = await ac.delete(f"/chats/{group['gid']}", headers=auth(group["bob_token"]))
    assert r.status_code == 403


async def test_add_member(ac: AsyncClient, group):
    r = await ac.post(f"/chats/{group['gid']}/members",
                      json={"new_user_id": group["carol_id"]},
                      headers=auth(group["alice_token"]))
    assert r.status_code == 200
    assert group["carol_id"] in r.json()["users_ids"]


async def test_add_member_already_in_chat(ac: AsyncClient, group):
    r = await ac.post(f"/chats/{group['gid']}/members",
                      json={"new_user_id": group["bob_id"]},
                      headers=auth(group["alice_token"]))
    assert r.status_code in (400, 409)


async def test_add_member_by_regular_member_forbidden(ac: AsyncClient, group):
    r = await ac.post(f"/chats/{group['gid']}/members",
                      json={"new_user_id": group["carol_id"]},
                      headers=auth(group["bob_token"]))
    assert r.status_code == 403


async def test_add_member_to_private_chat(ac: AsyncClient, chat_pair):
    r = await ac.post(f"/chats/{chat_pair['chat_id']}/members",
                      json={"new_user_id": chat_pair["carol_id"]},
                      headers=auth(chat_pair["alice_token"]))
    assert r.status_code in (400, 403)


async def test_remove_member(ac: AsyncClient, group):
    r = await ac.delete(f"/chats/{group['gid']}/members/{group['bob_id']}",
                        headers=auth(group["alice_token"]))
    assert r.status_code == 200
    assert group["bob_id"] not in r.json()["users_ids"]


async def test_remove_member_by_regular_member_forbidden(ac: AsyncClient, group):
    r = await ac.delete(f"/chats/{group['gid']}/members/{group['alice_id']}",
                        headers=auth(group["bob_token"]))
    assert r.status_code == 403


async def test_leave_chat(ac: AsyncClient, group):
    r = await ac.delete(f"/chats/{group['gid']}/leave", headers=auth(group["bob_token"]))
    assert r.status_code == 204
    r = await ac.get(f"/chats/{group['gid']}", headers=auth(group["bob_token"]))
    assert r.status_code in (403, 404)


async def test_leave_chat_outsider(ac: AsyncClient, group):
    r = await ac.delete(f"/chats/{group['gid']}/leave", headers=auth(group["carol_token"]))
    assert r.status_code in (403, 404)


async def test_promote_and_demote_admin(ac: AsyncClient, group):
    r = await ac.post(f"/chats/{group['gid']}/admins",
                      json={"target_user_id": group["bob_id"]},
                      headers=auth(group["alice_token"]))
    assert r.status_code == 200
    assert group["bob_id"] in r.json()["admin_ids"]

    r = await ac.delete(f"/chats/{group['gid']}/admins/{group['bob_id']}",
                        headers=auth(group["alice_token"]))
    assert r.status_code == 200
    assert group["bob_id"] not in r.json()["admin_ids"]


async def test_promote_by_regular_member_forbidden(ac: AsyncClient, group):
    r = await ac.post(f"/chats/{group['gid']}/admins",
                      json={"target_user_id": group["bob_id"]},
                      headers=auth(group["bob_token"]))
    assert r.status_code == 403


async def test_promote_non_member(ac: AsyncClient, group):
    r = await ac.post(f"/chats/{group['gid']}/admins",
                      json={"target_user_id": group["carol_id"]},
                      headers=auth(group["alice_token"]))
    assert r.status_code == 403
    data = r.json()
    assert data["error"] == "UserNotInChatError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0


async def test_transfer_ownership(ac: AsyncClient, group):
    r = await ac.patch(f"/chats/{group['gid']}/owner",
                       json={"new_owner_id": group["bob_id"]},
                       headers=auth(group["alice_token"]))
    assert r.status_code == 200
    assert r.json()["owner_id"] == group["bob_id"]


async def test_transfer_ownership_by_non_owner_forbidden(ac: AsyncClient, group):
    r = await ac.patch(f"/chats/{group['gid']}/owner",
                       json={"new_owner_id": group["bob_id"]},
                       headers=auth(group["bob_token"]))
    assert r.status_code == 403


async def test_transfer_ownership_to_non_member(ac: AsyncClient, group):
    r = await ac.patch(f"/chats/{group['gid']}/owner",
                       json={"new_owner_id": group["carol_id"]},
                       headers=auth(group["alice_token"]))
    assert r.status_code == 403
    data = r.json()
    assert data["error"] == "UserNotInChatError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0