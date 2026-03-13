# BazeHub Roadmap Status

This status file is synchronized with your Excalidraw roadmap and current codebase.

## Stack Decision (Aligned For Team Velocity)
- Frontend: HTML + CSS + JavaScript (multi-page, modular JS)
- Backend: Python (Flask)
- Database: SQLite (local fallback) + PostgreSQL support (`DATABASE_URL`)

Reason: this matches Ariana's language comfort and keeps delivery speed high.

## Feature Status
- [x] Product planning
- [x] Auth + student verification (Baze email domain enforcement)
- [x] User profiles (avatar URL, seller bio, trust badge, editable profile API/UI)
- [x] Listings module (core listing CRUD + image uploads)
- [x] Search + filters
- [x] Product detail page (new dedicated page)
- [x] In-app chat
- [x] Saved items (favorites)
- [x] Order flow (non-escrow MVP: offers + counter-offers + buyer confirmation + transactions)
- [x] Moderation & safety (reporting + admin actions)
- [x] Notifications (in-app notification center + read/read-all + backend triggers)
- [x] Admin dashboard UI (`/admin` with metrics, reports queue, listing status moderation)
- [x] QA + security + launch baseline (tests + auth + validation)

## Next Build Sprints
1. Notifications Sprint
- Add email notifications (SendGrid integration + templates)
- Add optional SMS notifications (Twilio integration + opt-in)
- Add push notifications (Firebase Cloud Messaging for mobile support)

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
- Remaining high-impact gap: External notification channels (Email/SMS/Push)
