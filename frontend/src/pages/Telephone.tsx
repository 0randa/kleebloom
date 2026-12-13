import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import CodeEditor from '../components/CodeEditor'
import { createRoom, getRoom, joinRoom, submitTurn } from '../api/telephone'
import type { TelephoneChainStep, TelephoneRoom, TelephoneRoomSummary } from '../types'

const STEP_NAMES = ['Write', 'Describe', 'Rebuild', 'Describe']
const STEP_VERBS = ['wrote', 'described it', 'rebuilt it', 'described it']

// The end of the game: pick whose chain to follow and read it round by round.
function Reveal({ chains }: { chains: TelephoneChainStep[][] }) {
  const [chainIndex, setChainIndex] = useState(0)
  const chain = chains[chainIndex]
  const ownerName = chain[0].username

  return (
    <>
      <h1 className="text-3xl font-black text-slate-900">Follow {ownerName}'s code</h1>
      <div role="group" aria-label="Whose chain to follow" className="mt-4 flex flex-wrap gap-2">
        {chains.map((otherChain, index) => (
          <button key={index} type="button" aria-pressed={index === chainIndex} onClick={() => setChainIndex(index)}
            className={index === chainIndex
              ? 'min-h-11 rounded-xl border-2 border-slate-900 bg-lime-100 px-4 font-extrabold text-slate-900'
              : 'min-h-11 rounded-xl border-2 border-slate-300 bg-white px-4 font-bold text-slate-700 hover:bg-slate-50'}>
            {otherChain[0].username}
          </button>
        ))}
      </div>
      <ol aria-label="The chain, round by round" className="mt-6 flex flex-col gap-6">
        {chain.map((step) => (
          <li key={step.round}>
            <h2 className="text-lg font-black text-slate-900">Round {step.round}: {step.username} {STEP_VERBS[step.round - 1]}</h2>
            {/* odd rounds are code, even rounds are descriptions */}
            {step.round % 2 === 1 && (
              <pre className="mt-2 overflow-x-auto rounded-xl border-2 border-slate-200 bg-white p-4 font-mono text-sm text-slate-900">{step.text}</pre>
            )}
            {step.round % 2 === 0 && <p className="mt-2 text-xl text-slate-900">“{step.text}”</p>}
          </li>
        ))}
      </ol>
    </>
  )
}

// One round of the game. Telephone renders it with key={room.round}, so React
// throws this component away each round and the draft starts empty again.
function RoundScreen({ room }: { room: TelephoneRoom }) {
  const [draft, setDraft] = useState('')
  const [handingIn, setHandingIn] = useState(false)
  const [handedIn, setHandedIn] = useState(false)
  const [error, setError] = useState('')

  // rounds 1 and 3 write code, rounds 2 and 4 describe the code before them
  const isWriteRound = room.round % 2 === 1
  const previousTurn = room.previous_turn
  // our turn goes to the next seat along the chain
  const nextSeat = (room.seat + 1) % 4
  let nextName = 'The next player'
  let previousName = 'The last player'
  for (const player of room.players) {
    if (player.seat === nextSeat) nextName = player.username
    if (previousTurn && player.seat === previousTurn.seat) previousName = player.username
  }
  // Local state shows the wait immediately. The server flag restores it after a refresh.
  const isHandedIn = handedIn || room.has_submitted

  let heading = 'What does this code do?'
  let handOffNote = 'Yours is the last step in this chain. Everyone sees the whole chain at the reveal.'
  if (room.round === 1) {
    heading = 'Write any small Python function'
    handOffNote = `${nextName} gets your code next and has to explain it.`
  } else if (room.round === 2) {
    handOffNote = `${nextName} rebuilds it from your words alone. They won't see this code.`
  } else if (room.round === 3) {
    heading = 'Write a function that does this'
    handOffNote = `${nextName} gets your code next and has to explain it. They won't see this description.`
  }

  async function handInTurn() {
    setHandingIn(true)
    setError('')
    try {
      await submitTurn(room.code, room.round, draft)
      setHandedIn(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not hand it in')
    } finally {
      setHandingIn(false)
    }
  }

  return (
    <>
      <ol aria-label="Rounds" className="flex flex-wrap gap-x-6 gap-y-1 text-sm text-slate-500">
        {STEP_NAMES.map((stepName, index) => (
          <li key={index} aria-current={index + 1 === room.round ? 'step' : undefined}
            className={index + 1 === room.round ? 'font-bold text-slate-900' : ''}>
            {index + 1} {stepName}
          </li>
        ))}
      </ol>
      <h1 className="mt-4 text-3xl font-black text-slate-900">{heading}</h1>
      {room.round === 3 && previousTurn && (
        <>
          <p className="mt-2 text-slate-600">{previousName} described it like this:</p>
          <blockquote className="mt-2 border-l-4 border-lime-700 pl-4 text-lg text-slate-900">{previousTurn.text}</blockquote>
        </>
      )}
      {!isWriteRound && previousTurn && (
        <>
          <p className="mt-2 text-slate-600">{previousName} wrote it. You can't run it or change it, only read it.</p>
          <pre aria-label={`${previousName}'s code`}
            className="mt-4 overflow-x-auto rounded-xl border-2 border-slate-200 bg-white p-4 font-mono text-sm text-slate-900">
            {previousTurn.text}
          </pre>
        </>
      )}
      <p className="mt-3 text-slate-600">{handOffNote}</p>

      {isHandedIn && (
        <p role="status" className="mt-6 font-semibold text-lime-800">Handed in. The next round starts once all four players have handed in.</p>
      )}
      {!isHandedIn && (
        <form className="mt-6 flex flex-col gap-3" onSubmit={(event) => {
          event.preventDefault()
          void handInTurn()
        }}>
          {/* no unlocked keys, so typing here never pays out keypress coins */}
          {isWriteRound && (
            <div className="rounded-xl border-2 border-slate-200 bg-white">
              <CodeEditor value={draft} onChange={setDraft} unlockedKeys={[]} onKeyLogged={() => {}} />
            </div>
          )}
          {!isWriteRound && (
            <>
              <label htmlFor="description" className="text-xl font-bold">Describe it in plain English</label>
              <p id="description-hint" className="text-slate-600">Say what it gives back and when, without reading the code out loud.</p>
              <textarea id="description" aria-describedby="description-hint" rows={4} value={draft}
                onChange={(event) => setDraft(event.target.value)} disabled={handingIn}
                className="rounded-xl border-2 border-slate-400 px-4 py-2 text-slate-900" />
            </>
          )}
          {error && <p role="alert" className="font-semibold text-red-700">{error}</p>}
          <button type="submit" disabled={handingIn || draft.trim() === ''}
            className="min-h-11 self-start rounded-xl border-2 border-slate-900 bg-lime-700 px-5 py-2 font-bold text-white shadow-[3px_3px_0_#0f172a] hover:bg-lime-800 disabled:opacity-50">
            Hand it in
          </button>
        </form>
      )}

      <section className="mt-8">
        <h2 className="text-xl font-bold">{room.submitted_seats.length} of 4 handed in</h2>
        <ul aria-label="Players" className="mt-2 divide-y divide-slate-200">
          {room.players.map((player) => (
            <li key={player.user_id} className="flex flex-wrap justify-between gap-2 py-3">
              <span className="font-bold">{player.username}{player.seat === room.seat ? ' (you)' : ''}</span>
              {room.submitted_seats.includes(player.seat)
                ? <span className="font-semibold text-lime-800">Handed in</span>
                : <span className="text-slate-500">{isWriteRound ? 'Writing' : 'Describing'}</span>}
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}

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
      // Clearing the timer stops future polls, but an earlier request may still finish.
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

  if (room.round >= 1 && room.round <= 4) {
    return (
      <main className="page mx-auto max-w-3xl p-6 text-slate-800">
        {error && <p role="alert" className="mb-4 font-semibold text-red-700">{error}</p>}
        <RoundScreen key={room.round} room={room} />
      </main>
    )
  }

  if (room.round > 4) {
    return (
      <main className="page mx-auto max-w-3xl p-6 text-slate-800">
        {room.chains && <Reveal chains={room.chains} />}
      </main>
    )
  }

  return (
    <main className="page mx-auto max-w-3xl p-6 text-slate-800">
      <h1 className="text-3xl font-black text-slate-900">Waiting for players</h1>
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
      <p className="mt-4 text-slate-600">The game starts when all four players have joined.</p>
    </main>
  )
}
