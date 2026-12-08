"""Telephone queries and constraints, using the shared test database."""

import psycopg
import pytest

import queries.telephone
import queries.users


@pytest.fixture
async def host(conn):
    return await queries.users.create_user(conn, "telephone-host", "fakehash")


@pytest.fixture
async def room(conn, host):
    return await (
        await conn.execute(
            "insert into rooms (code, host_id) values (%s, %s) returning *",
            ("KQ7P", host.id),
        )
    ).fetchone()


async def test_new_room_starts_in_the_waiting_round(room, host):
    assert room["round"] == 0
    assert room["host_id"] == host.id


async def test_duplicate_turn_is_rejected_without_replacing_text(conn, room):
    await conn.execute(
        "insert into turns (room_id, round, seat, text) values (%s, 1, 0, %s)",
        (room["id"], "original function"),
    )
    with pytest.raises(psycopg.errors.UniqueViolation):
        async with conn.transaction():
            await conn.execute(
                "insert into turns (room_id, round, seat, text) values (%s, 1, 0, %s)",
                (room["id"], "replacement function"),
            )

    turn = await (
        await conn.execute("select text from turns where room_id = %s", (room["id"],))
    ).fetchone()
    assert turn["text"] == "original function"


async def test_turn_slots_are_separate_for_each_round_and_seat(conn, room):
    await conn.execute(
        "insert into turns (room_id, round, seat, text) values (%s, 1, 0, %s)",
        (room["id"], "first"),
    )
    await conn.execute(
        "insert into turns (room_id, round, seat, text) values (%s, 1, 1, %s)",
        (room["id"], "other player"),
    )
    await conn.execute(
        "insert into turns (room_id, round, seat, text) values (%s, 2, 0, %s)",
        (room["id"], "next round"),
    )
    turns = await (
        await conn.execute(
            "select round, seat, text from turns where room_id = %s order by round, seat",
            (room["id"],),
        )
    ).fetchall()
    assert turns == [
        {"round": 1, "seat": 0, "text": "first"},
        {"round": 1, "seat": 1, "text": "other player"},
        {"round": 2, "seat": 0, "text": "next round"},
    ]


async def test_create_room_seats_its_host_at_zero(conn, host):
    created = await queries.telephone.create_room(conn, host.id, "ABCD")

    assert created["code"] == "ABCD"
    assert created["host_id"] == host.id
    assert created["round"] == 0
    assert await queries.telephone.list_players(conn, created["id"]) == [
        {"user_id": host.id, "username": host.username, "seat": 0}
    ]


async def test_get_room_finds_only_the_requested_code(conn, room):
    assert await queries.telephone.get_room(conn, "KQ7P") == room
    assert await queries.telephone.get_room(conn, "NONE") is None
    assert await queries.telephone.get_room(conn, "' OR 1=1 --") is None


async def test_players_take_successive_seats_in_join_order(conn, host):
    created = await queries.telephone.create_room(conn, host.id, "ABCD")
    expected = [{"user_id": host.id, "username": host.username, "seat": 0}]

    for seat, name in enumerate(["zebra", "mango", "apple"], start=1):
        user = await queries.users.create_user(conn, name, "fakehash")
        player = await queries.telephone.add_player(conn, created["id"], user.id)
        assert player == {"room_id": created["id"], "user_id": user.id, "seat": seat}
        expected.append({"user_id": user.id, "username": name, "seat": seat})

    assert await queries.telephone.list_players(conn, created["id"]) == expected


async def test_roster_does_not_include_players_from_another_room(conn, host):
    first = await queries.telephone.create_room(conn, host.id, "ABCD")
    other = await queries.users.create_user(conn, "other-host", "fakehash")
    await queries.telephone.create_room(conn, other.id, "EFGH")

    assert await queries.telephone.list_players(conn, first["id"]) == [
        {"user_id": host.id, "username": host.username, "seat": 0}
    ]


async def test_roster_is_sorted_by_seat_not_insert_order(conn, room, host):
    for seat, name in [(2, "second"), (0, host.username), (1, "first")]:
        user_id = host.id
        if seat != 0:
            user = await queries.users.create_user(conn, name, "fakehash")
            user_id = user.id
        await conn.execute(
            "insert into room_players (room_id, user_id, seat) values (%s, %s, %s)",
            (room["id"], user_id, seat),
        )

    players = await queries.telephone.list_players(conn, room["id"])
    assert [player["username"] for player in players] == [host.username, "first", "second"]
