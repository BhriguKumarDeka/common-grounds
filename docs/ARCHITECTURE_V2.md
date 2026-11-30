# Common Grounds: Product and Architecture Direction

**Status:** Working direction for the existing project. This document separates capabilities already in the codebase from proposed work; roadmap items are not product promises.

## Product direction

Common Grounds helps people move from a local observation to coordinated, accountable civic work. It combines a community feed with a structured process for reviewing reports, organizing challenges, collaborating on practical work, and recording outcomes.

The product is a **Django modular monolith**. Keep server-rendered pages and HTMX as the default. Add infrastructure or new domain apps only when a specific product need justifies the operational cost.

## Core principles

1. **Separate conversation, observation, and action.** A social post is not automatically a formal report. A `ProblemReport` preserves the original observation. A `Challenge` is a reviewed brief with scope, a steward, and a defined outcome. A challenge may link to many source reports through `ChallengeSource`.
2. **Keep the source record.** Similar reports may be suggested or grouped for review; they are not silently merged, deleted, or treated as proof of one another.
3. **Popularity is not validation or urgency.** Support counts describe expressed interest only. They do not verify a claim or determine whether a low-support, high-risk issue receives review.
4. **Make consequential decisions explainable.** Human review records a reason and an audit action. Similarity tools provide suggestions only. No automated system may accept, reject, suppress, or merge a report.
5. **Use privacy by default.** Public pseudonyms do not mean anonymity. Collect only needed personal and location data; keep uploaded evidence private unless its owner has clearly chosen public visibility. Do not expose exact residential locations or sensitive evidence in feeds or maps.
6. **Show what is known and what is not.** Outcomes should record evidence, limitations, unresolved issues, and next steps. Publication of an outcome is not the same as independent verification.
7. **Keep the platform's role clear.** Common Grounds is not an emergency service, public authority, or substitute for statutory reporting channels.

## Domain flow

```mermaid
flowchart LR
    P[Community post] -->|optional escalation| R[ProblemReport]
    O[Direct observation] --> R
    R --> H[Human review]
    H -->|clarification or decision with reason| R
    R -->|related reports stay distinct| F[Moderator grouping]
    R -->|reviewed source| C[Challenge]
    F --> C
    C --> D[Discussion and proposals]
    D --> T[Teams and tasks]
    T --> M[Milestones and progress]
    M --> OR[Outcome report]
```

The feed links to the underlying report, challenge, or post rather than becoming a second source of truth. A report can be accepted for challenge consideration without a challenge existing yet. A challenge can be useful even when it has few supporting reports.

## Current application boundaries

| App | Responsibility |
| --- | --- |
| `accounts` | Authentication, public pseudonyms, profiles, notifications, and follows. |
| `social` | Communities, posts, comments, and optional escalation of a post into a report. |
| `reports` | Original observations, evidence, report status, relations, and private report storage. |
| `moderation` | Human review, reasons, audit events, and non-destructive report grouping. |
| `challenges` | Reviewed work briefs, source-report links, needs, milestones, updates, and outcome reports. |
| `initiatives` | Separate workstreams under a challenge, assigned teams, status history, team-reported outcomes, and independent review decisions. |
| `authorities` | Administrator-verified institutions and representatives, plus append-only public responses on challenges. |
| `collaboration` | Discussions, proposals, teams, memberships, and tasks attached to civic work. |
| `geography` / `taxonomy` | Locality and issue classification. |
| `public` | Feed, maps, discovery, and public guidance. |

Keep these boundaries in the existing apps. Do not split models into many files or create new apps just to match a proposed directory tree.

## Review, visibility, and safety rules

- Pending reports and restricted evidence are visible only to the submitter and authorized reviewers.
- A report becoming public must not change the visibility selected for its evidence. Check evidence-level visibility before serving any file, even when the same file is also attached as the report image.
- Every accept, clarification request, or decline records a reason. Internal notes stay private; public-facing decisions do not reveal them.
- A submitter can appeal a decline. A different moderator must review the appeal; reopening returns the report to the queue without auto-accepting it.
- Report support is a community signal. It must not be labelled as verification, consensus, or proof.
- Exact report pins are private by default and require an explicit opt-in before appearing on public maps. Evidence is similarly private by default; the report submitter controls whether an uploaded image may be shown publicly after acceptance.
- Images attached to formal reports are re-encoded before storage to strip camera metadata. Public feed cards check evidence-level visibility before displaying a file.
- Location and image metadata need the same privacy treatment as written report content.

## Capabilities added for this direction

- **Priority assessment:** Human-set severity, impact, urgency, and evidence-confidence factors are shown with their weights and a public rationale. Support counts remain separate. An urgent-review override has its own required reason and is independent of popularity.
- **Initiatives:** Challenges can be split into separately led efforts with assigned teams, progress updates, and a result/limitations/next-steps record. Existing challenge-level milestones and outcomes remain valid.
- **Outcome verification:** Challenge and initiative outcome records distinguish an unverified completion claim from evidence review, community corroboration, independent verification, and a dispute. A steward cannot certify their own challenge or initiative.
- **Authority participation:** Only institutions and representatives verified by platform administrators can publish official challenge responses. Responses are append-only; corrections are new records. This is manual verification, not an external government integration.

## What should wait

Moderator elections remain a proposal only. Do not implement ballots until locality, eligibility, conflicts of interest, terms, appeals, coercion, ballot secrecy, and independent audit are agreed. Do not invent cryptographic voting.

Other ideas remain future options, not immediate dependencies:

- **Authority integrations:** Do not claim connection to or endorsement by government bodies. Manual verification labels only the account managed on this site.
- **Reputation:** Do not rank residents or restrict reporting, discussion, or participation using a composite score. Record concrete contributions only if there is a clear consent and correction policy.
- **PostGIS, Redis, Celery, WebSockets, external search, and object storage:** Add each only against measured spatial, throughput, latency, search, or media requirements. Preserve private evidence access controls through any storage migration.
- **Microservices and blockchain:** Not justified for the current product or scale.

## Delivery roadmap

### Foundation: make today's flow trustworthy

The foundation now distinguishes posts, reviewed reports, challenges, initiatives, authority responses, and outcomes. It preserves source reports and evidence permissions, supports appeals, explains priority factors, and requires explicit consent before publishing exact report pins or evidence images.

### Accountability: close remaining review gaps

Add resident-visible report status history, a correction route for inaccurate public records, moderator conflict disclosures, abuse reporting and rate limits, and explicit rules for reopening a challenge. Make outcome evidence and limitations easy to inspect. Threat-model uploads, location privacy, access controls, account recovery, backups, and retention before broader deployment.

### Collaboration: expand only where current entities fall short

Improve challenge discussions, proposals, team tasks, and milestone evidence. Add initiatives only if real use shows multiple independent workstreams cannot be represented clearly within one challenge.

### Governance: pilot outside the core platform first

Write and test governance rules with participating communities before building elections. Use an independently reviewed voting provider if secret elections become necessary. Authority responses are manually verified and auditable; build external integrations only with the institution's agreement.

## Technology decisions

- **Now:** Django, PostgreSQL, HTMX, Alpine.js, Vite, Docker Compose. SQLite remains useful for lightweight tests and development, not as the shared production record.
- **Spatial:** Current coordinates and locality relationships are enough for the present map. Evaluate PostGIS when radius search, boundary enforcement, or spatial clustering is required.
- **Async work:** Keep short operations synchronous. If user-facing work needs retries or fan-out, add a queue with idempotent jobs and a transactional outbox for important events.
- **Deployment:** Keep the application and database in Compose for local development. Production still needs secrets management, HTTPS, restricted database access, backups, restoration practice, and monitored migrations.

## Measures of a healthy product

Measure whether people can understand report status, whether review decisions include useful reasons, how long review takes, whether source reports remain traceable, whether teams complete or revise milestones, whether outcomes state limitations, and whether privacy or moderation incidents are corrected. Do not optimize for raw likes, report volume, or time spent in the feed.
