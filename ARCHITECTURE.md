# Common Grounds: System Architecture and Technical Specification

**Architecture Version:** 2.0 (Consolidated Information Flow Architecture)

---

## 1. Project Purpose

### 1.1 The Civic Problem
Modern municipal feedback loops are broken. Civic interaction across urban centers typically suffers from three fundamental failure modes:

1. **Unstructured Grievance Redressal:** Citizens report complaints to municipal portals or social media feeds. Issues lack verification, structured scope boundaries, and chain-of-custody records, degrading into unactionable comment threads.
2. **Disconnected Community Expertise:** Skilled residents — civil engineers, hydrologists, urban planners, teachers, and active volunteers — possess local expertise but lack a trusted workbench to assemble, collaborate, and coordinate with municipal bodies.
3. **Absence of Accountability & Continuity:** Neighborhood efforts rarely leave behind verifiable public proof showing whether an intervention actually succeeded or was independently checked.

### 1.2 The Platform Mission
**Common Grounds** is a privacy-first, modular civic collaboration platform designed to transform local observations into verified public impact across five interconnected functional layers:

1. **User Interaction Layer:** Pseudonym-safe registration, profiles with readiness dial & verification badges, social feed, local communities, discovery, and interactive neighborhood radar maps.
2. **Civic Reporting Layer:** Privacy-isolated problem submission, EXIF-stripped private evidence storage (`PRIVATE_MEDIA_ROOT`), addendums, duplicate linking, community moderation, and green-flag verification.
3. **Collaboration Layer:** Structured civic challenges, domain expertise needs, forum discussions, solution proposals, working teams, and task boards.
4. **Government Integration Layer:** Moderator-approved escalation of unresolved issues to verified Municipal Authorities & Departments, official public status updates, work orders, and completion submissions.
5. **Governance & Impact Layer:** Content safety flag triage with inline previews, appeal workflows, Platform Admin / SuperAdmin governance, immutable audit logs, community reviews, and public Impact Receipts.

---

## 2. Complete System-Level Flow (IFA v2.0)

```mermaid
flowchart TD
    subgraph Interaction["1. User Interaction Layer"]
        U[Resident / Expert / Volunteer] --> FEED[Social Feed & Communities]
        U --> RADAR[Neighbourhood Radar Map]
        FEED -->|Escalate observation| PR[ProblemReport]
    end

    subgraph Reporting["2. Civic Reporting Layer"]
        U -->|Direct submission| PR
        PR -->|EXIF-stripped private media| PRIV[(Private Media Vault)]
        PR --> MQ[Moderation Queue & Duplicate Check]
        MQ -->|Declined| AP[Appeal Review]
        MQ -->|Green-flagged| ACC[Accepted Report]
    end

    subgraph Collab["3. Collaboration Layer"]
        ACC -->|Synthesize or Link| CH[Civic Challenge]
        CH --> FOR[Forum Deliberations]
        CH --> PROP[Solution Proposals]
        PROP --> TM[Working Teams & Tasks]
    end

    subgraph Gov["4. Government Integration Layer"]
        ACC -->|High priority / Statutory| ESC[Authority Escalation]
        CH --> ESC
        ESC --> AUTH[Municipal Representative Hub]
        AUTH -->|Official progress & work evidence| COMP[Completion Submission]
    end

    subgraph Impact["5. Governance & Impact Layer"]
        COMP --> CREV[Community Reviews & Disputes]
        COMP --> VER[Independent Verification]
        VER -->|Zero self-verification| IR[Public Impact Receipt]
        FEED -->|Safety Flag| FLG[Safety Flags Preview & Triage]
        MOD[Moderators & SuperAdmin] --> AUD[(Immutable Audit Log)]
    end
```

### Privacy by Design, Pseudonymity & Governance Separation
* **Public Identity Protection:** Real email addresses stay strictly internal; public views display chosen `display_name` values or masked handles (`get_public_name()`).
* **Protected Evidence Vault:** Pending reports and private attachments are stored outside public static/media roots under `PRIVATE_MEDIA_ROOT` and served exclusively through view-level permission checks (`/reports/private-file/`). Images undergo metadata sanitization on upload.
* **Trust & Verification Badges:** Approved domain experts (`expert.png`), active volunteers (`volunteer.png`), community moderators (`moderator.png`), and verified municipal representatives (`government.png`) display visual emblem badges across feeds, steward lists, member profiles, and moderation views.
* **No Self-Verification & SuperAdmin Isolation:** Accountable submitters/representatives cannot verify their own completion evidence (`403 Forbidden`). SuperAdmin governance handles role grants, user lifecycle, authority verification, and platform telemetry while remaining isolated from public member directories and public search (`404` on member profiles).

---

## 3. Domain & Application Boundaries

Common Grounds is built as a **Django Modular Monolith** partitioned cleanly under `apps/`:

| Application | Primary Models | Architectural Responsibility |
| :--- | :--- | :--- |
| `apps.accounts` | `User`, `Profile`, `Skill`, `Language`, `Notification`, `Follow`, `VerificationRequest`, `ModeratorApplication` | Email-based auth, public pseudonyms, readiness meter, verification/moderator requests, guided onboarding tour triggers, and member discovery. |
| `apps.social` | `Community`, `CommunityMembership`, `Post`, `PostReaction`, `PostComment`, `PostBookmark` | Neighborhood groups (with creator moderation & removal tracking), feed posts, reactions, nested comments, bookmarks, and post-to-report escalation. |
| `apps.geography` | `Locality` | Hierarchical recursive adjacency tree (`Country -> State -> City -> Locality`) with centroid coordinates for the radar map. |
| `apps.taxonomy` | `Category`, `Tag` | Normalized civic domain categories and tags shared across reports, posts, and challenges. |
| `apps.reports` | `ProblemReport`, `ProblemReportAddendum`, `ReportEvidence`, `ReportEndorsement`, `ReportRelation`, `ReportFolder` | Privacy-first observation intake, immutable source snapshots with post-submission addendums, non-destructive folder grouping, and private media access control. |
| `apps.moderation` | `ModerationCase`, `ModerationAction`, `ReportAppeal`, `ModerationWorkUpdate`, `ModerationWorkResponse`, `ContentFlag`, `AuditEvent` | Report review queue, duplicate matching suggestions, non-creator appeal handling, inline-preview content safety flags (`flags_queue`), Platform Admin workbench, and append-only audit logs. |
| `apps.challenges` | `Challenge`, `ChallengeSource`, `ChallengeNeed`, `Milestone`, `ChallengeUpdate`, `OutcomeReport` | Reviewed civic problem briefs linking multiple source reports without destroying originals, resource needs, and staged milestones. |
| `apps.collaboration` | `DiscussionThread`, `Comment`, `CommentUpvote`, `SolutionProposal`, `Team`, `TeamMembership`, `TeamTask` | Challenge deliberations, proposals, team rosters, task tracking, and nested comment trees. |
| `apps.authorities` | `Authority`, `Department`, `InstitutionJurisdiction`, `AuthorityRepresentative`, `AuthorityCase`, `AuthorityProgress`, `AuthorityResponse`, `AuthorityDocument` | Administrator-verified municipal corporations/departments, escalated case tracking, official append-only updates, and work-order attachments. |
| `apps.impact` | `CompletionSubmission`, `CompletionEvidence`, `CommunityReview`, `ImpactReceipt` | Evidence-backed completion review, resident corroboration/dispute workflows, independent moderator certification, and permanent Impact Receipts. |
| `apps.public` | Views, context & `seed_demo_data` | Neighborhood feed, map marker APIs, universal platform search (`/search/`), guidelines, and `/healthz/` telemetry endpoint. |

---

## 4. UI Architecture & Navigation Model

* **Collapsible Navigation Rail (`templates/base.html`):** Persistent icon-first left rail with logo click (`or Ctrl+\`) expand/collapse state, top-level moderator links (**Moderation** case queue and **Safety flags** with live open count), role-gated Authority Hub & Platform Admin links, frosted Activity/Settings popovers, and a global `Ctrl/Cmd + K` Command Palette.
* **First-Time Guided Tour (`onboarding_tour.html`):** Auto-triggered once after new signup (`session` + `localStorage.cgTourSeen_v1`) and replayable anytime from Settings, `Ctrl+K`, or `My Work`.
* **Focused Community Feed (`templates/public/hub.html`):** Clean stream composer and category/status tabs paired directly with the right-hand **Neighbourhood radar** (integrated locality switcher + Leaflet map), Civic communities, **Community stewards** (with inline role badges), Skill opportunities, and Active teams.
* **Visual Token System (`frontend/src/css/main.css`):** Tailwind CSS v4 design tokens combining monochrome surfaces (`#FAFAFA` light / `#09090B` dark), `.cg-panel` tonal elevation, `.cg-btn-quiet` secondary pills, Common Grounds Blue (`#0094FC` / `#00BCFD`), Sunny Yellow (`#FFD426`), and signature 3D `.btn-warm` primary pill CTAs.

---

## 5. Technical Stack

| Tier | Technology | Purpose |
| :--- | :--- | :--- |
| **Backend** | Django 5.1 (Python 3.13) | Modular monolith views, ORM state machine, RBAC checks, and server-side rendering. |
| **Database** | PostgreSQL 16 (SQLite for pytest/local test settings) | Primary relational store with `select_related` / `prefetch_related` query optimization and atomic transactions. |
| **Dynamic UI** | HTMX 2.0 + Alpine.js 3.14 | Targeted HTML partial swaps (`HX-Target` / `HX-Boosted`), modals, tabs, and reactive state without SPA synchronization complexity. |
| **Styling & Assets** | Tailwind CSS v4 + Vite 6 + `django-vite` | Rapid utility compilation and hashed asset manifests under `static/dist/`. |
| **Maps** | Leaflet 1.9 + Carto Basemaps | Interactive locality radar and pin selection/inspection. |
| **Serving** | Waitress + WhiteNoise in Docker Compose | Production WSGI execution with compressed static asset delivery. |
| **Verification** | `pytest-django` | End-to-end automated suite covering core reporting, security boundaries, RBAC, IFA v2 workflows, and UI flows. |

---

## 6. Directory Structure

```text
common-grounds/
├── apps/
│   ├── accounts/          # Identity, pseudonyms, profiles, notifications, badges, applications
│   ├── authorities/       # Verified municipal institutions, escalations, official responses
│   ├── challenges/        # Structured civic briefs, source links, needs, milestones, outcomes
│   ├── collaboration/     # Forum discussions, proposals, teams, memberships, tasks
│   ├── geography/         # Hierarchical locality model with coordinates
│   ├── impact/            # Completion submissions, reviews, disputes, Impact Receipts
│   ├── moderation/        # Triage queue, appeals, safety flags preview, platform admin, audit log
│   ├── public/            # Feed, map marker APIs, universal search, seeded demo command, healthz
│   ├── reports/           # Private problem reports, addendums, evidence, duplicate grouping
│   ├── social/            # Communities, feed posts, reactions, comments, bookmarks
│   └── taxonomy/          # Categories & tags
├── config/
│   ├── settings/          # Split base, development, production, test settings
│   ├── context_processors.py # Notifications, open flags count, onboarding tour state
│   └── urls.py            # Root URL routing
├── frontend/src/          # CSS tokens (main.css) & JS controllers
├── static/                # Brand marks, custom badges, curated imagery, dist bundle (gitignored)
├── templates/             # App-partitioned Django + HTMX + Alpine templates
├── tests/                 # Automated pytest-django workflow & security suites
├── Dockerfile
└── docker-compose.yml
```
