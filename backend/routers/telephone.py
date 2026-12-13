import secrets

from fastapi import APIRouter, HTTPException

from deps import Conn, CurrentUser
from models import TelephoneTurnRequest
import queries.telephone

# Round 0 is the lobby, rounds 1–4 alternate writing and describing, and 5 reveals the chains.
router = APIRouter(prefix="/rooms", tags=["telephone"])


async def get_room_or_404(conn: Conn, code: str, *, for_update: bool = False):
    room = await queries.telephone.get_room(conn, code.strip().upper(), for_update=for_update)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


async def get_player_or_403(conn: Conn, room: dict, user: CurrentUser):
    player = await queries.telephone.get_player(conn, room["id"], user.id)
    if player is None:
        raise HTTPException(status_code=403, detail="You are not in this room")
    return player


@router.post("", status_code=201)
async def create_room(conn: Conn, user: CurrentUser):
    code = secrets.token_hex(2).upper()
    while await queries.telephone.get_room(conn, code) is not None:
        code = secrets.token_hex(2).upper()
    return await queries.telephone.create_room(conn, user.id, code)


@router.post("/{code}/join")
async def join_room(code: str, conn: Conn, user: CurrentUser):
    room = await get_room_or_404(conn, code, for_update=True)

    # Check membership first so a returning player can rejoin even when the room is full.
    if await queries.telephone.get_player(conn, room["id"], user.id) is not None:
        return room

    players = await queries.telephone.list_players(conn, room["id"])
    if len(players) >= 4:
        raise HTTPException(status_code=409, detail="Room is full")

    # Players never leave, so the roster size is the next free seat (0–3).
    await queries.telephone.add_player(conn, room["id"], user.id, seat=len(players))
    if len(players) == 3:
        room = await queries.telephone.start_room(conn, room["id"])
    return room


@router.get("/{code}")
async def get_room(code: str, conn: Conn, user: CurrentUser):
    room = await get_room_or_404(conn, code)
    player = await get_player_or_403(conn, room, user)

    submitted = await queries.telephone.submitted_seats(conn, room["id"], room["round"])
    previous_turn = None
    if 2 <= room["round"] <= 4:
        # On the same chain, the previous round's author is one seat to the left.
        previous_seat = (player["seat"] - 1) % 4
        previous_turn = await queries.telephone.get_turn(
            conn, room["id"], room["round"] - 1, previous_seat
        )
    snapshot = {
        **room,
        "players": await queries.telephone.list_players(conn, room["id"]),
        "seat": player["seat"],
        "has_submitted": player["seat"] in submitted,
        "submitted_seats": submitted,
        "previous_turn": previous_turn,
    }

    # Chains stay hidden until the game is over, so nobody can peek mid-game.
    if room["round"] > 4:
        turns = await queries.telephone.list_turns(conn, room["id"])
        turn_by_round_and_seat = {}
        for turn in turns:
            turn_by_round_and_seat[(turn["round"], turn["seat"])] = turn

        # Chain i starts with seat i's code, then moves one seat along each round.
        chains = []
        for start_seat in range(4):
            chain = []
            for round_number in range(1, 5):
                seat = (start_seat + round_number - 1) % 4
                chain.append(turn_by_round_and_seat[(round_number, seat)])
            chains.append(chain)
        snapshot["chains"] = chains
    return snapshot


@router.post("/{code}/turns")
async def submit_turn(code: str, body: TelephoneTurnRequest, conn: Conn, user: CurrentUser):
    room = await get_room_or_404(conn, code, for_update=True)
    player = await get_player_or_403(conn, room, user)
    # A delayed retry must never count as a submission for the next round.
    if body.round != room["round"]:
        raise HTTPException(status_code=409, detail="This round is not active")

    saved = await queries.telephone.save_turn(
        conn, room["id"], body.round, player["seat"], body.text
    )
    if not saved:
        raise HTTPException(status_code=409, detail="You already handed in this round")

    submitted = await queries.telephone.submitted_seats(conn, room["id"], body.round)
    round_number = room["round"]
    if len(submitted) == 4:
        round_number = await queries.telephone.advance_round(conn, room["id"])
    return {"round": round_number}
