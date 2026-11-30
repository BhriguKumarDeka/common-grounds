# Common Grounds: System Architecture and Technical Specification

---

## 1. Project Purpose

### 1.1 The Civic Problem
Modern municipal feedback loops are broken. Civic interaction across urban centers typically suffers from three fundamental failure modes:

1. **Unstructured Grievance Redressal:** Citizens report complaints to municipal portals or social media feeds. These platforms act as black holes: issues lack verification, structured technical boundaries, or reproducible documentation, degenerating into noisy comment threads without accountability.
2. **Disconnected Community Expertise:** Skilled local residents—civil engineers, urban planners, software developers, environmental researchers, and active community organizers—possess the knowledge to solve neighborhood problems but lack a shared operational medium to assemble, debate feasibility, and coordinate with municipal stakeholders.
3. **Absence of Accountability & Continuity:** Most citizen initiatives dissolve once an initial report is lodged. There is rarely an open record tracking whether an intervention was completed, verified by field measurements, or abandoned.

### 1.2 The Platform Mission
**Common Grounds** is a local-first civic collaboration platform designed to convert raw neighborhood observations into verified, structured, community-driven civic challenges. 

Instead of serving as a complaint board or travel guide, Common Grounds functions as an open civic workbench. It combines structured intake, decentralized problem clustering, multidisciplinary team assembly, threaded technical deliberations, and transparent Impact Receipts to establish continuous civic problem-solving.

---

## 2. Core Operational Architecture

```mermaid
flowchart TD
    subgraph Intake["1. Intake & Signal Detection"]
        R[Citizen Observation] -->|Geotag & Evidence| V[Duplicate Detection]
        V -->|New Observation| PR[Problem Report]
        V -->|Existing Node| ED[Report Endorsement]
    end

    subgraph Triage["2. Moderation & Synthesis"]
        PR --> MQ[Moderation Queue]
        MQ -->|Validate & Corroborate| CH[Synthesize Challenge]
        MQ -->|Clarification Needed| CQ[Request Details]
    end

    subgraph Deliberation["3. Deliberation & Team Assembly"]
        CH --> TH[Forum Deliberations]
        CH --> TM[Team Formation]
        TM --> SP[Solution Proposals]
        TM --> KB[Kanban Task Engine]
    end

    subgraph Delivery["4. Execution & Verification"]
        KB --> ML[Milestone Audit]
        ML --> IR[Verified Impact Receipt]
        IR --> AR[Archival & Municipal Record]
    end
```

The system operates across four coordinated phases:

### Phase 1: Observation & Intake
Citizens submit localized observations with geolocation markers (lat/long coordinates), visual evidence, affected community demographic tags, and severity levels. An automated spatial and semantic check prevents duplicate fragmentations by suggesting existing nearby reports.

### Phase 2: Moderation, Triage, and Synthesis
Civic moderators and municipal stewards evaluate raw reports. Rather than passing raw tickets directly to contractors, moderators aggregate related reports into a coherent **Challenge**. The challenge defines:
* A concrete problem statement.
* A contextualized background.
* Explicit **In-Scope** and **Out-of-Scope** boundaries to prevent feature creep and bureaucratic stalls.
* Measurable desired outcomes.

### Phase 3: Deliberation and Working Group Assembly
Once published, a challenge unlocks collaboration tools:
* **Threaded Deliberations:** Technical discourse threads for field measurements, vendor sourcing, and methodology debates.
* **Contribution Needs:** Structured calls for specific domain expertise (e.g., *Photometric Surveyor*, *Legal Advisor*, *Field Volunteer*).
* **Self-Organizing Teams:** Community members submit solution proposals. Selected proposals establish autonomous working teams equipped with task boards.

### Phase 4: Field Execution & Impact Receipts
Teams execute tasks against ordered milestones. Upon project completion, the accountable steward submits a public **Impact Receipt** documenting:
* The approach deployed.
* Quantitative and qualitative metrics achieved.
* Operational constraints encountered.
* Future recommendations for municipal handoff.

### Privacy by Design & Pseudonymity
To safeguard citizens from retaliation when reporting public safety hazards or governance oversights:
* Real identity information (legal names, contact emails) is strictly isolated behind access controls.
* All public feed events, forum discussions, and proposals render with deterministic pseudonymous public handles (`get_public_name()`).
* Database primary keys are shielded externally behind randomly generated UUIDv4 public references.

---

## 3. Information Architecture (IA)

### 3.1 Domain Model Entity-Relationship Diagram

```mermaid
erDiagram
    LOCALITY ||--o{ LOCALITY : contains
    LOCALITY ||--o{ PROBLEM_REPORT : scopes
    LOCALITY ||--o{ CHALLENGE : scopes

    CATEGORY ||--o{ PROBLEM_REPORT : classifies
    CATEGORY ||--o{ CHALLENGE : classifies

    USER ||--o{ PROBLEM_REPORT : submits
    USER ||--o{ CHALLENGE : stewards
    USER ||--o{ DISCUSSION_THREAD : authors
    USER ||--o{ COMMENT : writes
    USER ||--o{ SOLUTION_PROPOSAL : authors
    USER ||--o{ TEAM_MEMBERSHIP : joins
    USER ||--o{ TEAM_TASK : assigned

    PROBLEM_REPORT ||--o{ REPORT_EVIDENCE : contains
    PROBLEM_REPORT ||--o{ MODERATION_CASE : generates
    PROBLEM_REPORT ||--o{ DISCUSSION_THREAD : anchors

    CHALLENGE ||--o{ CHALLENGE_NEED : requires
    CHALLENGE ||--o{ MILESTONE : tracks
    CHALLENGE ||--o{ CHALLENGE_UPDATE : posts
    CHALLENGE ||--o{ SOLUTION_PROPOSAL : receives
    CHALLENGE ||--o{ TEAM : spawns
    CHALLENGE ||--o{ DISCUSSION_THREAD : hosts
    CHALLENGE ||--o| OUTCOME_REPORT : concludes

    TEAM ||--o{ TEAM_MEMBERSHIP : includes
    TEAM ||--o{ TEAM_TASK : manages

    DISCUSSION_THREAD ||--o{ COMMENT : contains
    COMMENT ||--o{ COMMENT : replies
```

### 3.2 Core Model Responsibilities

| Application | Primary Models | Architectural Role |
| :--- | :--- | :--- |
| `apps.accounts` | `User`, `UserProfile`, `Skill`, `Language` | Manages auth credentials, public pseudonyms, verified skill profiles, and privacy configurations. |
| `apps.geography` | `Locality` | Hierarchical recursive adjacency tree (`Country -> State -> City -> District/Ward`) enforcing spatial data partitioning. |
| `apps.taxonomy` | `Category`, `Tag` | Normalized classification matrix for problem domains (Infrastructure, Environment, Mobility, Sanitation). |
| `apps.reports` | `ProblemReport`, `ReportEvidence`, `ReportRelation`, `ReportFolder` | Resident intake and evidence model. Moderator folders group related reports without merging records or changing report status/visibility. |
| `apps.moderation` | `ModerationCase`, `ModerationAction`, `AuditEvent` | Audit-trailed triage queue. Optional moderator-triggered Groq matching suggests candidate duplicates; moderators confirm any grouping. |
| `apps.challenges` | `Challenge`, `ChallengeNeed`, `Milestone`, `ChallengeUpdate`, `OutcomeReport` | The core civic ledger. Manages lifecycle stages (`draft`, `intake`, `open`, `review`, `pilot`, `eval`, `closed`), milestones, and final receipts. |
| `apps.collaboration` | `SolutionProposal`, `Team`, `TeamMembership`, `TeamTask`, `DiscussionThread`, `Comment` | Coordination and forum layer. Powers multidisciplinary working groups, role capacity, Kanban boards, and nested deliberation trees. |
| `apps.public` | View Controller Only | Aggregates feeds, spatial map APIs, public landing transitions, and onboarding guides. |

### 3.3 Spatial Navigation & View Hierarchy

The user interface follows a dense, full-width 3-column operational layout modeled after modern high-density dashboards:

```text
+---------------------------------------------------------------------------------------------------+
| Top Navigation: Logo | Community Feed | Challenges | Forum | How It Works | Guidelines | Profile/Auth |
+---------------------------------------------------------------------------------------------------+
| LEFT COLUMN (3 cols)      | CENTER COLUMN (6 cols)                | RIGHT COLUMN (3 cols)         |
| - Locality Picker         | - Quick Issue Intake Drawer           | - Local Civic Radar (Map)     |
| - Stream Selectors:       |   (Title, Coordinates, Photo upload)  | - Active Neighborhood Stewards|
|   * All Observations      | - Active Stream Feed:                 | - High-Priority Skill Needs   |
|   * Problem Reports       |   * Report Cards + Mini Map Drawers   | - System Status & Counters    |
|   * Open Challenges       |   * Challenge Cards + Need Chips      |                               |
|   * Verified Outcomes     |   * Thread Previews & Counters        |                               |
| - Domain Category Badges  | - HTMX Real-Time Target Container     |                               |
| - Theme Toggle (Dark/Light)                                                                       |
+---------------------------------------------------------------------------------------------------+
```

---

## 4. Technical Stack

| Tier | Component | Technology | Rationale |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | Application Server | **Django 5.1 (Python 3.13)** | Secure, battle-tested modular monolith providing robust ORM capabilities, mature session/auth security, strict data modeling, and rapid query handling. |
| **Relational Database** | Primary Datastore | **PostgreSQL 16** (SQLite for local testing) | Native relational integrity, JSONB support for unstructured evidence payloads, and full-text search indexing across challenges. |
| **Server-Driven Dynamic UI** | DOM Manipulation | **HTMX 2.0** | Eliminates single-page-app (SPA) state synchronization overhead. Powers live filtering, inline forms, upvoting, and task board status updates via targeted server HTML partials. |
| **Client Interaction State** | Reactive Primitives | **Alpine.js 3.14** | Lightweight reactive state for non-network UI: modal dialogs, coordinate pickup bindings, image preview buffers, and collapsible accordions. |
| **CSS Architecture** | Styling System | **Tailwind CSS v4** (`@tailwindcss/vite`) | CSS-first compilation pipeline. Enforces strict monochrome contrast tokens (`#09090b` dark ground, `#121215` card surface, `#fafafa` light ground) without external theme drift. |
| **GIS & Interactive Maps** | Mapping Engine | **Leaflet 1.9 + Carto Basemaps** | Open-source, zero-dependency GIS interface. Utilizes Carto Dark Matter and Positron raster tiles with custom SVG coordinate markers. |
| **Motion & Transitions** | Interaction Choreography | **Motion JavaScript + GSAP 3 + View Transitions** | Motion powers landing-page reveals and user-controlled photo transitions; GSAP remains for workspace interactions and HTMX page transitions. |
| **Asset Pipeline** | Module Bundler | **Vite 6 + django-vite** | Instant Hot Module Replacement (HMR) during frontend iteration, compiling down to immutable, cache-busted production assets (`static/dist/`). |
| **Production Server** | WSGI Runner | **Waitress + WhiteNoise** | Multi-threaded native WSGI execution for local and on-premise production deployments. WhiteNoise handles automated Gzip/Brotli static file caching. |
| **Containerization** | Infrastructure | **Docker & Docker Compose** | Multi-stage container builds ensuring parity between local development and cloud production. |

---

## 5. How Django Is Used in Common Grounds

Django acts as the central authority and orchestrator across the entire system. Instead of reducing Django to a dumb JSON API, the platform leverages the full depth of Django's server-rendered monolithic architecture combined with modern hypermedia patterns.

```text
[Browser / Client]
       |
       | HTTP Request (HX-Request / Standard GET)
       v
[Django Middleware Pipeline]
  - Security, Session, CSRF, Authentication
  - Dynamic Context Injection (Theme, Active Locality)
       |
       v
[URL Dispatcher & View Layer (apps/*/views.py)]
  - Evaluates Request Origin & Headers (HX-Target, HX-Boosted)
  - Role-Based Access Control (@login_required, Staff/Steward checks)
       |
       +-----------------------------------+
       |                                   |
       v                                   v
[Django ORM Layer]                 [Template Rendering Engine]
  - QuerySet optimization            - Full Page Template (base.html)
  - Select / Prefetch Related        - OR Partial Fragment (partials/*.html)
  - Transaction Management                 |
       |                                   |
       +-----------------+-----------------+
                         |
                         v HTML Response
                 [Client DOM Swap]
```

### 5.1 Domain-Driven Modular App Hierarchy
The codebase avoids monolithic bloat by segmenting functional boundaries into self-contained Django applications under `apps/`:

* **Loose Coupling via Foreign Keys:** Applications communicate through explicit relational contracts (e.g., `apps.collaboration` models reference `challenges.Challenge` and `reports.ProblemReport` without circular dependencies).
* **Decoupled Migrations:** Each domain owns its schema lifecycle, migrations, and model managers independently.

### 5.2 Dual-Mode Template Rendering (Hypermedia Architecture)
A major architectural feature in Common Grounds is how Django handles **HTMX request routing without route duplication**:

1. **Boosted Navigational Requests:** When a user navigates between pages, HTMX sends `HX-Request: true` with `HX-Boosted: true`. Django identifies that the user expects a full document update and renders the complete page through `templates/base.html`, invoking browser View Transitions.
2. **Scoped Component Updates:** When interacting with sub-components (such as category filters, task state drops, or comment postings), the request includes `HX-Target: <id>`. Django intercepts this and bypasses the main layout, rendering *only* the specific partial template:

```python
# apps/challenges/views.py
def explore_challenges_view(request):
    challenges = Challenge.objects.select_related("category", "locality", "steward")
    
    # Filter handling...
    context = {"challenges": challenges, "categories": categories}

    # Only return the inner grid partial when specifically targeted by an in-page filter
    if request.headers.get("HX-Target") == "challenge-grid-container" and not request.headers.get("HX-Boosted"):
        return render(request, "challenges/partials/challenge_grid.html", context)

    # Standard navigation renders the complete page container with header and filters
    return render(request, "challenges/explore.html", context)
```

This pattern preserves full SEO compatibility and direct link access while delivering a snappy, sub-50ms reactive feel on dynamic interactions.

### 5.3 Django ORM as the Authoritative State Machine
The database layer enforces business invariants directly in Python and SQL:

* **Relational Enums:** Strict lifecycle transitions are backed by Django `models.TextChoices` (e.g., `ProblemReport.Status`, `Challenge.Stage`, `TeamTask.Status`), eliminating unstructured string collisions.
* **Query Performance Optimizations:** View logic utilizes `select_related()` for one-to-one and foreign-key joins (`steward`, `category`, `locality`) and `prefetch_related()` for multi-tier sets (`endorsements`, `contribution_needs__required_skills`, `comments__replies__author`). This confines database queries to 2-3 per request, avoiding N+1 performance bottlenecks.
* **Atomic Transactions:** Complex status escalations—such as converting a moderated Problem Report into an active Challenge—are wrapped in `django.db.transaction.atomic()` to guarantee that audit logs, case status updates, and challenge records commit as an indivisible unit.

### 5.4 Custom Authentication, Profiles & Privacy Layer
The platform swaps out Django's default user model with a custom `accounts.User` inherited from `AbstractUser`:

* **Credential Normalization:** Email replaces username as the unique identification credential.
* **Pseudonym Generation:** The model provides a deterministic method `get_public_name()` that evaluates citizen privacy preferences, preventing inadvertent exposure of private emails or full names on public ledgers.
* **Signal Verification:** Tracks verification tiers (`is_verified_resident`, `is_moderator`) to govern access to moderation queues and steward toolsets.

### 5.5 Recursive Threading & Forum Architecture
The deliberation forum leverages a recursive self-referential foreign key in Django:

```python
# apps/collaboration/models.py
class Comment(models.Model):
    thread = models.ForeignKey(DiscussionThread, on_delete=models.CASCADE, related_name="comments")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    content = models.TextField()
    upvotes = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="upvoted_comments")
    created_at = models.DateTimeField(auto_now_add=True)
```

Django renders this tree recursively using partial template inclusion (`templates/collaboration/partials/comment_card.html`), giving the community a familiar Reddit- or Hacker News-style discussion thread with zero client-side JavaScript framework overhead.

### 5.6 Automated Testing & Verification
The platform relies on `pytest-django` to enforce operational integrity:
* Verifies custom authentication, pseudonymity filters, and password security.
* Tests the complete civic lifecycle from report intake and endorsement through moderation triage.
* Asserts challenge milestone progression, team task creation, and proposal evaluation.
* Confirms HTMX boost safety across explore views, ensuring partial rendering never causes layout collapse.
* Validates forum thread initialization, recursive comment creation, and upvoting toggles.

---

## 6. Directory and Module Organization

```text
common-grounds/
├── apps/
│   ├── accounts/          # Identity, auth, profile settings, and privacy pseudonyms
│   ├── geography/         # Hierarchical locality engine (Country -> State -> City -> District)
│   ├── taxonomy/          # Category classification and discovery tags
│   ├── reports/           # Resident observation intake, geotagging, duplicate matching
│   ├── challenges/        # Structured civic briefs, needs, milestones, and impact receipts
│   ├── collaboration/     # Forum discussions, threaded comments, teams, and task Kanban
│   ├── moderation/        # Triage queues, report resolution, and audit logging
│   └── public/            # Community hub, landing page, and GIS marker APIs
├── config/
│   ├── settings/          # Environment-split settings (base, development, production)
│   ├── urls.py            # Global routing table
│   ├── asgi.py            # ASGI application hook
│   └── wsgi.py            # WSGI application hook
├── frontend/
│   ├── src/
│   │   ├── css/main.css   # Tailwind v4, fogmorphism tokens, custom scrollbars, and Leaflet
│   │   └── js/            # ThemeManager, Leaflet controllers, Alpine & HTMX bindings
│   └── package.json       # Node dependency manifest
├── static/                # Source static files and compiled Vite targets (static/dist/)
├── staticfiles/           # WhiteNoise distribution cache
├── templates/             # Server-side HTML templates partitioned by app domain
├── tests/                 # Automated pytest-django test suite
├── Dockerfile             # Multi-stage production container configuration
├── docker-compose.yml     # Local orchestration for PostgreSQL and web server
├── manage.py              # Django management entrypoint
├── run_local_prod.py      # Multi-threaded local production runner (Waitress)
└── vite.config.js         # Vite asset compilation config
```
# Privacy and account access

- Formal problem reports are private to their submitter and reviewers while pending. Only accepted or linked reports enter shared feeds, maps, and report discussions.
- Report photos and evidence are stored under `PRIVATE_MEDIA_ROOT` and served through `/reports/private-file/`, which checks the report's visibility and viewer. Keep this directory outside any public static or media server mapping and preserve it across deployments.
- Profile photos are public only when the member has a public profile. Avatar defaults use a stable DiceBear seed; its hosted HTTP API is intended for non-commercial use and has rate limits. A self-hosted API is the production option if availability or commercial licensing requires it.
- Role access is account-based. Signup creates a resident account; moderators are provisioned by staff. Local demo role buttons appear only with `DEBUG=True` and require the seeded demo accounts.
