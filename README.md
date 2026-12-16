# Throttle Pitstop — Backend

Django + Django REST Framework API for the Throttle Pitstop store
(Anwar Center, Karen). Currently covers **Phase 0–3** of the build plan:
project foundations, auth, the product catalog, and guest checkout (orders).

## Stack
- Django 5 + Django REST Framework
- PostgreSQL
- JWT auth (djangorestframework-simplejwt)
- django-admin-interface for a branded admin panel

## Quick start (local, without Docker)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit .env: at minimum set a real DJANGO_SECRET_KEY and Postgres credentials.
# You need a local Postgres running with a matching DB/user, or use Docker
# instead (see below), which handles Postgres for you.

python manage.py migrate
python manage.py createsuperuser
python manage.py seed_catalog   # optional: adds sample products
python manage.py runserver
```

API is now at `http://localhost:8000/api/`, admin at `http://localhost:8000/admin/`.

## Quick start (Docker, recommended)

```bash
cp .env.example .env
# edit .env with real values
docker compose up --build
```

This starts Postgres + the Django app together. Then, in another terminal:

```bash
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_catalog
```

## Endpoints so far

| Method | Endpoint                  | Purpose                              |
|--------|----------------------------|---------------------------------------|
| GET    | `/api/health/`             | Confirms the API is up (frontend uses this) |
| POST   | `/api/auth/register/`      | Customer sign-up                     |
| POST   | `/api/auth/login/`         | Get JWT access/refresh tokens        |
| POST   | `/api/auth/refresh/`       | Refresh an access token              |
| GET    | `/api/auth/me/`            | Logged-in user's own profile         |
| GET    | `/api/categories/`         | List categories                      |
| GET    | `/api/products/`           | List active products (paginated, filter by `?category__slug=`) |
| GET    | `/api/products/<slug>/`    | Product detail                       |
| POST   | `/api/orders/`             | Place an order (guest checkout, no login needed) |
| GET    | `/api/orders/<id>/`        | Order detail for the confirmation page |
| GET    | `/api/launches/`           | Published launch pages, newest first (the home page's “New drop” banner) |
| GET    | `/api/launches/<slug>/`    | One launch page: opening, chapters, specs, fitted photos and the linked product |

## Managing products

Everything is managed from Django admin at `/admin/` — add categories,
products, and upload product photos there. No separate admin UI needed;
this is intentional (see the build plan's Phase 1 notes).

## Launch pages

New stock can get a cinematic launch page at `/launch/<slug>` on the storefront,
built entirely in admin under **Product launches → Launches**:

- **Product**: the item being launched. Its price and stock show on the page
  live, so they're never typed twice.
- **Opening screen**: a huge headline (e.g. “X100”), one line under it, and an
  optional muted video (MP4, under 8 MB) with a still image that shows while it
  loads or if it can't play.
- **Chapters**, in order: *the problem it solves*, *detail close-up* (zooms on
  scroll), *specs* (shows the spec numbers as counters), *before / after slider*
  (needs both photos, same framing), *fitted on real bikes* (shows the photos)
  and plain *text and image*. A chapter whose photos are missing is skipped.
- **Specs**: a number with an optional prefix and unit, e.g. `IP` `67`, or
  `18000` `lm`.
- **Photos**: the fitted-on-real-bikes strip.

Every media slot takes an upload **or** a pasted link. Use links (e.g. to a
Cloudinary or other CDN file, or a `/static/` path) until uploaded media has
permanent storage: uploads are only served when `DEBUG` is on, and Render's disk
is wiped on each deploy. Tick **published** to put a page live; the newest
published launch becomes the home page's “New drop”.

Migration `launches/0002` seeds a published Future Eyes X100 launch from the
product's own description and photo. Add a before/after pair and fitted-bike
photos in admin to complete it.

## What's not built yet

Orders can be placed with Cash on Delivery or M-Pesa selected, but
actual M-Pesa payment (STK push) isn't integrated yet — that's Phase 4–5.
Staff confirm and update orders from Django admin. See `throttle-pitstop-build-plan.md`.

## Deploying

- Set `DJANGO_SETTINGS_MODULE=config.settings.prod`
- Set `DJANGO_DEBUG=False` and real `DJANGO_ALLOWED_HOSTS` in `.env`
- Put this behind Nginx with a real Postgres instance (a small VPS works fine at this scale)
