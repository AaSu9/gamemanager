# SportsWeek Manager

Full-stack Annual College Sports Week Tournament Management Platform built with **Next.js (App Router, React, TypeScript, Tailwind CSS)**, **Django 5 + Django REST Framework + Channels**, and **Neon PostgreSQL**.

## Architecture
- `frontend/` — Next.js 15 public viewer hub, Editor scorekeeping panel, and Admin control center.
- `backend/` — Modular Django 5 API with service/selector separation:
  - `accounts` — Custom User & RBAC (`ADMIN`, `EDITOR`, `VIEWER`), sessions + CSRF, audit logs
  - `tournaments` — Annual sports week editions & historical archives
  - `sports` — Dynamic sports, categories, stat definitions (zero code changes for new sports)
  - `departments` — Departments & branding
  - `participants` — Central student identity across sports + duplicate reconciliation
  - `teams` — Teams, rosters, substitutes, registrations
  - `venues` — Venues, sport compatibility, operating hours, maintenance windows
  - `fixtures` — All 6 formats, auditable seeded PRNG knockout draw, constraint-aware scheduler (cross-sport clash prevention)
  - `matches` — Match lifecycle, live scores, sport-specific scoring, result approval & correction workflow
  - `rankings` — Configurable medal & position points, standings, department rankings, leaderboards, awards
  - `reports` — ReportLab PDF generator (all 8 mandatory docs; A4P, A4L, A3L)
  - `notifications` — In-app notifications, announcements, WhatsApp share links, OpenPyXL Excel import, logical JSON backup/restore
- `docker-compose.yml` — Local & College LAN PostgreSQL 16 (+ optional Redis 7 profile)
- `vercel.json` — Monorepo deployment config for Next.js + Django

## Local Development Quick Start

### 1. Backend
```bash
cp .env.example .env
uv venv backend/.venv --python 3.12
uv pip install --python backend/.venv/Scripts/python.exe -r backend/requirements.txt
backend/.venv/Scripts/python.exe backend/manage.py migrate
backend/.venv/Scripts/python.exe backend/manage.py seed_sportsweek
backend/.venv/Scripts/python.exe backend/manage.py runserver 8000
```

Dev accounts created by `seed_sportsweek` (**change passwords before production!**):
- Admin: `admin` / `AdminChangeMe123!`
- Editor: `editor` / `EditorChangeMe123!`

### 2. Frontend
```bash
pnpm --dir frontend install
pnpm --dir frontend dev
```
Open:
- Public Hub: http://localhost:3000
- Editor Panel: http://localhost:3000/editor
- Admin Panel: http://localhost:3000/admin

### 3. Tests
```bash
backend/.venv/Scripts/pytest.exe backend -v
pnpm --dir frontend exec tsc --noEmit
```

## Cloud Deployment (Vercel + Neon)
1. Push this repository to GitHub.
2. Create a Neon PostgreSQL project named **SportsWeek Manager**.
3. Connect Neon to your Vercel project via the official Neon Marketplace integration so `DATABASE_URL` (pooled) and `DATABASE_URL_UNPOOLED` (direct) are injected automatically.
4. Set `USE_SQLITE_LOCAL=false`, `DEBUG=false`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `BACKEND_URL`, `NEXT_PUBLIC_API_URL`, and `NEXT_PUBLIC_WS_URL` in Vercel environment variables.
5. Run migrations against `DATABASE_URL_UNPOOLED` before first traffic.

## College LAN Mode
Run `docker compose up -d db` (or `--profile realtime` to include Redis 7 for multi-instance WebSocket fan-out) and point `DATABASE_URL` to the local PostgreSQL instance. Follow a single authoritative writer policy (cloud OR campus LAN).
