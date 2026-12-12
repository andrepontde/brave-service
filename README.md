# brave-service

## Requirements

- Python 3.10 or newer
- `uv`
- Docker 

## Install

```bash
git clone git@github.com:andrepontde/brave-service.git
cd brave-service
uv sync
cp .env.example .env
# Change the content of .env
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
# set CORS_ORIGINS to a comma-separated list of trusted UI origins.
uv run alembic downgrade -1
```

To stop the database:

```bash
docker compose down -v
```

To run the backend daemon:

```bash
uv run fastapi dev src/brave_service/main.py
```

To create an administrator account, run the private provisioning command:

```bash
docker compose exec app uv run create-admin
```

To update app from changes

```bash
docker compose up -d --build app
```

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
database. Configure these values in `.env` 

In Eventbrite, configure an HTTPS webhook endpoint using this URL, replacing
the host and secret with your deployment values:

```text
https://your-api.example.com/api/v1/webhooks/eventbrite/<EVENTBRITE_WEBHOOK_SECRET>
```

Subscribe to the `attendee.updated` action so the service can retrieve the
specific attendee. `order.placed` only identifies an order and does not provide