# Booking.com Data Processing & Scheduler System

Reads Booking.com JSON feed files, transforms them, and syncs them into
PostgreSQL — manually or on a schedule (daily/weekly/monthly via cron).

## Setup

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

If `logs/` gives permission errors:
```bash
docker compose exec --user root web chown -R $(id -u):$(id -g) /app
```

## ⚠️ Important — Data Folder Naming

Feed files must sit under `booking/<feed_name>/<YYYYMMDD>/{changed,opened}/`.

For the **scheduler/cron** to find and process data automatically, the
date folder name **must match the current date** (e.g. today it must be
`20260714`, not an old test date like `20260708`). Manual sync via the
command can target any date you pass in, but the automatic scheduler
always uses today's date.

## Run a Manual Sync

```bash
docker compose exec web python manage.py sync_booking_properties 20260708
```

## Scheduler

Configure schedules in Admin (`/admin/scheduler/scheduleconfig/`) —
daily needs `run_time`, weekly needs `run_time` + `weekday`, monthly
needs `run_time` + `day_of_month` (1–28).

Cron (runs every minute, only triggers when a schedule is due):
```bash
* * * * * cd /path/to/project && docker compose exec -T web python manage.py run_due_schedules >> /path/to/project/logs/cron.log 2>&1
```

## Job Tracking & Logs

- `/admin/scheduler/syncjob/` — status per run: `starting` → `processing` → `completed`/`failed`
- `logs/sync.log` — processing logs
- `logs/cron.log` — scheduler trigger logs

## API (also usable from Admin → API section)

```
GET/PUT  /api/properties/<external_id>/            # view or edit a property directly
POST     /api/properties/<external_id>/reprocess/  # re-fetch from today's Booking.com feed
```

```bash
curl http://localhost:8000/api/properties/BC-9240931/
curl -X POST http://localhost:8000/api/properties/BC-9240931/reprocess/
```

## Known Limitation

`changelog/<date>/` (which lists exactly which IDs changed) is not yet
used to filter the sync — currently every record in
`accommodation_details/<date>/` is processed. Planned next step.