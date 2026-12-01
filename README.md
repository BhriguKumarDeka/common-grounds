# Common Grounds

A local-first digital platform for collective problem-solving, structured civic challenges, and cross-functional community collaboration.

![Common Grounds landing page preview](static/github/github-hero2.png)

---

## Technical Stack Overview

| Component | Implementation | Description |
| :--- | :--- | :--- |
| Backend | Django 5.1 (Python 3.13) | Modular monolithic architecture partitioned into domain apps (`accounts`, `social`, `geography`, `taxonomy`, `reports`, `moderation`, `challenges`, `initiatives`, `authorities`, `collaboration`). |
| Database | PostgreSQL 16 / SQLite | Primary relational storage with PostgreSQL full-text search and trigram indexing. SQLite supported for standalone local testing. |
| Authentication | Django Auth (`accounts.User`) | Custom user model with unique email credentials, UUID public references, and pseudonymous display handles for citizen privacy. |
| Geographic Mapping | Leaflet + OpenStreetMap / CartoDB | Free open-source map engine with zero API key dependencies. Interactive pin picker for post creation, live neighbourhood radar map, and mini card map previews with automatic Dark/Light tile switching. |
| UI Architecture | 3-Column Community Hub | Reddit/Twitter-inspired desktop layout: Left column for locality and domain navigation, Center column for quick composer and active feed stream, Right column for live civic map radar and skill opportunities. |
| Dark / Light Theme | Custom Fogmorphism Engine | System preference auto-detection with instant toggle (`window.themeManager`), low surface-background contrast deltas, soft shadows, and translucent blurred surfaces. |
| Frontend Interactivity | HTMX 2.0 | Partial DOM swapping for real-time duplicate checks, live stream filtering, endorsements, Kanban status transitions, and modal workflows without a client-side SPA. |
| Client UI State | Alpine.js 3.14 | Lightweight reactive state for multi-step report intake wizards, mobile navigation menus, inline map preview drawers, and modal dialogs. |
| Styling | Tailwind CSS v4 (`@tailwindcss/vite`) | CSS-first configuration using `@tailwindcss/vite` plugin without legacy config files. |
| Motion & Transitions | Motion JavaScript + GSAP 3 + View Transitions | Motion powers landing-page reveals and user-controlled photo transitions; GSAP remains for existing workspace interactions. |
| Asset Bundler | Vite 6 + `django-vite` | Dual-mode asset pipeline: serves precompiled static assets by default and supports instant HMR via Vite dev server when configured. |
| Local Production WSGI | Waitress + WhiteNoise | Native multi-threaded Windows WSGI runner with Brotli/Gzip static asset compression and hashed cache headers. |
| Containerization | Docker & Docker Compose | Multi-stage Dockerfile (Node asset builder + Python runtime) with isolated PostgreSQL service. |

---

## Architecture and Directory Structure

For the current technical design, see [ARCHITECTURE.md](ARCHITECTURE.md). The product direction, trust and safety principles, and staged V2 roadmap are in [docs/ARCHITECTURE_V2.md](docs/ARCHITECTURE_V2.md).

```text
common-grounds/
├── apps/
│   ├── accounts/          # User model, profiles, skills, authentication views
│   ├── geography/         # Hierarchical locality taxonomy (Country -> City -> Ward)
│   ├── taxonomy/          # Problem domain categories and discovery tags
│   ├── reports/           # ProblemReport, ReportEvidence, ReportRelation models & wizard
│   ├── challenges/        # Challenge briefs, contribution needs, milestones, outcomes
│   ├── initiatives/       # Independently led workstreams under a challenge
│   ├── authorities/       # Verified institutional accounts and public responses
│   ├── collaboration/     # Solution proposals, working teams, Kanban task management
│   ├── moderation/        # Moderation queues, case review workflows, audit logging
│   ├── social/            # Community feed, posts, comments, and membership
│   └── public/            # 3-column feed hub, map marker API, participation guide
├── config/
│   ├── settings/
│   │   ├── base.py        # Shared configuration, app registry, storage backends
│   │   ├── development.py # Development overrides (DEBUG=True)
│   │   └── production.py  # Production overrides (DEBUG=False, security headers)
│   ├── asgi.py
│   ├── wsgi.py
│   └── urls.py            # Global URL routing
├── frontend/
│   ├── src/
│   │   ├── css/main.css   # Tailwind v4, fogmorphism tokens, and Leaflet dark/light styles
│   │   └── js/
│   │       ├── main.js    # Entry point initializing Alpine, HTMX, ThemeManager, and motion
│   │       ├── map.js     # Leaflet map helpers: Radar overview, Pin picker, Mini card map
│   │       ├── transitions.js # HTMX lifecycle integration with View Transitions API
│   │       └── animations.js  # Motion landing animations and GSAP workspace effects
│   └── package.json
├── templates/             # Server-rendered Django templates and partials
├── static/                # Uncompiled static assets and Vite build targets (static/dist/)
├── staticfiles/           # WhiteNoise collected and post-processed assets
├── tests/                 # Automated test suite using pytest-django
├── Dockerfile             # Multi-stage container definition
├── docker-compose.yml     # Container orchestration for Django and PostgreSQL
├── run_local_prod.py      # Standalone Waitress WSGI runner for Windows
├── manage.py
└── vite.config.js
```

---

## Setup and Installation

### Prerequisites

- Python 3.13+
- Node.js 22+ and npm
- PostgreSQL 16+ (or use Docker / SQLite fallback)

### Native Setup (Windows)

#### 1. Clone and Configure Environment

```powershell
git clone <repository-url>
cd common-grounds

# Create and activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install Python requirements
pip install -r requirements.txt

# Install Node dependencies
npm install

# Initialize environment configuration
copy .env.example .env
```

For moderator assisted duplicate suggestions, set `GROQ_API_KEY` in `.env`. The key is optional; moderators can still group reports manually. AI suggestions are advisory and never change report status or visibility.

#### 2. Database Migrations and Demonstration Seed

```powershell
# Apply schema migrations
python manage.py migrate

# Populate sample demonstration data (Hauz Khas Park Lighting scenario with coordinates)
python manage.py seed_demo_data
```

---

## Development Workflow

### Standard Mode (Using Precompiled Assets)

By default, `DJANGO_VITE_DEV_MODE=False` in `.env`. Precompiled assets in `static/dist/` are served directly by Django:

```powershell
# Compile frontend assets once
npm run build

# Start Django development server
python manage.py runserver
```

Navigate to `http://127.0.0.1:8000`.

### Live HMR Mode (Vite Development Server)

When actively developing frontend components with Hot Module Replacement:

1. Update `.env`:
   ```ini
   DJANGO_VITE_DEV_MODE=True
   ```

2. Start the Vite development server in Terminal 1:
   ```powershell
   npm run dev
   ```

3. Start the Django development server in Terminal 2:
   ```powershell
   python manage.py runserver
   ```

Vite serves live modules from `http://localhost:5173/static/dist/` with instant style updates.

---

## Local Production Deployment

To run in production mode with `DEBUG=False` and WhiteNoise static asset serving:

```powershell
# 1. Compile frontend bundles
npm run build

# 2. Collect and compress static assets
python manage.py collectstatic --noinput

# 3. Launch production WSGI runner (Waitress)
python run_local_prod.py
```

The application runs on `http://127.0.0.1:8000`.

---

## Containerized Deployment (Docker)

To run the complete application stack inside isolated containers:

```bash
# Build and start PostgreSQL and Django web services
docker compose up --build

# Run migrations and seed data in container
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo_data
```

---

## Test Accounts

The `seed_demo_data` command generates accounts for verifying role-based workflows:

| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| Moderator | `moderator@commongrounds.local` | `pass1234` | Report intake triage, clarification requests, linking, audit log access |
| Appeal reviewer | `reviewer@commongrounds.local` | `pass1234` | Independent review of appealed report decisions |
| Challenge Steward | `steward@commongrounds.local` | `pass1234` | Challenge stage management, proposal evaluations, team coordination |
| Resident / Citizen | `resident@commongrounds.local` | `pass1234` | Observation submission, proposal authoring, task execution |
| Student volunteer | `student@commongrounds.local` | `pass1234` | Field observations, evidence gathering, initiative participation |

These credentials are for local demo use only. The login page shows role buttons when `DEMO_MODE=True`; each button fills the sign-in form and never submits it automatically.

---

## Testing

Run the automated test suite with pytest:

```powershell
pytest
```

Tests validate user authentication, privacy pseudonym generation, report lifecycle states, challenge stage transitions, team membership permissions, moderation audit events, and map marker endpoints..
