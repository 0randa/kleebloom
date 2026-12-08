"""Telephone room endpoints, using the existing account authentication."""

from uuid import UUID

import pytest

import queries.telephone


@pytest.fixture
async def room(client, auth):
    response = await client.post("/rooms", headers=auth)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
async def guests(client):
    headers = []
    for number in range(4):
        response = await client.post(
            "/auth/signup",
            json={"username": f"telephone{number}", "password": "password123"},
        )
        assert response.status_code == 201
        headers.append({"Authorization": f"Bearer {response.json()['token']}"})
    return headers


async def test_creating_a_room_requires_login(client):
    response = await client.post("/rooms")
    assert response.status_code == 401


async def test_joining_a_room_requires_login(client):
    response = await client.post("/rooms/KQ7P/join")
    assert response.status_code == 401


async def test_create_room_seats_the_logged_in_creator(client, auth, room, conn):
    creator = (await client.get("/users/me", headers=auth)).json()
    assert set(room) == {"id", "code", "host_id", "round"}
    assert room["host_id"] == creator["id"]
    assert room["round"] == 0
    assert len(room["code"]) == 4
    players = await queries.telephone.list_players(conn, UUID(room["id"]))
    assert players == [
        {"user_id": UUID(creator["id"]), "username": creator["username"], "seat": 0}
    ]


async def test_join_takes_the_next_seat_and_keeps_waiting(client, room, guests, conn):
    response = await client.post(f"/rooms/{room['code']}/join", headers=guests[0])
    assert response.status_code == 200
    assert response.json() == room
    players = await queries.telephone.list_players(conn, UUID(room["id"]))
    assert [(player["username"], player["seat"]) for player in players] == [
        ("tester", 0),
        ("telephone0", 1),
    ]


async def test_the_fourth_player_starts_round_one(client, room, guests, conn):
    rounds = []
    for headers in guests[:3]:
        response = await client.post(f"/rooms/{room['code']}/join", headers=headers)
        assert response.status_code == 200
        rounds.append(response.json()["round"])

    assert rounds == [0, 0, 1]
    saved_room = await queries.telephone.get_room(conn, room["code"])
    assert saved_room["round"] == 1
    players = await queries.telephone.list_players(conn, UUID(room["id"]))
    assert [(player["username"], player["seat"]) for player in players] == [
        ("tester", 0),
        ("telephone0", 1),
        ("telephone1", 2),
        ("telephone2", 3),
    ]


async def test_a_fifth_join_returns_409_without_adding_a_player(client, room, guests, conn):
    for headers in guests[:3]:
        response = await client.post(f"/rooms/{room['code']}/join", headers=headers)
        assert response.status_code == 200

    response = await client.post(f"/rooms/{room['code']}/join", headers=guests[3])
    assert response.status_code == 409
    players = await queries.telephone.list_players(conn, UUID(room["id"]))
    assert len(players) == 4
    assert "telephone3" not in [player["username"] for player in players]
    saved_room = await queries.telephone.get_room(conn, room["code"])
    assert saved_room["round"] == 1


async def test_joining_a_missing_room_returns_404(client, auth):
    response = await client.post("/rooms/NONE/join", headers=auth)
    assert response.status_code == 404
