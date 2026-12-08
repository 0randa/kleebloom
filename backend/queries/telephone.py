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
    await add_player(conn, room["id"], host_id)
    return room


async def get_room(conn: psycopg.AsyncConnection[DictRow], code: str) -> dict | None:
    return await (
        await conn.execute("select * from rooms where code = %s", (code,))
    ).fetchone()


async def add_player(
    conn: psycopg.AsyncConnection[DictRow], room_id: UUID, user_id: UUID
) -> dict:
    # shortcut: joins are sequential in the demo; concurrent joins need serialization.
    players = await list_players(conn, room_id)
    seat = len(players)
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
