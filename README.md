# Task Manager Pro

A small Flask task manager with JWT authentication, per-user task isolation, priorities, due dates, and a responsive browser UI.

## Features

- Register and log in with hashed passwords
- Create, list, edit, complete, search, filter, and delete tasks
- High/medium/low priority sorting
- ISO due dates with overdue and due-soon indicators
- JWT-protected task endpoints
- SQLite for local development and Flask-Migrate for schema changes

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app app db upgrade
flask --app app run
```

Open <http://127.0.0.1:5000>. The Flask app serves the frontend from `/`, so no separate frontend server is required.

For a quick disposable database without migrations, use `flask --app app init-db` instead of `flask db upgrade`.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Health check |
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Get a JWT access token |
| GET | `/tasks/` | List the signed-in user's tasks |
| POST | `/tasks/` | Create a task |
| PUT/PATCH | `/tasks/<id>` | Update a task |
| DELETE | `/tasks/<id>` | Delete a task |

Send the token as `Authorization: Bearer <token>` for task requests.

## Tests

```bash
pytest -q
```

The test suite uses a temporary SQLite database and does not touch the local database in `instance/`.

## Security notes

Set a stable, randomly generated `JWT_SECRET_KEY` in every deployed environment. Keep `.env` and local database files out of version control. Configure `CORS_ORIGINS` only when the frontend is hosted separately.
# task_manager
# task_manager
