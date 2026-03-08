# BazeHub Roadmap Status

This status file is synchronized with your Excalidraw roadmap and current codebase.

## Stack Decision (Aligned For Team Velocity)
- Frontend: HTML + CSS + JavaScript (multi-page, modular JS)
- Backend: Python (Flask)
- Database: SQLite now, Postgres-ready later

Reason: this matches Ariana's language comfort and keeps delivery speed high.

## Feature Status
- [x] Product planning
- [x] Auth + student verification (Baze email domain enforcement)
- [x] User profiles (basic profile fields)
- [x] Listings module (core listing CRUD + image uploads)
- [x] Search + filters
- [x] Product detail page (new dedicated page)
- [x] In-app chat
- [x] Saved items (favorites)
- [x] Order flow (non-escrow MVP: chat + listing status updates)
- [x] Moderation & safety (reporting + admin actions)
- [ ] Notifications (push/email/SMS not yet wired)
- [x] Admin dashboard UI (`/admin` with metrics, reports queue, listing status moderation)
- [x] QA + security + launch baseline (tests + auth + validation)

## Next Build Sprints
1. Notifications Sprint
- Add in-app notification table + API
- Add email notifications (SendGrid)
- Add optional SMS notifications (Twilio)

2. Admin UI Sprint
- Add user management tools (suspend/reactivate users)
- Add advanced listing visibility filters (active/sold/archived tabs)

3. Trust & Marketplace Quality Sprint
- Add seller trust badge rules
- Add recent views
- Improve media management (reorder/delete images)

## Current Production Readiness Level
- MVP backend: strong
- UI/UX structure: professional baseline
- Remaining high-impact gap: Notifications
