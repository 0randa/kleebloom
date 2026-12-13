# Kleebloom

Practise Python, grow a virtual keyboard garden and play Code Telephone with friends.

## Local development (day to day)

You need: Docker, [uv](https://docs.astral.sh/uv/), and **Node 20+**
(check with `node -v` - vite won't start on 18).

Run each of these in its own terminal:

```sh
# 1. just the database in docker
docker compose up database
# 1.1 run separate terminal for psql shell
docker exec -it trainee-hunter-database-1 psql -U app -d trainee_hunter

# 2. the api - http://localhost:8000/docs lists every route
cd backend
uv run fastapi dev main.py

# 3. the frontend - http://localhost:5173
cd frontend
npm install
npm run dev
```

First time (and any time you change `backend/sql/schema.sql`):

```sh
cd backend
uv run python reset_db.py     # WIPES everything, rebuilds tables + shop + questions
```

Changed the question csvs in `backend/data/`? This reloads them without
touching user accounts:

```sh
uv run python load_questions.py
```

## Tests

The backend tests are the todo list - they describe what each stub should do,
and they're all supposed to fail until you implement things. Work until your
file's tests go green.

```sh
cd backend
uv run pytest               # everything (needs the database running)
uv run pytest tests/unit    # just the no-database ones
uv run pytest tests/api/test_auth.py -x   # one file, stop at first failure
```

The frontend has no tests - check your work in the browser.

## Where things live

Start with the [architecture walkthrough](docs/ARCHITECTURE.md) for request
flows and the [database guide](docs/DATABASE.md) for table relationships.

```text
backend/
  main.py      FastAPI entry point
  routers/     HTTP endpoints and feature workflows
  rules/       keyboard unlocks, decoration and rewards
  queries/     PostgreSQL queries by feature
  judge.py     practice code execution and its safety limits
  sql/         database schema and shop seed data
  data/        question bank
  tests/       unit, database and API tests
frontend/src/
  api/         HTTP client and feature requests
  auth/        signed-in account state
  pages/       screens by route
  components/  shared UI
    keyboard/  keyboard, individual keys and decoration picker
  lib/         keyboard and shop helpers
  assets/      images
docs/          architecture and database guides
```

## Code Telephone

A four-player minigame under the **Telephone** tab. One player writes a small
Python function, the next describes it in plain English, the next rebuilds it
from the description alone, and the last describes that. After four rounds the
reveal shows each chain round by round.

- Everyone plays with a Kleebloom account, and a room takes exactly four
  players. The fourth join starts round 1.
- There's no timer: a round ends when all four players have handed in.
- The room code lives in the URL (`/telephone?room=ABCD`), so a refresh puts
  you back in your room. A draft you haven't handed in is lost on refresh.
- The page polls `GET /rooms/{code}` every 2 seconds. There are no websockets.
- Typing in the Telephone editor earns no keypress coins, and submitted code
  is never run.

| Route | What it does |
|---|---|
| `POST /rooms` | Creates a room and seats you in seat 0 |
| `POST /rooms/{code}/join` | Takes the next seat. Returns the room unchanged if you're already seated, 409 if it's full |
| `GET /rooms/{code}` | Your view of the room: roster, round, your seat, who has handed in, and `previous_turn` (the one turn you're allowed to see). Adds `chains` once the game is over. 403 if you're not in the room |
| `POST /rooms/{code}/turns` | Hands in `{"round": 1, "text": "..."}`. 409 for the wrong round or a second hand-in |

To try it locally you need four users logged in at once. The login token is
kept in `localStorage`, so every tab in one browser profile shares a login:
use four browser profiles (or different browsers). The tables and the chain
rule are in [`docs/DATABASE.md`](docs/DATABASE.md#code-telephone),
and the multiplayer flow is tested in `backend/tests/api/test_telephone.py`.

## Run with Docker

The Docker Compose stack starts:

- the React frontend at <http://localhost:3000>
- the FastAPI backend at <http://localhost:8000>
- PostgreSQL on `localhost:5432`

Start the full application:

```sh
docker compose up --build
```

The frontend proxies requests under `/api` to the backend. For example,
<http://localhost:3000/api/health> checks both the API and its database
connection.

To customize ports or database credentials, copy `.env.example` to `.env`
and edit it before starting the stack. The PostgreSQL data is retained in the
named `postgres_data` volume.

Stop the services with:

```sh
docker compose down
```

To also delete the local database data, run `docker compose down --volumes`.
