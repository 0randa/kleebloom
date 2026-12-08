import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { createRoom, getRoom, joinRoom } from '../api/telephone'
import type { TelephoneRoom, TelephoneRoomSummary } from '../types'

export default function Telephone() {
  const [joinCode, setJoinCode] = useState('')
  // the room code lives in the URL (/telephone?room=ABCD) so a refresh reopens the same room
  const [searchParams, setSearchParams] = useSearchParams()
  const roomCode = searchParams.get('room') ?? ''
  const [room, setRoom] = useState<TelephoneRoom | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!roomCode) return
    let cancelled = false

    async function refreshRoom() {
      try {
        const current = await getRoom(roomCode)
        if (!cancelled) {
          setRoom(current)
          setError('')
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load the room')
      }
    }

    void refreshRoom()
    const interval = setInterval(refreshRoom, 2000)
    return () => {
      cancelled = true
      clearInterval(interval)
    }
  }, [roomCode])

  async function enterRoom(action: 'create' | 'join') {
    setBusy(true)
    setError('')
    try {
      let joined: TelephoneRoomSummary
      if (action === 'create') {
        joined = await createRoom()
      } else {
        joined = await joinRoom(joinCode)
      }
      setSearchParams({ room: joined.code })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not enter the room')
    } finally {
      setBusy(false)
    }
  }

  if (!roomCode) {
    return (
      <main className="page mx-auto max-w-3xl p-6 text-slate-800">
        <h1 className="text-3xl font-black text-slate-900">Code Telephone</h1>
        <p className="mt-2 text-slate-600">Pass a Python function down the line. Find out what survives.</p>
        {error && <p role="alert" className="mt-4 font-semibold text-red-700">{error}</p>}
        <div className="mt-8 flex flex-wrap items-start gap-10">
          <section className="flex-1 basis-60">
            <h2 className="text-xl font-bold">Gather four players</h2>
            <p className="mt-2 text-slate-600">Everyone plays with their Kleebloom account.</p>
            <button type="button" disabled={busy} onClick={() => void enterRoom('create')}
              className="mt-4 min-h-11 rounded-xl border-2 border-slate-900 bg-lime-700 px-5 py-2 font-bold text-white shadow-[3px_3px_0_#0f172a] hover:bg-lime-800 disabled:opacity-50">
              Start a new room
            </button>
          </section>
          <form className="flex flex-1 basis-60 flex-col gap-3" onSubmit={(event) => {
            event.preventDefault()
            void enterRoom('join')
          }}>
            <label htmlFor="room-code" className="text-xl font-bold">Got a code from a friend?</label>
            <input id="room-code" required minLength={4} maxLength={4} value={joinCode}
              onChange={(event) => setJoinCode(event.target.value)} disabled={busy}
              autoCapitalize="characters" spellCheck={false} placeholder="Room code"
              className="min-h-11 rounded-xl border-2 border-slate-400 px-4 py-2 font-mono text-slate-900" />
            <button type="submit" disabled={busy}
              className="min-h-11 rounded-xl border-2 border-slate-200 bg-white px-5 py-2 font-bold hover:bg-slate-50 disabled:opacity-50">
              Join room
            </button>
          </form>
        </div>
      </main>
    )
  }

  if (!room) {
    return (
      <main className="page mx-auto max-w-3xl p-6 text-slate-800">
        <p role="status">Loading room {roomCode}…</p>
        {error && <p role="alert" className="mt-4 text-red-700">{error}</p>}
      </main>
    )
  }

  return (
    <main className="page mx-auto max-w-3xl p-6 text-slate-800">
      <h1 className="text-3xl font-black text-slate-900">{room.round === 0 ? 'Waiting for players' : 'Game started'}</h1>
      {error && <p role="alert" className="mt-4 font-semibold text-red-700">{error}</p>}
      <section className="mt-6 rounded-xl border-2 border-slate-900 bg-white p-6 shadow-[3px_3px_0_#0f172a]">
        <h2 className="font-semibold text-slate-600">Room code</h2>
        <p className="mt-1 font-mono text-3xl font-bold text-slate-900">{room.code}</p>
        <p className="mt-3 text-slate-600" role="status">{room.players.length} of 4 players</p>
      </section>
      <ul aria-label="Players" className="mt-6 divide-y divide-slate-200">
        {room.players.map((player) => (
          <li key={player.user_id} className="flex flex-wrap justify-between gap-2 py-4">
            <span className="font-bold">{player.username}{player.seat === room.seat ? ' (you)' : ''}</span>
            {player.user_id === room.host_id && <span className="text-slate-500">Host</span>}
          </li>
        ))}
      </ul>
      {room.round === 0 && <p className="mt-4 text-slate-600">The game starts when all four players have joined.</p>}
      {room.round > 0 && <p className="mt-4 font-semibold text-lime-800">Round {room.round} of 4</p>}
    </main>
  )
}
