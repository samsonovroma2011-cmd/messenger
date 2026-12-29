import pytest
from httpx import AsyncClient
from beanie import PydanticObjectId
from src.models.messages import Message


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_send_message_success(ac: AsyncClient, chat_pair):
    r = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Hello, Bob!"},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 201
    data = r.json()
    assert data["text"] == "Hello, Bob!"
    assert data["sender_id"] == chat_pair["alice_id"]
    assert data["chat_id"] == chat_pair["chat_id"]
    assert "created_at" in data
    assert data["is_edited"] is False
    assert data["is_deleted"] is False

    msg = await Message.find_one(Message.id == PydanticObjectId(data["_id"]))
    assert msg is not None
    assert msg.text == "Hello, Bob!"


async def test_send_message_unauthorized(ac: AsyncClient, chat_pair):
    r = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Hello"}
    )
    assert r.status_code == 401
    data = r.json()
    assert "detail" in data
    assert isinstance(data["detail"], str)
    assert len(data["detail"]) > 0


async def test_send_message_as_outsider(ac: AsyncClient, chat_pair):
    r = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Hello from outsider"},
        headers=auth(chat_pair["carol_token"])
    )
    assert r.status_code == 403
    data = r.json()
    assert data["error"] == "UserNotInChatError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0


async def test_send_message_to_nonexistent_chat(ac: AsyncClient, chat_pair):
    r = await ac.post(
        "/chats/64b7f0c2a1b2c3d4e5f60718/messages",
        json={"text": "Hello"},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 404
    data = r.json()
    assert data["error"] == "ChatNotFoundError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0


async def test_send_message_empty_text(ac: AsyncClient, chat_pair):
    r = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": ""},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 422
    data = r.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("text" in str(err.get("loc", [])) for err in data["detail"])


async def test_send_message_text_too_long(ac: AsyncClient, chat_pair):
    r = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "a" * 2001},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 422
    data = r.json()
    assert data["detail"] and isinstance(data["detail"], list)
    assert any("text" in str(err.get("loc", [])) for err in data["detail"])


async def test_send_message_with_reply(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Original message"},
        headers=auth(chat_pair["alice_token"])
    )
    assert r1.status_code == 201
    original_msg_id = r1.json()["_id"]

    r2 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Reply", "reply_to_id": str(original_msg_id)},
        headers=auth(chat_pair["bob_token"])
    )
    assert r2.status_code == 201
    data = r2.json()
    assert data["text"] == "Reply"
    assert data["reply_to_id"] == original_msg_id
    assert data["sender_id"] == chat_pair["bob_id"]


async def test_get_messages_success(ac: AsyncClient, chat_pair):
    for i in range(3):
        await ac.post(
            f"/chats/{chat_pair['chat_id']}/messages",
            json={"text": f"Message {i}"},
            headers=auth(chat_pair["alice_token"])
        )

    r = await ac.get(
        f"/chats/{chat_pair['chat_id']}/messages",
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 3

    for i in range(len(data) - 1):
        assert data[i]["created_at"] >= data[i + 1]["created_at"]


async def test_get_messages_pagination(ac: AsyncClient, chat_pair):
    msg_ids = []
    for i in range(5):
        r = await ac.post(
            f"/chats/{chat_pair['chat_id']}/messages",
            json={"text": f"Message {i}"},
            headers=auth(chat_pair["alice_token"])
        )
        msg_ids.append(r.json()["_id"])

    r = await ac.get(
        f"/chats/{chat_pair['chat_id']}/messages",
        params={"limit": 2},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 2

    before = data[-1]["created_at"]
    r = await ac.get(
        f"/chats/{chat_pair['chat_id']}/messages",
        params={"limit": 2, "before": before},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 2


async def test_get_messages_unauthorized(ac: AsyncClient, chat_pair):
    r = await ac.get(f"/chats/{chat_pair['chat_id']}/messages")
    assert r.status_code == 401


async def test_get_messages_as_outsider(ac: AsyncClient, chat_pair):
    r = await ac.get(
        f"/chats/{chat_pair['chat_id']}/messages",
        headers=auth(chat_pair["carol_token"])
    )
    assert r.status_code == 403
    data = r.json()
    assert data["error"] == "UserNotInChatError"


async def test_edit_own_message(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Original"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.patch(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        json={"text": "Edited"},
        headers=auth(chat_pair["alice_token"])
    )
    assert r2.status_code == 200
    data = r2.json()
    assert data["text"] == "Edited"

    msg = await Message.find_one(Message.id == PydanticObjectId(msg_id))
    assert msg.text == "Edited"


async def test_edit_other_message(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Alice's message"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.patch(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        json={"text": "Hacked"},
        headers=auth(chat_pair["bob_token"])
    )
    assert r2.status_code == 403
    data = r2.json()
    assert data["error"] == "PermissionDeniedError"
    assert data["detail"] and isinstance(data["detail"], str)
    assert len(data["detail"]) > 0

    msg = await Message.find_one(Message.id == PydanticObjectId(msg_id))
    assert msg.text == "Alice's message"


async def test_edit_as_outsider(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Alice's message"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.patch(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        json={"text": "Hacked"},
        headers=auth(chat_pair["carol_token"])
    )
    assert r2.status_code == 403
    data = r2.json()
    assert data["error"] == "UserNotInChatError"


async def test_edit_nonexistent_message(ac: AsyncClient, chat_pair):
    r = await ac.patch(
        f"/chats/{chat_pair['chat_id']}/messages/64b7f0c2a1b2c3d4e5f60718",
        json={"text": "Edited"},
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 404
    data = r.json()
    assert data["error"] == "MessageNotFoundError"


async def test_edit_message_empty_text(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Original"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.patch(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        json={"text": ""},
        headers=auth(chat_pair["alice_token"])
    )
    assert r2.status_code == 422


async def test_delete_own_message(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "To be deleted"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.delete(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        headers=auth(chat_pair["alice_token"])
    )
    assert r2.status_code == 200

    msg = await Message.find_one(Message.id == PydanticObjectId(msg_id))
    assert msg is None


async def test_delete_other_message(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Alice's message"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.delete(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        headers=auth(chat_pair["bob_token"])
    )
    assert r2.status_code == 403
    data = r2.json()
    assert data["error"] == "UserNotAdminError"

    msg = await Message.find_one(Message.id == PydanticObjectId(msg_id))
    assert msg is not None
    assert msg.is_deleted is False


async def test_delete_as_outsider(ac: AsyncClient, chat_pair):
    r1 = await ac.post(
        f"/chats/{chat_pair['chat_id']}/messages",
        json={"text": "Alice's message"},
        headers=auth(chat_pair["alice_token"])
    )
    msg_id = r1.json()["_id"]

    r2 = await ac.delete(
        f"/chats/{chat_pair['chat_id']}/messages/{msg_id}",
        headers=auth(chat_pair["carol_token"])
    )
    assert r2.status_code == 403
    data = r2.json()
    assert data["error"] == "UserNotInChatError"


async def test_delete_nonexistent_message(ac: AsyncClient, chat_pair):
    r = await ac.delete(
        f"/chats/{chat_pair['chat_id']}/messages/64b7f0c2a1b2c3d4e5f60718",
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 404
    data = r.json()
    assert data["error"] == "MessageNotFoundError"


async def test_get_messages_empty_chat(ac: AsyncClient, chat_pair):
    r = await ac.get(
        f"/chats/{chat_pair['chat_id']}/messages",
        headers=auth(chat_pair["alice_token"])
    )
    assert r.status_code == 200
    assert r.json() == []