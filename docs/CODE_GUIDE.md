# Ariana Code Guide

## How to Read This Codebase Fast
1. Start with `backend/app.py` to see all endpoints and feature flow.
2. Check `backend/auth.py` for auth guards (`auth_required`, `admin_required`).
3. Check `backend/db.py` for table schema and relationships.
4. Use `frontend/static/js/common.js` first, then page scripts (`account.js`, `marketplace.js`, `favorites.js`, `chats.js`, `notifications.js`, `admin.js`) to map UI actions to API endpoints.

## Feature-to-Code Map
- Authentication:
  - Backend: `backend/app.py` (`/api/auth/*` routes)
  - Profile updates: `PATCH /api/profile`
  - Helpers: `backend/auth.py`
  - Frontend events: `frontend/static/js/account.js`
- Listings:
  - Backend: `create_listing`, `list_listings`, `update_listing`, `update_listing_status`
  - Media upload: `POST /api/listings/<id>/images`
  - Frontend: `frontend/static/js/marketplace.js`
- Favorites:
  - Backend: `/api/favorites/*`
  - Frontend: `frontend/static/js/favorites.js`
- Orders & Offers:
  - Backend: `/api/offers`, `/api/offers/<id>/status`, `/api/offers/<id>/counter`, `/api/transactions`
  - Frontend: `frontend/static/js/orders.js`, offer button in `frontend/static/js/listing_detail.js`
- Chat:
  - Backend: `/api/chats`, `/api/chats/<id>/messages`
  - Frontend: `frontend/static/js/chats.js`
- Notifications:
  - Backend: `/api/notifications`, `/api/notifications/<id>/read`, `/api/notifications/read-all`
  - Frontend: `frontend/static/js/notifications.js`
- Moderation:
  - Backend: `/api/reports`, `/api/admin/*`
  - Frontend: report action in `frontend/static/js/marketplace.js` and moderation dashboard in `frontend/static/js/admin.js`

## Offer Flow Quick Notes
- Sender creates an offer. Receiver can accept, reject, or counter.
- If the seller accepts a buyer offer, listing becomes `reserved` and buyer must confirm purchase via `/api/transactions`.
- If the buyer accepts a seller counter-offer, the sale auto-completes and listing becomes `sold`.

## Common Bug Patterns to Watch
- `401 Invalid token`: check `Authorization: Bearer <token>` header in frontend `api()` helper.
- `403 Not allowed`: user is not owner/admin for target resource.
- `400 Missing fields`: frontend payload keys don’t match backend required keys.
- Empty UI lists: verify endpoint returns non-empty arrays and user is authenticated where required.

## Debug Routine
1. Reproduce issue with one endpoint first (Postman/curl or browser devtools).
2. Confirm request payload and auth headers.
3. Validate SQL impact by inspecting `backend/bazehub.db`.
4. Run `python3.11 -m pytest -q` to ensure no regressions.
5. Fix smallest failing code path, then retest full flow.
