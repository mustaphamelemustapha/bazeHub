# BazeHub Marketplace (Python + HTML/CSS/JS)

BazeHub is a campus marketplace MVP for Baze University students.

## Stack
- Backend: Flask + SQLite
- Frontend: Plain HTML/CSS/JavaScript (served by Flask)
- Tests: Pytest

## Core Features Implemented
- User registration/login with JWT auth
- Baze-domain email verification on signup
- User profile lookup (`/api/auth/me`)
- Listing creation, update, status changes, and search/filter
- Dedicated listing detail page
- Listing media uploads (multi-image) with gallery on detail page
- Favorites save/remove/list
- Chat creation and messaging
- Report system for listings/messages/users
- Admin reports moderation + platform metrics
- Admin dashboard UI (`/admin`) for moderation workflow

## Project Structure
- `backend/app.py`: all API routes and app wiring
- `backend/auth.py`: password hashing + JWT + route guards
- `backend/db.py`: SQLite connection and schema setup
- `backend/seed.py`: demo data seeding
- `frontend/templates/*.html`: multi-page UI templates
- `frontend/static/css/styles.css`: UI styles
- `frontend/static/js/common.js`: shared auth/API/toast logic
- `frontend/static/js/account.js`: account page logic
- `frontend/static/js/marketplace.js`: marketplace page logic
- `frontend/static/js/favorites.js`: favorites page logic
- `frontend/static/js/chats.js`: chats page logic
- `frontend/static/js/admin.js`: admin dashboard logic
- `tests/test_api.py`: API regression tests

## Local Setup
```bash
cd /Users/mustaphamelemustapha/Desktop/BazeHub
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run App
```bash
python3.11 run.py
```
Open: `http://127.0.0.1:5050`

If you want another port:
```bash
PORT=8080 python3.11 run.py
```

## Seed Demo Data (optional)
```bash
python3.11 -m backend.seed
```
Demo admin:
- email: `admin@bazehub.com`
- password: `AdminPass123!`

## Run Tests
```bash
python3.11 -m pytest -q
```

## API Summary
- Auth:
  - `POST /api/auth/register`
  - `POST /api/auth/login`
  - `GET /api/auth/me`
- Listings:
  - `GET /api/listings`
  - `GET /api/listings/<id>`
  - `POST /api/listings`
  - `POST /api/listings/<id>/images` (multipart upload)
  - `PUT /api/listings/<id>`
  - `PATCH /api/listings/<id>/status`
- Favorites:
  - `GET /api/favorites`
  - `POST /api/favorites/<listing_id>`
  - `DELETE /api/favorites/<listing_id>`
- Chat:
  - `POST /api/chats`
  - `GET /api/chats`
  - `GET /api/chats/<chat_id>/messages`
  - `POST /api/chats/<chat_id>/messages`
- Reports/Admin:
  - `POST /api/reports`
  - `GET /api/admin/reports`
  - `PATCH /api/admin/reports/<report_id>`
  - `PATCH /api/admin/listings/<listing_id>/status`
  - `GET /api/admin/metrics`

## App Pages
- `/` home
- `/account`
- `/marketplace`
- `/listing/<id>`
- `/favorites`
- `/chats`
- `/admin`
