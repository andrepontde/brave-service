# brave-service

## Requirements

- Python 3.10 or newer
- `uv`
- Docker Desktop

## Install

```bash
git clone <repository-url>
cd brave-service
uv sync
cp .env.example .env
```

## Run the database

```bash
# Spin up database
docker compose up -d
# Apply migrations
docker compose exec app uv run alembic upgrade head
```
To create a new migration

```bash
uv run alembic revision --autogenerate -m "Example"
# To undo a migration (latest)
uv run alembic downgrade -1
```

Other useful commands
```bash
uv run alembic history
uv run alembic current
```


To stop the database:

```bash
docker compose down
```

The local database connection is configured through `DATABASE_URL` in `.env`.


To run the backend daemon:

```bash
uv run fastapi dev src/brave_service/main.py
```

The React/Vite app lives in `../brave-ui`. Its development server proxies API
requests to `http://127.0.0.1:8000`. When hosting the UI on a separate origin,
set `CORS_ORIGINS` to a comma-separated list of trusted UI origins.
Published community notes are available publicly at `/api/v1/info-posts`;
creating, updating, and deleting notes remains restricted to administrators.


To create an administrator account, run the private provisioning command from
a trusted machine with access to the configured database:

```bash
uv run create-admin
```

To update app from changes

```bash
docker compose up -d --build app
```

The command prompts for the email and password without displaying the password.
It stores only the password hash and does not create a public registration
endpoint.


To install the dev dependencies:

```bash
uv sync --dev
```

## Eventbrite registrations

The public registration endpoint remains available for free events. For a paid
event, set the event's `eventbrite_id` to its Eventbrite event ID and
`eventbrite_url` to its HTTPS checkout URL. The event-board should link its
registration button to that URL. When `eventbrite_url` is set, the backend
rejects local registrations with HTTP 409 and directs attendees to Eventbrite.
The backend uses `eventbrite_id` to associate paid attendees with the local
event.

Eventbrite webhooks notify the backend that an attendee changed; the backend
then retrieves the attendee from Eventbrite's API before writing it to the
database. Configure these values in `.env` (and keep them out of the frontend):

```dotenv
EVENTBRITE_PRIVATE_TOKEN=your_eventbrite_private_token
EVENTBRITE_WEBHOOK_SECRET=generate_a_long_random_secret
```

In Eventbrite, configure an HTTPS webhook endpoint using this URL, replacing
the host and secret with your deployment values:

```text
https://your-api.example.com/api/v1/webhooks/eventbrite/<EVENTBRITE_WEBHOOK_SECRET>
```

Subscribe to the `attendee.updated` action so the service can retrieve the
specific attendee. `order.placed` only identifies an order and does not provide
the attendee resource this service needs. The webhook URL secret protects the
public callback; the private token authenticates the backend's Eventbrite API
requests. A matching local event must already have its Eventbrite event ID
configured. Duplicate webhook deliveries update the existing attendee booking
rather than creating another one. The service stores the attendee's current
Eventbrite status, including `unpaid` or `not attending`, so those records remain
visible for review instead of being silently dropped.
