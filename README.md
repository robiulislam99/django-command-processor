# Django Command-Based Data Processing & Scheduler Project

Reads Booking.com-style partner data from JSON files, processes it, and
stores structured records in PostgreSQL. Includes a scheduler (daily /
weekly / monthly), job-status tracking, logging, and a small REST API.

## Requirements
- Python 3.11+
- Docker + Docker Compose (for PostgreSQL only — Django runs locally)

## Local setup
1. Copy `.env.example` to `.env` and adjust values if needed.
2. Start the database: `docker compose up -d`
3. Create a virtualenv and install dependencies:
python -m venv .venv
source .venv/bin/activate   # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
4. Run migrations: `python manage.py migrate`
5. Start the dev server: `python manage.py runserver`

## Branching strategy
Each feature is built on its own branch off `main`:
`feature/<short-description>`, merged via PR once working.


# Django shell (Python interactive console)
docker compose exec web python manage.py shell

# PostgreSQL shell (সরাসরি SQL চালানোর জন্য)
docker compose exec db psql -U <db_user> -d <db_name>

# Container status/logs check
docker stats
docker compose logs -f web

# Django Migration (model change করলে)
bashdocker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate

# Admin User বানানো (Django Admin দেখার জন্য)
bashdocker compose exec web python manage.py createsuperuser

# Django Shell এ চালানোর কমান্ড (python manage.py shell এর ভিতরে) Sync চালানো (মূল pipeline)
pythonfrom properties.services.sync import sync_accommodation_details
sync_accommodation_details("20260708")

# Cache clear করা (static file বদলালে)
pythonfrom properties.services.static_data import clear_cache
clear_cache()

docker compose exec web python manage.py sync_booking_properties 20260708