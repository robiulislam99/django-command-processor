# Booking.com Data Processing & Scheduler System

A Django-based, command-driven ETL system that ingests Booking.com partner
data delivered as JSON files, transforms it into a normalized schema, and
persists it to PostgreSQL. The system includes a configurable scheduler
(daily / weekly / monthly), execution tracking, structured logging, and a
REST API for retrieving and refreshing individual records.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Setup](#setup)
- [Data Source Layout](#data-source-layout)
- [Usage](#usage)
  - [Running a Manual Sync](#running-a-manual-sync)
  - [Configuring Schedules](#configuring-schedules)
  - [Cron Integration](#cron-integration)
- [Job Status Tracking](#job-status-tracking)
- [Logging](#logging)
- [REST API](#rest-api)
- [Static Reference Data](#static-reference-data)

---

## Overview

Instead of consuming Booking.com's API in real time, this project reads
partner-delivered JSON feed files from disk, processes them into a clean
internal data model, and keeps a PostgreSQL database in sync via
idempotent upserts. Processing can be triggered manually via a management
command, or automatically via a lightweight, database-configured scheduler
driven by system cron.

Key capabilities:

- JSON feed ingestion (`accommodation_details`, `search`, and related
  Booking.com feed types)
- Static reference-data resolution (country/city names, property type
  categories, facility/amenity names) with in-memory caching
- Pure, side-effect-free transformation layer, fully unit-testable
- Idempotent database upserts keyed by the partner's own record ID
- Configurable scheduling (daily / weekly / monthly) evaluated every
  minute by cron
- Execution lifecycle tracking (`starting` → `processing` →
  `completed` / `failed`)
- Rotating file-based logging
- REST endpoints for direct record retrieval/update and for on-demand
  reprocessing from the source feed

---

## Architecture

```
                 ┌─────────────────────┐
   cron (1 min)  │  run_due_schedules   │
  ───────────────▶  (scheduler app)     │
                 └──────────┬───────────┘
                            │ triggers
                            ▼
                 ┌─────────────────────┐
                 │ sync_booking_        │
                 │ properties (command) │
                 └──────────┬───────────┘
                            │
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
      file_locator.py  static_data.py  processor.py
      (reads JSON      (cached lookup  (pure raw ->
       feed files)      tables)         clean dict)
              │             │             │
              └─────────────┴─────────────┘
                            │
                            ▼
                  properties.models.RentalProperty
                       (PostgreSQL / PostGIS)
```

Each layer has a single responsibility:

| Module | Responsibility |
|---|---|
| `properties/services/file_locator.py` | Locates and reads dated JSON feed files from disk. No DB access. |
| `properties/services/static_data.py` | Loads and caches static lookup/reference files; normalizes raw JSON shapes into flat dictionaries. |
| `properties/services/processor.py` | Pure transformation: one raw record in, one clean dict out. No I/O, no DB access. |
| `properties/services/sync.py` | Orchestrates the pipeline for a given date and performs the database upsert. |
| `scheduler/` | Defines *when* sync commands run and tracks *what happened* on each run. |
| `properties/views.py` | REST API for record retrieval, manual update, and on-demand reprocessing. |

---

## Project Structure

```
scheduler_project/
├── booking/                       # Source data directory (JSON feeds)
│   ├── accommodation_details/<date>/{changed,opened}/
│   ├── search/<date>/{changed,opened}/
│   ├── reviews/<date>/...
│   ├── reviews_scores/<date>/...
│   ├── changelog/<date>/
│   └── static/                    # Reference/lookup JSON files
│       ├── constants.json
│       ├── property_type_categories.json
│       └── location_mapping/
│           ├── countries.json
│           └── <country_code>/{city,district,landmark,region}.json
├── config/                        # Django project settings
├── logs/                          # Rotating log output (sync.log, cron.log)
├── properties/                    # Core data-processing app
│   ├── services/
│   │   ├── file_locator.py
│   │   ├── static_data.py
│   │   ├── processor.py
│   │   └── sync.py
│   ├── management/commands/
│   │   └── sync_booking_properties.py
│   ├── models.py
│   ├── views.py
│   ├── serializers.py
│   ├── urls.py
│   └── admin.py
├── scheduler/                     # Scheduling & job-tracking app
│   ├── management/commands/
│   │   └── run_due_schedules.py
│   ├── models.py                  # SyncJob, ScheduleConfig
│   └── admin.py
├── docker-compose.yml
├── Dockerfile
├── manage.py
└── requirements.txt
```

---

## Requirements

- Docker and Docker Compose
- PostgreSQL with PostGIS extension (required for the geographic
  `latlon` field on `RentalProperty`)
- System cron (for scheduled execution)

All Python dependencies are installed inside the container via
`requirements.txt`.

---

## Setup

1. Copy the environment template and adjust values as needed:
   ```bash
   cp .env.example .env
   ```

2. Build and start the containers:
   ```bash
   docker compose up -d --build
   ```

3. Apply database migrations:
   ```bash
   docker compose exec web python manage.py migrate
   ```

4. Create an admin user (for Django Admin access):
   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

5. Confirm the static reference files are present under
   `booking/static/` and `booking/custom_static/` before running a sync
   (see [Data Source Layout](#data-source-layout)).

---

## Data Source Layout

Feed files are expected under a `BOOKING_DATA_DIR` directory, organized by
date (`YYYYMMDD`) and delivery bucket:

```
booking/
  <feed_name>/<YYYYMMDD>/{changed,opened}/*.json
```

Where `<feed_name>` is one of `accommodation_details`, `reviews`,
`reviews_scores`, or `search`. `accommodation_details` files wrap a
single record under a `rental_property` key; `search` and similar feeds
deliver a flat JSON array of records per file.

Static reference files (country names, city mappings, property type
categories, facility/amenity translations) live under `booking/static/`
and `booking/custom_static/` and are loaded lazily and cached in memory
for the lifetime of the process.

---

## Usage

### Running a Manual Sync

```bash
docker compose exec web python manage.py sync_booking_properties 20260708
```

This reads every `accommodation_details` record for the given date,
resolves all reference data (location, property type, amenities,
pricing from the `search` feed, policies), and upserts each record into
`RentalProperty`, matched on the partner's own record ID
(`feed_provider_id`). A `SyncJob` row is created to track the run, and
progress/errors are written to `logs/sync.log`.

### Configuring Schedules

Schedules are configured through Django Admin
(`/admin/scheduler/scheduleconfig/`) or directly via the ORM:

```python
from scheduler.models import ScheduleConfig
import datetime

# Daily at 02:00
ScheduleConfig.objects.create(
    command_name="sync_booking_properties",
    frequency=ScheduleConfig.Frequency.DAILY,
    run_time=datetime.time(2, 0),
    is_active=True,
)

# Weekly, every Monday at 09:00
ScheduleConfig.objects.create(
    command_name="sync_booking_properties",
    frequency=ScheduleConfig.Frequency.WEEKLY,
    run_time=datetime.time(9, 0),
    weekday=ScheduleConfig.Weekday.MONDAY,
    is_active=True,
)

# Monthly, on the 1st at 03:30
ScheduleConfig.objects.create(
    command_name="sync_booking_properties",
    frequency=ScheduleConfig.Frequency.MONTHLY,
    run_time=datetime.time(3, 30),
    day_of_month=1,
    is_active=True,
)
```

### Cron Integration

The `run_due_schedules` command is designed to run every minute; it
evaluates all active `ScheduleConfig` rows and triggers the target
command only when the current time matches:

```bash
* * * * * cd /path/to/scheduler_project && docker compose exec -T web python manage.py run_due_schedules >> /path/to/scheduler_project/logs/cron.log 2>&1
```

Install with `crontab -e` and verify with `crontab -l`.

---

## Job Status Tracking

Every invocation of `sync_booking_properties` (manual or scheduled) is
recorded in the `SyncJob` model, which tracks the full execution
lifecycle:

| Status | Meaning |
|---|---|
| `starting` | Job row created, execution not yet begun |
| `processing` | Feed reading and record processing in progress |
| `completed` | Run finished; `created_count`, `updated_count`, and `error_count` are populated |
| `failed` | An unhandled exception aborted the run; `error_message` is populated |

View history via Django Admin (`/admin/scheduler/syncjob/`) or the ORM:

```python
from scheduler.models import SyncJob
SyncJob.objects.order_by("-started_at")[:10]
```

---

## Logging

Structured logging is configured in `config/settings.py` under the
`properties.sync` logger, writing to both the console and a rotating
file handler:

```
logs/sync.log      # application-level sync/processing logs (rotated, 5 MB x 5 backups)
logs/cron.log       # stdout/stderr of the cron-triggered run_due_schedules invocations
```

Each log entry includes a timestamp, level, logger name, and message,
making it straightforward to trace a specific run or diagnose a
specific record failure.

---

## REST API

Two endpoints are exposed under `/api/`:

### Retrieve / Update a Record Directly

```
GET   /api/properties/<pk>/
PUT   /api/properties/<pk>/
```

`GET` returns the full stored representation of a property. `PUT`
applies a partial update directly to the database record, independent
of the source feed.

```bash
curl http://localhost:8000/api/properties/<pk>/

curl -X PUT http://localhost:8000/api/properties/<pk>/ \
  -H "Content-Type: application/json" \
  -d '{"price": 199.99, "is_published": true}'
```

### Reprocess from the Partner Feed

```
POST  /api/properties/<pk>/reprocess/?date=<YYYYMMDD>
```

Locates the corresponding raw record in the Booking.com feed for the
given date, re-runs it through the processing pipeline, and updates the
existing database record with the freshly resolved values.

```bash
curl -X POST "http://localhost:8000/api/properties/<pk>/reprocess/?date=20260708"
```

---

## Static Reference Data

The following static/lookup files back the transformation layer and are
cached in memory per process (see `properties/services/static_data.py`):

| File | Resolves |
|---|---|
| `static/constants.json` | Accommodation type codes → display names; facility and facility-type codes → names |
| `static/property_type_categories.json` | Property type name → parent group name |
| `static/location_mapping/countries.json` | Country code → country name |
| `static/location_mapping/<country>/city.json` | City code → city name (per country) |
| `custom_static/meal_translations.json` | Meal plan codes → display names |
| `static/chain_and_brand.json` | Brand ID → hotel chain name |
| `static/amenity_map.json` | Raw amenity phrase → master category |

Call `properties.services.static_data.clear_cache()` to force a reload
if any of these files are updated while a long-lived process (such as a
scheduler) is running.