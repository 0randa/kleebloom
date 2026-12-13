# Kleebloom architecture

Kleebloom combines individual Python practice with Code Telephone, a four-player
game. React owns the screen and unsent drafts. A single FastAPI application
enforces the rules. PostgreSQL stores shared state, so every player can see
the same game even when requests reach different API processes.

```mermaid
flowchart LR
    UI[React pages] --> Client[Shared API client]
    Client -->|HTTP and bearer token| API[FastAPI routes]
    API -->|Authenticate| Auth[Session lookup]
    Auth --> DB[(PostgreSQL)]
    API -->|Read and write| SQL[SQL query functions]
    SQL --> DB
    API -->|Practice only| Judge[Python judge]
    Judge -->|One per test case| Child[Subprocess]
```

## Follow a request

Imagine a player opens a room after refreshing the browser.

1. [AuthContext](../frontend/src/auth/AuthContext.tsx) restores the account by
   calling `/users/me` with the token from local storage. Login verifies a bcrypt
   password hash and creates a random token in `sessions`. Logout deletes that
   session, so the server can revoke access without changing the password.
2. [Telephone](../frontend/src/pages/Telephone.tsx) reads the room code from
   the URL. The [API client](../frontend/src/api/client.ts) sends
   `GET /api/rooms/ABCD` with an `Authorization: Bearer …` header.
   In development, Vite strips `/api` and forwards the request to FastAPI.
3. [FastAPI dependencies](../backend/deps.py) supply a database connection
   (`Conn`) and resolve the token to a user (`CurrentUser`). An invalid token
   gets 401. The [room route](../backend/routers/telephone.py) checks membership
   separately. Knowing the code alone doesn't grant read access.
4. The route calls [parameterised SQL queries](../backend/queries/telephone.py)
   and returns the roster, round, submission status and permitted input.
   React renders the response and polls every two seconds. Refreshing restores
   saved progress, but an unsent draft exists only in the current React component.

The [connection dependency](../backend/db.py) opens a psycopg connection per
request that needs one. Authentication and the route share it. The connection
context commits on success, rolls back on an exception and closes the connection.
That transaction boundary matters when two writes must succeed together.

## What the database guarantees

The [schema](../backend/sql/schema.sql) uses keys and constraints for rules that
must hold even when requests overlap.

| Relationship | Guarantee |
| --- | --- |
| `sessions → users` | Each token identifies one account. A user can have multiple sessions. |
| `questions → test_cases` | Each test case belongs to a question. |
| `users ↔ questions` through `completions` | A user can record a particular solve only once. |
| `users ↔ shop_items` through `inventory` | One row holds the quantity per user and item. |
| `rooms ↔ users` through `room_players` | A user gets one seat per room, and each seat has one occupant. |
| `rooms → turns` | Each combination of room, round and author seat can have only one turn. |

The API enforces the four-player limit and derives the author's seat from the
signed-in account. A unique seat constraint alone would still allow seat 4.

## Code Telephone

| Round | What the player sees | What moves the game forward |
| --- | --- | --- |
| 0 | Waiting room | The fourth player joins. |
| 1 | Free write in Python | All four submit code. |
| 2 | A neighbour's code | All four submit descriptions. |
| 3 | A neighbour's description | All four submit new code. |
| 4 | A neighbour's new code | All four submit final descriptions. |
| 5 | Four complete chains with authors | The game is over. |

**How a chain moves.** Seats are numbered 0–3. Each player reads the previous
round's contribution from seat `(my_seat - 1) % 4`. For example, the chain
starting at seat 3 passes through seats **3 → 0 → 1 → 2**. To reconstruct
the reveal, the server looks up seat `(start_seat + round - 1) % 4` for each
round. Storing the author seat and round is enough. The server withholds full
chains until round 5. Telephone treats code as text and never runs it.

**Why concurrent submissions work.** Suppose two players have submitted and
the last two press Hand it in together. Without coordination, both requests
could count three turns because neither sees the other's uncommitted insert.

1. Both requests select the same room row with `FOR UPDATE`. One waits.
2. The first saves turn three, counts three and commits, releasing the lock.
3. The second sees the committed turn, saves turn four and advances the round
   in the same transaction. Polling only reads the result.

Joins use the same lock before choosing a seat. Different rooms lock different
rows. A repeated hand-in gets 409 from the unique turn check. If the round
already advanced, the submitted round number catches the stale retry first.
The [API tests](../backend/tests/api/test_telephone.py) exercise a full game
with independent connections, simultaneous submissions and duplicate retries.

## Practice and rewards

[Run and Submit](../backend/routers/submissions.py) share the same judge.
Run checks samples without recording progress. Submit checks all cases. The
server shows sample details and the first hidden failure, redacting the
remaining hidden cases before the response leaves the API.

The route calls the blocking [judge](../backend/judge.py) in a worker thread
so the event loop can serve other requests. Each case runs in a fresh Python
subprocess with a five-second timeout. Process separation and resource limits
reduce risk, but they don't provide a secure sandbox for hostile public code.

On success, [mark_solved](../backend/queries/progress.py) uses
`INSERT ... ON CONFLICT DO NOTHING RETURNING`. Only the request that inserts
the completion awards the difficulty-based coins. Both writes commit together.
If the award fails, the completion rolls back too, so a retry can still earn it.

## Scaling trade-offs

- **Polling.** Four active players generate about two room reads per second.
  At 10,000 polling players that's about 5,000 reads per second before any
  submissions. This is an estimate, not a benchmark. Measure connection setup
  and query latency first. A connection pool would reduce setup cost. Server
  push could reduce idle reads at the cost of managing persistent connections.
- **Judging.** A worker thread frees the event loop, but each submission still
  holds a database connection while waiting for subprocesses. Under load,
  measure connection usage and judge queueing time. For a public deployment,
  isolate execution in restricted workers and bound concurrent jobs.
