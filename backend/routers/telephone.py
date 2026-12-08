import secrets

from fastapi import APIRouter, HTTPException

from deps import Conn, CurrentUser
import queries.telephone

router = APIRouter(prefix="/rooms", tags=["telephone"])


@router.post("", status_code=201)
async def create_room(conn: Conn, user: CurrentUser):
    code = secrets.token_hex(2).upper()
    while await queries.telephone.get_room(conn, code) is not None:
        code = secrets.token_hex(2).upper()
    return await queries.telephone.create_room(conn, user.id, code)


@router.post("/{code}/join")
async def join_room(code: str, conn: Conn, user: CurrentUser):
    room = await queries.telephone.get_room(conn, code.strip().upper())
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    players = await queries.telephone.list_players(conn, room["id"])
    if len(players) >= 4:
        raise HTTPException(status_code=409, detail="Room is full")

    # shortcut: players join once; add rejoin handling if the demo needs it.
    await queries.telephone.add_player(conn, room["id"], user.id)
    if len(players) == 3:
        room = await queries.telephone.start_room(conn, room["id"])
    return room
