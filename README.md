# Task Manager Pro

A small Flask task manager with JWT authentication, per-user task isolation, priorities, due dates, and a premium responsive dark-mode browser UI.

## Features

- **Auth:** Register and log in with hashed passwords, JWT access & refresh tokens
- **Tasks:** Create, list, edit, complete, search, filter, sort, and delete tasks
- **Pagination:** High-performance paginated API
- **UI:** Premium custom-designed dark-mode interface with Tailwind CSS (via CDN)
- **Security:** Rate limiting (Flask-Limiter), Request ID tracing, structured JSON logging
- **Storage:** SQLite for local development and Flask-Migrate for schema changes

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
| POST | `/auth/login` | Get a JWT access and refresh token |
| POST | `/auth/refresh` | Exchange a refresh token for a new access token |
| GET | `/auth/me` | Get the current authenticated user's profile |
| GET | `/tasks/` | List the signed-in user's tasks (paginated) |
| POST | `/tasks/` | Create a task |
| PUT/PATCH | `/tasks/<id>` | Update a task |
| DELETE | `/tasks/<id>` | Delete a task |

### Pagination & Sorting (GET /tasks/)

Query parameters:
- `page`: Page number (default: 1)
- `per_page`: Tasks per page (default: 20, max: 100)
- `sort_by`: Field to sort by (`due_date`, `priority`, `created_at`, `title`)
- `sort_order`: Direction (`asc` or `desc`)
- `search`: Search term for title/description
- `priority`: Filter by priority (`low`, `medium`, `high`)
- `status`: Filter by status (`pending`, `completed`)

Send the access token as `Authorization: Bearer <token>` for task requests. For the refresh endpoint, send the refresh token.

## Tests

```bash
python3 -m pytest -q
```

The test suite uses a temporary SQLite database and does not touch the local database in `instance/`.

## Security notes

Set a stable, randomly generated `JWT_SECRET_KEY` in every deployed environment. Keep `.env` and local database files out of version control. Configure `CORS_ORIGINS` only when the frontend is hosted separately. Use a real storage backend like Redis for `RATELIMIT_STORAGE_URI` in production.
# task_manager
