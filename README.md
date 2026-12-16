# RENAL AI backend

A small FastAPI backend with user login and JWT validation. PostgreSQL access
uses SQLAlchemy, and Alembic owns the `users` table schema.

## Project structure

```text
backend/
├── alembic/                 # Alembic environment and migration history
│   └── versions/
├── database/session.py      # Database engine and request sessions
├── models/user.py           # SQLAlchemy User model
├── Routers/auth.py           # Login and token validation endpoints
├── schemas/auth.py          # Authentication request/response schemas
├── services/auth_service.py # Password verification and JWT operations
├── scripts/create_admin.py  # One-time admin account creation
├── main.py
├── alembic.ini
└── requirements.txt
```

## Setup

Run commands from this directory. Create and activate a virtual environment if
you do not already have one, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set the PostgreSQL connection and JWT values.
Required settings are `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`,
and `JWT_SECRET_KEY`. Set a long, random JWT secret. `JWT_ALGORITHM` defaults to
`HS256`; `ACCESS_TOKEN_EXPIRE_MINUTES` defaults to `30`.

## Database migrations

For a new, empty database:

```powershell
python -m alembic upgrade head
```

If the database already has the legacy `users` table created by the previous
backend, first back up the database and verify that it has the columns from
migration `0001_create_users`. Then mark that existing schema as the first
migration and apply only the admin-column migration:

```powershell
python -m alembic stamp 0001_create_users
python -m alembic upgrade head
```

Do not run `stamp` on an empty database. Alembic revisions are in
`alembic/versions/`; use `python -m alembic current` to inspect the recorded
revision.

## Create the initial admin

Set `BOOTSTRAP_ADMIN_NAME`, `BOOTSTRAP_ADMIN_EMAIL`, and
`BOOTSTRAP_ADMIN_PASSWORD` in `.env`. The password must be at least 12
characters. `BOOTSTRAP_ADMIN_PHONE` is optional. After applying migrations, run
this from the backend directory:

```powershell
python .\scripts\create_admin.py
```

The script stores an Argon2 password hash, marks the account active, verified,
and admin, and refuses to overwrite an existing account with that email.
Remove the bootstrap password from `.env` after creating the account if you no
longer need it.

## Run the API

```powershell
python -m uvicorn main:app --reload
```

### `POST /auth/login`

Request:

```json
{
  "email_or_phone": "admin@example.com",
  "password": "your-admin-password"
}
```

On success, the response contains `access_token`, `token_type`, and `expires_in`.
Invalid credentials or an inactive or unverified account receive HTTP `401`.

### `GET /auth/validate`

Send the access token in the standard bearer header:

```http
Authorization: Bearer <access_token>
```

A valid token returns `is_valid`, the user's public ID as `user_id`, `full_name`,
`email`, and the user's current `is_admin` status from the database. A missing,
malformed, expired, or otherwise invalid token—and a user who is no longer
active or verified—receives HTTP `401`. Interactive API documentation is
available at `/docs` while the server is running.