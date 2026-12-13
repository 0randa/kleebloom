from uuid import UUID

import psycopg
from psycopg.rows import DictRow


async def create_room(
    conn: psycopg.AsyncConnection[DictRow], host_id: UUID, code: str
) -> dict:
    room = await (
        await conn.execute(
            "insert into rooms (code, host_id) values (%s, %s) returning *",
            (code, host_id),
        )
    ).fetchone()
    assert room is not None
    await add_player(conn, room["id"], host_id, seat=0)
    return room


async def get_room(
    conn: psycopg.AsyncConnection[DictRow], code: str, *, for_update: bool = False
) -> dict | None:
    sql = "select * from rooms where code = %s"
    if for_update:
        # Other writers for this room wait until this transaction commits or rolls back.
        sql += " for update"
    return await (await conn.execute(sql, (code,))).fetchone()


async def add_player(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID, user_id: UUID, seat: int
) -> dict:
    player = await (
        await conn.execute(
            """
            insert into room_players (room_id, user_id, seat)
            values (%s, %s, %s) returning room_id, user_id, seat
            """,
            (room_id, user_id, seat),
        )
    ).fetchone()
    assert player is not None
    return player


async def list_players(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID
) -> list[dict]:
    return await (
        await conn.execute(
            """
            select room_players.user_id, users.username, room_players.seat
            from room_players
            join users on users.id = room_players.user_id
            where room_players.room_id = %s
            order by room_players.seat
            """,
            (room_id,),
        )
    ).fetchall()


async def start_room(conn: psycopg.AsyncConnection[DictRow], room_id: UUID) -> dict:
    room = await (
        await conn.execute(
            "update rooms set round = 1 where id = %s returning *",
            (room_id,),
        )
    ).fetchone()
    assert room is not None
    return room


async def get_player(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID, user_id: UUID
) -> dict | None:
    return await (
        await conn.execute(
            "select seat from room_players where room_id = %s and user_id = %s",
            (room_id, user_id),
        )
    ).fetchone()


async def get_turn(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID, round_number: int, seat: int
) -> dict | None:
    return await (
        await conn.execute(
            "select seat, text from turns where room_id = %s and round = %s and seat = %s",
            (room_id, round_number, seat),
        )
    ).fetchone()


async def list_turns(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID
) -> list[dict]:
    return await (
        await conn.execute(
            """
            select turns.round, turns.seat, users.username, turns.text
            from turns
            join room_players
                on room_players.room_id = turns.room_id and room_players.seat = turns.seat
            join users on users.id = room_players.user_id
            where turns.room_id = %s
            order by turns.round, turns.seat
            """,
            (room_id,),
        )
    ).fetchall()


async def submitted_seats(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID, round_number: int
) -> list[int]:
    rows = await (
        await conn.execute(
            "select seat from turns where room_id = %s and round = %s order by seat",
            (room_id, round_number),
        )
    ).fetchall()
    return [row["seat"] for row in rows]


async def save_turn(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID, round_number: int, seat: int, text: str
) -> bool:
    row = await (
        await conn.execute(
            """
            insert into turns (room_id, round, seat, text) values (%s, %s, %s, %s)
            on conflict (room_id, round, seat) do nothing returning seat
            """,
            (room_id, round_number, seat, text),
        )
    ).fetchone()
    return row is not None


async def advance_round(conn: psycopg.AsyncConnection[DictRow], room_id: UUID) -> int:
    # The caller still holds the room lock from counting this round's submissions.
    row = await (
        await conn.execute(
            "update rooms set round = round + 1 where id = %s returning round",
            (room_id,),
        )
    ).fetchone()
    assert row is not None
    return row["round"]
