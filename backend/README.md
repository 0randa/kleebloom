# Kleebloom API

Follow the [local setup](../README.md) to start PostgreSQL and initialise the
database. From this directory, run `uv run fastapi dev main.py` and open
[the API docs](http://localhost:8000/docs).

Start at `main.py` for router registration and `deps.py` for authentication.
For a feature like Telephone, follow `routers/telephone.py` into
`queries/telephone.py` and the [database guide](../docs/DATABASE.md).

Run `uv run pytest tests/unit` without PostgreSQL or `uv run pytest` for the
full suite against the separate test database.
