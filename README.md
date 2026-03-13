# BazeHub Marketplace (Python + HTML/CSS/JS)

BazeHub is a campus marketplace MVP for Baze University students.

## Stack
- Backend: Flask + SQLite/PostgreSQL
- Frontend: Plain HTML/CSS/JavaScript (served by Flask)
- Tests: Pytest

## Core Features Implemented
- User registration/login with JWT auth
- Baze-domain email verification on signup
- User profile lookup/update with avatar, seller bio, trust badge (`/api/auth/me`, `/api/profile`)
- Listing creation, update, status changes, and search/filter
- Dedicated listing detail page
- Listing media uploads (multi-image) with gallery on detail page
- Favorites save/remove/list
- Chat creation and messaging
- In-app notifications (messages, reports, status updates)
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
- `frontend/static/js/notifications.js`: notifications page logic
- `frontend/static/js/admin.js`: admin dashboard logic
- `tests/test_api.py`: API regression tests

## Local Setup
```bash
cd /Users/mustaphamelemustapha/Desktop/BazeHub
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Database Configuration
- Local default (no env set): SQLite file at `backend/bazehub.db`
- Production recommended: PostgreSQL via `DATABASE_URL`

Example:
```bash
export DATABASE_URL=\"postgresql://USER:PASSWORD@HOST:5432/DBNAME\"
python3.11 run.py
```

## SQLite -> PostgreSQL Migration (One-Time)
Use this when moving existing local SQLite data into PostgreSQL.

1. Preview migration counts only:
```bash
python3.11 scripts/migrate_sqlite_to_postgres.py \
  --sqlite-path backend/bazehub.db \
  --postgres-url \"postgresql://USER:PASSWORD@HOST:5432/DBNAME\" \
  --dry-run
```

2. Run migration into an empty PostgreSQL DB:
```bash
python3.11 scripts/migrate_sqlite_to_postgres.py \
  --sqlite-path backend/bazehub.db \
  --postgres-url \"postgresql://USER:PASSWORD@HOST:5432/DBNAME\"
```

3. Replace existing PostgreSQL data:
```bash
python3.11 scripts/migrate_sqlite_to_postgres.py \
  --sqlite-path backend/bazehub.db \
  --postgres-url \"postgresql://USER:PASSWORD@HOST:5432/DBNAME\" \
  --clear-target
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

## Deploy To Vercel
1. Install/login once:
```bash
npm i -g vercel
vercel login
```
2. Deploy preview:
```bash
vercel
```
3. Deploy production:
```bash
vercel --prod
```

Cloudinary environment variables (required for image uploads on Vercel):
```bash
npx vercel env add CLOUDINARY_CLOUD_NAME production
npx vercel env add CLOUDINARY_API_KEY production
npx vercel env add CLOUDINARY_API_SECRET production
# optional:
npx vercel env add CLOUDINARY_FOLDER production
```

Important deployment notes:
- Vercel serverless filesystem is ephemeral. For production persistence, set `DATABASE_URL` to PostgreSQL.
- If `DATABASE_URL` is not set, app falls back to SQLite at `/tmp/bazehub.db` on Vercel (demo only).
- Listing image uploads on Vercel require Cloudinary env vars (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`).
- Set `BAZEHUB_JWT_SECRET` in Vercel project environment variables.

## API Summary
- Auth:
  - `POST /api/auth/register`
  - `POST /api/auth/login`
  - `GET /api/auth/me`
  - `PATCH /api/profile`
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
- Notifications:
  - `GET /api/notifications`
  - `PATCH /api/notifications/<id>/read`
  - `PATCH /api/notifications/read-all`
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
- `/notifications`
- `/admin`
