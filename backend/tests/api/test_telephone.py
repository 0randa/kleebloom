"""Telephone room endpoints, using the existing account authentication."""

import asyncio
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from main import app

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


@pytest.fixture
async def active_room(client, room, guests):
    for headers in guests[:3]:
        response = await client.post(f"/rooms/{room['code']}/join", headers=headers)
        assert response.status_code == 200
    return room


async def test_a_seated_player_can_join_again_after_a_refresh(client, guests, active_room, conn):
    response = await client.post(f"/rooms/{active_room['code']}/join", headers=guests[0])
    assert response.status_code == 200
    assert response.json()["round"] == 1
    players = await queries.telephone.list_players(conn, UUID(active_room["id"]))
    assert len(players) == 4


async def test_polling_never_advances_the_round(client, auth, active_room, conn):
    # Even a legacy room with four saved turns must be read without writes.
    for seat in range(4):
        await queries.telephone.save_turn(conn, active_room["id"], 1, seat, "hello")

    snapshot = (await client.get(f"/rooms/{active_room['code']}", headers=auth)).json()
    assert snapshot["round"] == 1
    assert snapshot["submitted_seats"] == [0, 1, 2, 3]
    saved_room = await queries.telephone.get_room(conn, active_room["code"])
    assert saved_room["round"] == 1


@pytest.fixture
async def concurrent_game(test_database, monkeypatch, conn):
    # Use the real connection dependency so each request commits independently.
    monkeypatch.setenv("DATABASE_URL", test_database)
    prefix = uuid4().hex[:10]
    names = [f"player{prefix}{i}" for i in range(5)]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        try:
            players = []
            for name in names:
                signup = await http.post(
                    "/auth/signup", json={"username": name, "password": "password123"}
                )
                assert signup.status_code == 201
                players.append({"Authorization": f"Bearer {signup.json()['token']}"})
            room = (await http.post("/rooms", headers=players[0])).json()
            yield http, room, players
        finally:
            await conn.rollback()
            await conn.execute(
                "delete from rooms where host_id = (select id from users where username = %s)",
                (names[0],),
            )
            await conn.execute("delete from users where username = any(%s)", (names,))
            await conn.commit()


async def test_concurrent_joins_and_hand_ins(concurrent_game, conn):
    http, room, players = concurrent_game
    path = f"/rooms/{room['code']}"
    joins = await asyncio.gather(*(
        http.post(f"{path}/join", headers=headers) for headers in players[1:]
    ))
    assert sorted(r.status_code for r in joins) == [200, 200, 200, 409]
    roster = await queries.telephone.list_players(conn, UUID(room["id"]))
    assert [player["seat"] for player in roster] == [0, 1, 2, 3]

    members = [players[0]] + [
        headers for headers, result in zip(players[1:], joins) if result.status_code == 200
    ]
    for number in range(1, 5):
        # Race all players and a duplicate from the host. No polling between rounds.
        results = await asyncio.gather(*(
            http.post(f"{path}/turns", headers=headers, json={"round": number, "text": "ok"})
            for headers in [*members, members[0]]
        ))
        assert sorted(r.status_code for r in results) == [200, 200, 200, 200, 409]
        assert 409 in (results[0].status_code, results[-1].status_code)
        rounds = sorted(r.json()["round"] for r in results if r.status_code == 200)
        assert rounds == [number, number, number, number + 1]
        saved = await queries.telephone.get_room(conn, room["code"])
        assert saved["round"] == number + 1

    reveal = (await http.get(path, headers=members[0])).json()
    assert [len(chain) for chain in reveal["chains"]] == [4, 4, 4, 4]


async def test_finished_room_reveals_every_chain_in_round_order(client, auth, active_room, conn):
    for round_number in range(1, 5):
        for seat in range(4):
            await conn.execute(
                "insert into turns (room_id, round, seat, text) values (%s, %s, %s, %s)",
                (active_room["id"], round_number, seat, f"round {round_number}, seat {seat}"),
            )
    await conn.execute("update rooms set round = 5 where id = %s", (active_room["id"],))

    snapshot = (await client.get(f"/rooms/{active_room['code']}", headers=auth)).json()
    assert snapshot["round"] == 5
    assert len(snapshot["chains"]) == 4
    # Each chain moves one seat along per round, matching who read whose turn.
    assert snapshot["chains"][0] == [
        {"round": 1, "seat": 0, "username": "tester", "text": "round 1, seat 0"},
        {"round": 2, "seat": 1, "username": "telephone0", "text": "round 2, seat 1"},
        {"round": 3, "seat": 2, "username": "telephone1", "text": "round 3, seat 2"},
        {"round": 4, "seat": 3, "username": "telephone2", "text": "round 4, seat 3"},
    ]
    assert snapshot["chains"][3] == [
        {"round": 1, "seat": 3, "username": "telephone2", "text": "round 1, seat 3"},
        {"round": 2, "seat": 0, "username": "tester", "text": "round 2, seat 0"},
        {"round": 3, "seat": 1, "username": "telephone0", "text": "round 3, seat 1"},
        {"round": 4, "seat": 2, "username": "telephone1", "text": "round 4, seat 2"},
    ]


async def test_room_reads_require_login(client, room):
    response = await client.get(f"/rooms/{room['code']}")
    assert response.status_code == 401


async def test_waiting_room_shows_only_its_roster_and_status(client, auth, room):
    response = await client.get(f"/rooms/{room['code']}", headers=auth)
    assert response.status_code == 200
    snapshot = response.json()
    assert snapshot["round"] == 0
    assert snapshot["seat"] == 0
    assert snapshot["has_submitted"] is False
    assert snapshot["submitted_seats"] == []
    assert snapshot["previous_turn"] is None
    assert [player["username"] for player in snapshot["players"]] == ["tester"]
    assert "turns" not in snapshot
    assert "chains" not in snapshot


async def test_nonmembers_cannot_read_or_submit(client, room, guests):
    response = await client.get(f"/rooms/{room['code']}", headers=guests[0])
    assert response.status_code == 403
    response = await client.post(
        f"/rooms/{room['code']}/turns",
        headers=guests[0], json={"round": 1, "text": "not a member"},
    )
    assert response.status_code == 403


async def test_turn_submission_requires_login(client, room):
    response = await client.post(
        f"/rooms/{room['code']}/turns", json={"round": 1, "text": "hello"},
    )
    assert response.status_code == 401


async def test_turn_cannot_be_submitted_while_waiting(client, auth, room):
    response = await client.post(
        f"/rooms/{room['code']}/turns",
        headers=auth, json={"round": 1, "text": "too early"},
    )
    assert response.status_code == 409


async def test_duplicate_submission_returns_409_and_keeps_the_original(
    client, auth, active_room, conn,
):
    path = f"/rooms/{active_room['code']}/turns"
    response = await client.post(path, headers=auth, json={"round": 1, "text": "original"})
    assert response.status_code == 200
    response = await client.post(path, headers=auth, json={"round": 1, "text": "replacement"})
    assert response.status_code == 409
    turn = await (
        await conn.execute("select seat, text from turns where room_id = %s", (active_room["id"],))
    ).fetchone()
    assert turn == {"seat": 0, "text": "original"}
    snapshot = (await client.get(f"/rooms/{active_room['code']}", headers=auth)).json()
    assert snapshot["has_submitted"] is True
    assert snapshot["submitted_seats"] == [0]
    assert snapshot["round"] == 1


async def test_four_rounds_advance_only_after_every_player_submits(
    client, auth, guests, active_room, conn,
):
    players = [auth, guests[0], guests[1], guests[2]]
    path = f"/rooms/{active_room['code']}"

    for round_number in range(1, 5):
        for seat, headers in enumerate(players):
            snapshot = (await client.get(path, headers=headers)).json()
            assert snapshot["round"] == round_number
            assert snapshot["seat"] == seat
            assert snapshot["has_submitted"] is False
            if round_number == 1:
                assert snapshot["previous_turn"] is None
            else:
                # Every seat reads its left neighbour's preceding contribution.
                previous_seat = [3, 0, 1, 2][seat]
                assert snapshot["previous_turn"] == {
                    "seat": previous_seat,
                    "text": f"round {round_number - 1}, seat {previous_seat}",
                }
            assert "turns" not in snapshot
            assert "chains" not in snapshot

            response = await client.post(
                f"{path}/turns", headers=headers,
                json={"round": round_number, "text": f"round {round_number}, seat {seat}"},
            )
            assert response.status_code == 200
            expected_round = round_number
            if seat == 3:
                expected_round += 1
            assert response.json() == {"round": expected_round}
            saved_room = await queries.telephone.get_room(conn, active_room["code"])
            assert saved_room["round"] == expected_round

        retry = await client.post(
            f"{path}/turns", headers=guests[2],
            json={"round": round_number, "text": "late retry of the fourth turn"},
        )
        assert retry.status_code == 409

    snapshot = (await client.get(path, headers=auth)).json()
    assert snapshot["round"] == 5
    assert snapshot["previous_turn"] is None
    turns = await (
        await conn.execute(
            "select round, count(*) as count from turns where room_id = %s group by round order by round",
            (active_room["id"],),
        )
    ).fetchall()
    assert turns == [
        {"round": 1, "count": 4}, {"round": 2, "count": 4},
        {"round": 3, "count": 4}, {"round": 4, "count": 4},
    ]


@pytest.mark.parametrize("body", [
    {"text": "missing round"}, {"round": 0, "text": "wrong round"},
    {"round": 5, "text": "already finished"}, {"round": 1, "text": ""},
    {"round": 1, "text": 123},
])
async def test_invalid_turn_body_returns_422(client, auth, active_room, body):
    response = await client.post(
        f"/rooms/{active_room['code']}/turns", headers=auth, json=body,
    )
    assert response.status_code == 422


async def test_missing_room_read_and_submit_return_404(client, auth):
    assert (await client.get("/rooms/NONE", headers=auth)).status_code == 404
    response = await client.post(
        "/rooms/NONE/turns", headers=auth, json={"round": 1, "text": "hello"},
    )
    assert response.status_code == 404
