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
| GET    | `/api/categories/`         | List categories                      |
| GET    | `/api/products/`           | List active products (paginated, filter by `?category__slug=`) |
| GET    | `/api/products/<slug>/`    | Product detail                       |
| POST   | `/api/orders/`             | Place an order. Guests need no login; with a customer's token the order is saved to their account and can name one of their bikes |
| GET    | `/api/orders/<id>/`        | Order detail for the confirmation page. Guest orders are readable by id; account orders only by their owner (or staff) |
| GET    | `/api/launches/`           | Published launch pages, newest first (the home page's “New drop” banner) |
| GET    | `/api/launches/<slug>/`    | One launch page: opening, chapters, specs, fitted photos and the linked product |
| GET    | `/api/bookings/options/`   | Services, time slots and the booking window, for the booking form |

### Customer accounts

Customers sign in with email and password. All of these take
`Authorization: Bearer <access>` except register, login, refresh and the two
password-reset calls. The storefront never exposes the tokens to the
browser: it keeps them in httpOnly cookies on its own domain and calls these
from its server (see the frontend README).

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/auth/register/` | `{email, password, first_name, last_name?, phone_number?}`. Creates the account and signs in: returns `{user, access, refresh}` |
| POST | `/api/auth/login/` | `{email, password}` → `{user, access, refresh}`. 8 wrong passwords for one email lock it for 15 minutes |
| POST | `/api/auth/refresh/` | `{refresh}` → `{access}` |
| POST | `/api/auth/logout/` | `{refresh}`. Revokes that refresh token |
| GET/PATCH | `/api/auth/me/` | Profile. Changing `email` needs `current_password` |
| POST | `/api/auth/password/` | `{current_password, new_password}`. Signs other devices out, returns fresh tokens |
| POST | `/api/auth/password-reset/` | `{email}`. Always 202; emails a link to `FRONTEND_URL/account/reset-password` if the account exists |
| POST | `/api/auth/password-reset/confirm/` | `{uid, token, new_password}`. Link is valid for 2 hours, once |
| POST | `/api/auth/delete/` | `{password}`. Closes the account: personal details, addresses, bikes and saved gear are removed, open bookings cancelled; orders stay for the shop's records |
| GET | `/api/account/orders/` | The customer's orders, newest first (paginated) |
| GET | `/api/account/orders/<id>/` | One of them |
| GET/POST, PATCH/DELETE `<id>/` | `/api/account/addresses/` | Delivery addresses (max 10). The first is the default; one default at a time |
| GET/POST, PATCH/DELETE `<id>/` | `/api/account/bikes/` | The garage (max 10) |
| GET/POST | `/api/account/wishlist/` | Saved gear. POST `{product_id}` |
| DELETE | `/api/account/wishlist/<product_id>/` | Unsave |
| GET/POST | `/api/account/bookings/` | Workshop bookings. A request, not a slot: Monday to Saturday, up to 60 days ahead, max 3 open at once |
| POST | `/api/account/bookings/<id>/cancel/` | Cancel a booking that hasn't started |

Rate limits (per IP): sign-in, sign-up and password calls 20 a minute,
password-reset emails 5 an hour, new bookings 20 a day. Limits and lockouts
are counted in a database cache table that `start.sh` creates
(`python manage.py createcachetable`), so they hold across gunicorn workers.

### Email

Password-reset links, new-booking alerts to the shop and booking
confirmations to customers are sent by email. With no `EMAIL_HOST` set,
emails are printed to the log instead (fine locally, **not** in production).
Any SMTP provider works; for example Resend:

```
EMAIL_HOST=smtp.resend.com
EMAIL_PORT=587
EMAIL_HOST_USER=resend
EMAIL_HOST_PASSWORD=<API key>
DEFAULT_FROM_EMAIL=Throttle Pitstop <hello@your-verified-domain>
SHOP_NOTIFICATION_EMAIL=<inbox that gets new bookings>
FRONTEND_URL=https://<the storefront's address>
```

`FRONTEND_URL` is where reset links point, so it must be the live
storefront. `DEFAULT_FROM_EMAIL` must be on a domain verified with the
provider, or mail will be rejected or land in spam.

### Staff

- **Customers**: Django admin → Users. Search by email, name or phone;
  addresses, bikes and saved gear are shown on the customer. If a customer
  can't receive the reset email, set a password for them from the user page
  ("this form" link under Password) and tell them by phone.
- **Workshop bookings**: Django admin → Workshop → Bookings (the shop home page
  shows how many are waiting). Change the status inline. Setting
  *Confirmed* (with the confirmed time) or *Ready to collect* emails the
  customer. *Message to customer* is shown in their account; *Staff notes*
  never are.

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
