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