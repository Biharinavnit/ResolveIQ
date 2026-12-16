# ResolveIQ

A clean, modern Django support & issue-tracking portal with a Slate & Indigo UI, live ticket filtering, threaded ticket conversations, account management, and staff administration.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
  - [Option 1: Local Terminal (SQLite)](#option-1-local-terminal-sqlite)
  - [Option 2: VS Code (`F5` Run & Debug)](#option-2-vs-code-f5-run--debug)
  - [Option 3: Docker Compose (PostgreSQL)](#option-3-docker-compose-postgresql)
- [Project Structure](#project-structure)
- [Routes Overview](#routes-overview)

---

## Features

### User Portal
- **Authentication:** User registration (`/tickets/signup/`), login (`/login/`), and logout (`/logout/`).
- **Ticket Submission & Priority Management:** Create support tickets with a clear title, priority level (`Low`, `Medium`, `High`, `Urgent`), and description, or update priority from the ticket sidebar.
- **Dashboard Analytics & Server-Side Search:** View KPI summary cards (Total, To Do, In Progress, Resolved, Resolution Rate, Open High/Urgent), visual status/priority breakdown bars, and server-side search/filters (`?q=`, `status`, `priority`).
- **Custom REST API (DRF):** Django REST Framework endpoints (`IsAuthenticated`, `IsTicketCreatorOrStaff` object permissions, `PageNumberPagination` with 10 items/page) for listing/creating tickets, updating priority/status, posting replies, and fetching analytics (`/tickets/api/...`).
- **Full-Text Search (Elasticsearch + ORM Fallback):** Searches ticket title, description, and replies using Elasticsearch when `ELASTICSEARCH_URL` is configured (Docker Compose), automatically falling back to Django ORM search otherwise.
- **Angular + TypeScript UI (`frontend/`):** Standalone Angular 19 + TypeScript ticket list, analytics, pagination, and search console consuming the DRF API.
- **Threaded Replies:** View ticket details alongside a sidebar of metadata and exchange timestamped replies with staff.
- **Account Management:** View profile details and update username, email, first name, last name, or password.

### Staff / Admin Portal
- **Ticket Triage:** Staff and superusers can access `/admin/` to assign staff members to tickets, update ticket statuses, and view full reply histories.

---

## Tech Stack

- **Backend:** Python, Django `4.2.30`, Django REST Framework `3.16.1`, Gunicorn, WhiteNoise
- **Frontend:** Django Templates + Bootstrap 4.3 (`tickets/templates/`), Angular 19 + TypeScript (`frontend/`)
- **Search:** Elasticsearch `8.17.1` (Docker Compose) with Django ORM fallback
- **Database:** SQLite (`db.sqlite3` locally) / PostgreSQL (Docker Compose & Render `DATABASE_URL`)
- **Containerization:** Docker & Docker Compose (`docker/Dockerfile`, `docker/docker-compose.yml`)

---

## Quick Start

### Clone the Repository
```bash
git clone https://github.com/Biharinavnit/ResolveIQ.git
cd ResolveIQ
```

### Option 1: Local Terminal (SQLite)
By default, `ticketsite/settings.py` automatically uses SQLite when running locally outside Docker.

1. **Create and activate a virtual environment, then install dependencies:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   *(If `psycopg2` fails to build on macOS when using SQLite locally, install `psycopg2-binary` or the core packages directly.)*

2. **Apply database migrations and create an admin account:**
   ```bash
   python3 manage.py migrate
   python3 manage.py createsuperuser
   ```

3. **Run the development server:**
   ```bash
   python3 manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser (Admin panel at `http://127.0.0.1:8000/admin/`).

---

### Option 2: VS Code (`F5` Run & Debug)
1. Open the `ResolveIQ` folder in VS Code.
2. Select `.venv/bin/python3` as the Python interpreter.
3. Open **Run and Debug** (`Cmd + Shift + D`), choose **`Django: Run ResolveIQ`**, and press **`F5`** (or run `.venv/bin/python3 manage.py runserver` in the VS Code integrated terminal).

---

### Option 3: Docker Compose (PostgreSQL + Elasticsearch)
Make sure Docker Desktop is running, then from the repository root:

```bash
docker compose -f docker/docker-compose.yml up -d
docker compose -f docker/docker-compose.yml exec web python manage.py migrate
docker compose -f docker/docker-compose.yml exec web python manage.py reindex_tickets
docker compose -f docker/docker-compose.yml exec -it web python manage.py createsuperuser
```

Open `http://127.0.0.1:8000/`.

### Option 4: Angular + TypeScript Frontend (`frontend/`)
With the Django backend running on `http://127.0.0.1:8000/`:

```bash
cd frontend
npm install
npm start
```

Open `http://localhost:4200/` (requests to `/tickets/api/*` are proxied to Django via `frontend/proxy.conf.json`).

To stop the containers:
```bash
docker compose -f docker/docker-compose.yml down
```

To stop and remove the persisted PostgreSQL volume:
```bash
docker compose -f docker/docker-compose.yml down -v
```

---

## Project Structure

```text
ResolveIQ/
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
├── tickets/
│   ├── migrations/
│   ├── static/tickets/style.css
│   ├── templates/
│   │   ├── edit_acc/
│   │   ├── registration/
│   │   ├── base.html
│   │   ├── create_ticket.html
│   │   ├── home.html
│   │   ├── index.html
│   │   ├── signup.html
│   │   └── ticketView.html
│   ├── admin.py
│   ├── api.py
│   ├── forms.py
│   ├── models.py
│   ├── queries.py
│   ├── tests.py
│   ├── tests/
│   ├── urls.py
│   └── views.py
├── ticketsite/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── manage.py
├── pytest.ini
├── readme.md
└── requirements.txt
```

---

## Routes Overview

| Route | Purpose |
| --- | --- |
| `/` | Home / landing portal |
| `/login/` | User login |
| `/logout/` | User logout |
| `/tickets/signup/` | Create a new user account |
| `/tickets/` | My Tickets dashboard (analytics, server-side search & filters) |
| `/tickets/create/` | Submit a new support ticket with priority |
| `/tickets/<ticket_id>` | View ticket details, change priority & post replies |
| `/tickets/account/` | Account details & profile updates |
| `/tickets/api/tickets/` | REST API: list filtered tickets (`GET`) or create (`POST`) |
| `/tickets/api/tickets/<ticket_id>/` | REST API: ticket detail (`GET`), update (`PATCH`), delete (`DELETE`) |
| `/tickets/api/tickets/<ticket_id>/replies/` | REST API: post a ticket reply (`POST`) |
| `/tickets/api/analytics/` | REST API: user ticket analytics summary (`GET`) |
| `/admin/` | Django admin panel for staff/superusers |
