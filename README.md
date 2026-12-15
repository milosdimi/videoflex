# Videoflix – Backend

[![Tests](https://github.com/milosdimi/videoflex/actions/workflows/ci.yml/badge.svg)](https://github.com/milosdimi/videoflex/actions/workflows/ci.yml)

REST API for **Videoflix**, a small Netflix-style video streaming platform.
Users register, activate their account by email, log in and stream videos in
480p, 720p or 1080p. Uploaded videos are converted to **HLS** with **FFmpeg**
in a background worker.

The backend is built with **Django** and the **Django REST Framework** and runs
completely in **Docker** (Postgres, Redis, RQ worker, Gunicorn, nginx).
The frontend is a separate project provided by the Developer Akademie and is
**not** part of this repository.

---

## Table of contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Requirements](#requirements)
- [Quickstart](#quickstart)
- [Environment variables](#environment-variables)
- [Upload a video](#upload-a-video)
- [Connect the frontend](#connect-the-frontend)
- [API endpoints](#api-endpoints)
- [Tests](#tests)
- [Useful Docker commands](#useful-docker-commands)
- [Special notes](#special-notes)
- [Troubleshooting](#troubleshooting)

---

## Features

- Registration with **activation email** (account stays inactive until the link is clicked)
- Login / logout with **JWT in HttpOnly cookies** (access + refresh token, refresh token blacklisted on logout)
- **Password reset** by email (link valid for 24 hours)
- HTML emails based on the design templates of the frontend (with plain text version)
- Video upload in the Django admin
- Background conversion with **Django RQ** + **FFmpeg**: thumbnail + HLS in 480p, 720p and 1080p
- HLS streaming endpoints (`index.m3u8` playlist and `.ts` segments), only for logged-in users
- Video list cached in **Redis**
- Files of a video are deleted together with the video
- Admin extras: **django-import-export** (export / bulk update of videos) and the **Django Debug Toolbar** (local development only)
- 64 automated tests, 100 % coverage

## Tech stack

| Area | Technology |
| :--- | :--- |
| Language / framework | Python 3.12, Django 6.1, Django REST Framework |
| Authentication | djangorestframework-simplejwt (JWT in HttpOnly cookies) |
| Database | PostgreSQL |
| Cache / queue | Redis, django-redis, django-rq |
| Video conversion | FFmpeg (HLS) |
| Server | Gunicorn behind nginx, whitenoise for static files |
| Container | Docker, Docker Compose |

## Project structure

```text
videoflex-backend/
├── core/                  # settings, root urls, wsgi
├── auth_app/              # registration, activation, login, logout, password reset
│   ├── api/               # serializers, views, urls, cookie authentication
│   ├── templates/         # HTML / text emails
│   ├── tasks.py           # RQ jobs: send emails
│   ├── tokens.py          # activation token
│   └── utils.py           # links, cookies, email helper
├── video_app/             # videos, conversion and streaming
│   ├── api/               # serializers, views, urls
│   ├── signals.py         # post_save -> start conversion, post_delete -> delete files
│   ├── tasks.py           # RQ job: FFmpeg thumbnail + HLS
│   ├── resources.py       # django-import-export
│   └── utils.py           # FFmpeg commands, HLS paths, cache
├── backend.Dockerfile     # Docker setup of the Developer Akademie (unchanged)
├── backend.entrypoint.sh
├── docker-compose.yml
├── nginx.conf
├── .env.template
└── requirements.txt
```

## Requirements

- [Docker Desktop](https://docs.docker.com/get-docker/) with Docker Compose (must be running)
- [Git](https://git-scm.com/downloads)

Python, Postgres, Redis and FFmpeg do **not** need to be installed – they run in the containers.

## Quickstart

1. Clone the repository.

```bash
git clone https://github.com/milosdimi/videoflex.git
```

2. Change into the project folder.

```bash
cd videoflex
```

3. Create the `.env` file from the template (use Git Bash on Windows).

```bash
cp .env.template .env
```

4. Open `.env` and replace the placeholder values: at least `SECRET_KEY`, the
   `DB_*` values and your SMTP data (`EMAIL_*`, `DEFAULT_FROM_EMAIL`).
   See [Environment variables](#environment-variables).

5. Build and start all containers.

```bash
docker compose up --build
```

   If this does not work, use the older command (with a hyphen):

```bash
docker-compose up --build
```

6. Wait until the log shows `Listening at: http://0.0.0.0:8000` and
   `*** Listening on default...` (the RQ worker). Then open the admin:
   [http://localhost:8000/admin/](http://localhost:8000/admin/)

The entrypoint runs the migrations and creates the superuser from
`DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` automatically.

## Environment variables

All variables of the Developer Akademie template are kept. Additional ones are marked with **new**.

| Name | Description | Default |
| :--- | :--- | :--- |
| `DJANGO_SUPERUSER_USERNAME` / `_PASSWORD` / `_EMAIL` | Admin account, created on start | `admin` / `adminpassword` |
| `SECRET_KEY` | Django secret key | – |
| `DEBUG` | Debug mode (`False` on a server) | `True` |
| `ALLOWED_HOSTS` | Host names of the API | `localhost` |
| `CSRF_TRUSTED_ORIGINS` | Trusted origins | `http://localhost:4200` |
| `CORS_ALLOWED_ORIGINS` (**new**) | Frontend URLs that may call the API with cookies | `http://127.0.0.1:5500,http://localhost:5500` |
| `FRONTEND_URL` (**new**) | Base URL used in the activation / reset links | `http://127.0.0.1:5500` |
| `JWT_COOKIE_SECURE` (**new**) | `True` on a server with HTTPS | `False` |
| `JWT_COOKIE_SAMESITE` (**new**) | `None` if frontend and API use different domains | `Lax` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection | `db`, `5432` |
| `REDIS_LOCATION`, `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB` | Redis for cache and RQ | `redis` |
| `EMAIL_BACKEND` (**new**) | SMTP, or the console backend for local tests | SMTP |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | SMTP server | port `587` |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | Encryption (never both `True`) | `True` / `False` |
| `DEFAULT_FROM_EMAIL` | Sender address of the emails | – |

**Testing without an SMTP server:** set the console backend in `.env`.

```text
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

The emails are then printed in the backend log (see [Useful Docker commands](#useful-docker-commands)).

## Upload a video

1. Open [http://localhost:8000/admin/](http://localhost:8000/admin/) and log in as superuser.
2. **Videos → Add video**: title, description, category and the video file.
   The thumbnail is optional – without it a frame of the video is used.
3. Save. The RQ worker converts the video in the background
   (thumbnail + HLS 480p / 720p / 1080p).
4. When the conversion is done, **Is converted** shows a green check mark
   (reload the page). Only converted videos are returned by the API.

The generated files are stored in `media/thumbnails/` and `media/hls/<video_id>/<resolution>/`.
Deleting a video also deletes its files.

## Connect the frontend

1. Open the frontend project in VS Code.
2. In `shared/js/config.js`, `API_BASE_URL` must point to the backend:
   `http://127.0.0.1:8000/api/` (this is the default).
3. Start `index.html` with the **Live Server** extension.
4. Open the frontend via **http://127.0.0.1:5500** (not `localhost`), so that the
   cookies of the API (`127.0.0.1:8000`) belong to the same site.

## API endpoints

All endpoints start with `/api/`. Authentication uses the HttpOnly cookies
`access_token` and `refresh_token`, which are set by the login.

### Authentication

| Method | Endpoint | Description | Status codes |
| :--- | :--- | :--- | :--- |
| POST | `register/` | Create an inactive user, send activation email | 201, 400 |
| GET | `activate/<uidb64>/<token>/` | Activate the account | 200, 400 |
| POST | `login/` | Log in, set JWT cookies | 200, 400 |
| POST | `logout/` | Blacklist refresh token, delete cookies | 200, 400 |
| POST | `token/refresh/` | New access token cookie | 200, 400, 401 |
| POST | `password_reset/` | Send password reset email | 200, 400 |
| POST | `password_confirm/<uidb64>/<token>/` | Set a new password | 200, 400 |

### Videos (login required)

| Method | Endpoint | Description | Status codes |
| :--- | :--- | :--- | :--- |
| GET | `video/` | List of all converted videos, newest first | 200, 401 |
| GET | `video/<movie_id>/<resolution>/index.m3u8` | HLS playlist (`application/vnd.apple.mpegurl`) | 200, 401, 404 |
| GET | `video/<movie_id>/<resolution>/<segment>/` | HLS segment, e.g. `000.ts` (`video/MP2T`) | 200, 401, 404 |

Resolutions: `480p`, `720p`, `1080p`.

## Tests

The tests run inside the backend container (Postgres is only reachable there).
FFmpeg, the RQ queue and Redis are replaced by mocks / local memory in the tests.

Run all tests:

```bash
docker compose exec backend python manage.py test
```

Run the tests with coverage:

```bash
docker compose exec backend coverage run manage.py test
```

Show the coverage report:

```bash
docker compose exec backend coverage report
```

Check the code style (PEP 8):

```bash
docker compose exec backend python -m pycodestyle .
```

## Useful Docker commands

Start in the background:

```bash
docker compose up -d
```

Show the backend log (gunicorn, RQ worker, console emails):

```bash
docker compose logs -f backend
```

Restart the backend (needed after changes to `settings.py` or to RQ jobs, because the worker does not reload code):

```bash
docker compose restart backend
```

Create migrations inside the container:

```bash
docker compose exec backend python manage.py makemigrations
```

Apply migrations inside the container:

```bash
docker compose exec backend python manage.py migrate
```

Stop all containers:

```bash
docker compose down
```

After a change of `requirements.txt` the image must be rebuilt:

```bash
docker compose up --build
```

## Special notes

Decisions where the endpoint documentation leaves room:

- **Login with email:** the email is stored (lower case) as Django `username`.
  The default user model is kept, because the entrypoint creates the
  superuser with `username`.
- **Generic error messages (user stories 1, 2, 4):** an email that is already
  registered, a wrong password, an unknown email and a not yet activated
  account all return the same message `Please check your input and try again.`
  `password_reset/` always answers `200`, whether the email exists or not.
- **Status code of a failed login:** `400` (the docs only list `200`), the same as
  for the registration.
- **Inactive accounts** cannot log in and get no password reset email.
- **Links work only once:** the activation token contains the active state,
  the reset token the password hash – after use the link answers `400`.
- **Logout** requires the refresh token cookie (`400` without it). A broken token
  still deletes the cookies.
- **Video list** only contains videos whose conversion is finished
  (`is_converted`), so the frontend never gets a video it cannot play.
- **Segments** work with and without trailing slash (`000.ts` as written in the
  playlist, `000.ts/` as in the docs). Only names like `000.ts` are accepted.
- **Upscaling:** every video is converted to all three resolutions, so the
  quality selection of the frontend always works.
- **Django 6.1:** emails are configured with `MAILERS` and static files with
  `STORAGES` (the older `EMAIL_*` / `STATICFILES_STORAGE` settings are
  deprecated or removed). The `.env` variable names stay the same.
- **Docker files** (`backend.Dockerfile`, `docker-compose.yml`,
  `backend.entrypoint.sh`, `nginx.conf`) are unchanged from the Developer Akademie setup.

## Troubleshooting

- **`exec ./backend.entrypoint.sh: no such file or directory`** – the file must use
  LF line endings (not CRLF). `.gitattributes` enforces this for `*.sh` files.
- **`open //./pipe/dockerDesktopLinuxEngine`** – Docker Desktop is not running. Start it and try again.
- **`502 Bad Gateway` right after the start** – the backend is still running
  `collectstatic` and the migrations. Wait a few seconds.
- **A video stays "not converted"** – check the backend log for the RQ job; a failed
  FFmpeg run marks the job as failed.
- **Migration errors after a model change** – create and apply the migrations without the entrypoint:

```bash
docker compose run --rm --entrypoint "" backend python manage.py makemigrations
```

```bash
docker compose run --rm --entrypoint "" backend python manage.py migrate
```
