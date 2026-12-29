import json
from typing import Generator

import pytest
from beanie import PydanticObjectId
from httpx import Response
from pymongo import MongoClient
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.config import settings
from src.main import app
from src.security import security


@pytest.fixture
def ws_client() -> Generator[TestClient, None, None]:
    with MongoClient(settings.MONGO_URL) as mongo:
        mongo.drop_database(settings.MONGO_NAME)
    with TestClient(app) as client:
        yield client


def _register_and_login(ws_client: TestClient, user_name: str, email: str) -> tuple[str, str]:
    reg: Response = ws_client.post(
        "/auth/register",
        json={
            "nick_name": user_name,
            "user_name": user_name,
            "email": email,
            "password": "pass123",
        },
    )
    assert reg.status_code == 201
    reg_body: dict[str, object] = reg.json()
    user_id_raw: object = reg_body["id"]
    assert isinstance(user_id_raw, str)
    user_id: str = user_id_raw

    login: Response = ws_client.post(
        "/auth/login",
        data={"username": user_name, "password": "pass123"},
    )
    assert login.status_code == 200
    login_body: dict[str, object] = login.json()
    token_raw: object = login_body["access_token"]
    assert isinstance(token_raw, str)
    token: str = token_raw

    return user_id, token


def _create_chat(
    ws_client: TestClient,
    owner_token: str,
    member_ids: list[str],
    chat_type: str = "group",
) -> str:
    resp: Response = ws_client.post(
        "/chats/",
        json={
            "chat_type": chat_type,
            "users_ids": member_ids,
            "title": "WS Test",
            "description": "for ws tests",
        },
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert resp.status_code == 201
    body: dict[str, object] = resp.json()
    chat_id_raw: object = body["id"]
    assert isinstance(chat_id_raw, str)
    return chat_id_raw


@pytest.fixture
def ws_setup(ws_client: TestClient) -> dict[str, str]:
    alice_id, alice_token = _register_and_login(ws_client, "ws_alice", "ws_alice@example.com")
    bob_id, bob_token = _register_and_login(ws_client, "ws_bob", "ws_bob@example.com")
    carol_id, carol_token = _register_and_login(ws_client, "ws_carol", "ws_carol@example.com")
    chat_id = _create_chat(ws_client, alice_token, [alice_id, bob_id], chat_type="group")
    return {
        "alice_token": alice_token,
        "bob_token": bob_token,
        "carol_token": carol_token,
        "alice_id": alice_id,
        "bob_id": bob_id,
        "carol_id": carol_id,
        "chat_id": chat_id,
    }


def test_ws_missing_token(ws_client: TestClient, ws_setup: dict[str, str]) -> None:
    with pytest.raises(WebSocketDisconnect):
        with ws_client.websocket_connect(f"/chats/{ws_setup['chat_id']}/ws"):
            pass


def test_ws_invalid_token(ws_client: TestClient, ws_setup: dict[str, str]) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token=not-a-valid-token"
    ) as ws:
        msg: dict[str, object] = ws.receive_json()
        assert "error" in msg


def test_ws_token_without_sub(ws_client: TestClient, ws_setup: dict[str, str]) -> None:
    bad_token: str = security.create_token(data={"foo": "bar"})
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={bad_token}"
    ) as ws:
        msg: dict[str, object] = ws.receive_json()
        assert "error" in msg


def test_ws_valid_member_sends_message(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['alice_token']}"
    ) as ws_a:
        with ws_client.websocket_connect(
            f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['bob_token']}"
        ) as ws_b:
            ws_a.send_json({"text": "hello via ws"})
            received: dict[str, object] = ws_b.receive_json()
            assert "hello via ws" in json.dumps(received)


def test_ws_multiple_messages_in_sequence(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['alice_token']}"
    ) as ws_a:
        with ws_client.websocket_connect(
            f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['bob_token']}"
        ) as ws_b:
            ws_a.send_json({"text": "first"})
            ws_a.send_json({"text": "second"})
            recv1: dict[str, object] = ws_b.receive_json()
            recv2: dict[str, object] = ws_b.receive_json()
            assert "first" in json.dumps(recv1)
            assert "second" in json.dumps(recv2)


def test_ws_outsider_rejected(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['carol_token']}"
    ) as ws_carol:
        received: dict[str, object] = ws_carol.receive_json()
        assert "error" in received
        assert received["error"]


def test_ws_nonexistent_chat_rejected(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    fake_chat_id: str = str(PydanticObjectId())
    with ws_client.websocket_connect(
        f"/chats/{fake_chat_id}/ws?token={ws_setup['alice_token']}"
    ) as ws:
        received: dict[str, object] = ws.receive_json()
        assert "error" in received
        assert received["error"]


def test_ws_private_chat_two_members(ws_client: TestClient) -> None:
    alice_id, alice_token = _register_and_login(
        ws_client, "ws_p_alice", "ws_p_alice@example.com"
    )
    bob_id, bob_token = _register_and_login(
        ws_client, "ws_p_bob", "ws_p_bob@example.com"
    )
    chat_id = _create_chat(ws_client, alice_token, [alice_id, bob_id], chat_type="private")
    with ws_client.websocket_connect(
        f"/chats/{chat_id}/ws?token={alice_token}"
    ) as ws_a:
        with ws_client.websocket_connect(
            f"/chats/{chat_id}/ws?token={bob_token}"
        ) as ws_b:
            ws_a.send_json({"text": "private hello"})
            received: dict[str, object] = ws_b.receive_json()
            assert "private hello" in json.dumps(received)


def test_ws_empty_text_returns_error(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['alice_token']}"
    ) as ws:
        ws.send_json({"text": ""})
        received: dict[str, object] = ws.receive_json()
        assert "error" in received


def test_ws_text_too_long_returns_error(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['alice_token']}"
    ) as ws:
        ws.send_json({"text": "a" * 2001})
        received: dict[str, object] = ws.receive_json()
        assert "error" in received


def test_ws_reply_to_message(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['alice_token']}"
    ) as ws_a:
        with ws_client.websocket_connect(
            f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['bob_token']}"
        ) as ws_b:
            ws_a.send_json({"text": "root message"})
            root: dict[str, object] = ws_b.receive_json()
            ws_a.receive_json()

            root_id_raw: object = root.get("id") or root.get("_id")
            assert isinstance(root_id_raw, str)
            root_id: str = root_id_raw

            ws_b.send_json({"text": "reply", "reply_to_id": root_id})
            reply: dict[str, object] = ws_a.receive_json()
            assert "reply" in json.dumps(reply)


def test_ws_message_saved_in_db(
    ws_client: TestClient, ws_setup: dict[str, str]
) -> None:
    with ws_client.websocket_connect(
        f"/chats/{ws_setup['chat_id']}/ws?token={ws_setup['alice_token']}"
    ) as ws_a:
        ws_a.send_json({"text": "persist me"})
        ws_a.receive_json()
        response: Response = ws_client.get(
            f"/chats/{ws_setup['chat_id']}/messages",
            headers={"Authorization": f"Bearer {ws_setup['alice_token']}"},
        )
        assert response.status_code == 200
        data: list[dict[str, object]] = response.json()
        texts: list[object] = [m.get("text") for m in data]
        assert "persist me" in texts