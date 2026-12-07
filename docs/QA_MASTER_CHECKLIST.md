# Common Grounds — Master QA Checklist

> **Purpose:** A living, release-oriented checklist for manual and automated verification of Common Grounds.
>
> **Important:** This checklist is derived from the documented architecture and URL surface. A listed item is a test requirement, not proof that the behavior is implemented. Confirm the intended product rule with the relevant view, model, service, permission and UI before marking it passed.

## How to use this checklist

- Mark an item only after executing it and recording evidence (test name, screenshot, log, request/response or issue).
- Use **N/A** only with a short reason. Do not mark untested behavior as passed.
- Run critical security, authorization and data-integrity checks with at least two users having different roles.
- Use isolated test data. Never test destructive workflows against production data.
- For every failure, create an entry in [BUG_REGISTER.md](BUG_REGISTER.md).

**Status legend:** `[ ] Not run` · `[x] Passed` · `[!] Failed` · `[-] Not applicable`

**Execution record**
| Field | Value |
|---|---|
| Build / commit | `db93d5f` + `tests/test_site_qa_suite.py` & security fixes |
| Environment | Local `config.settings.test` (SQLite) & Docker Compose (`common_grounds_web`) |
| Tester | Antigravity automated verification |
| Date | `2026-12-08` |
| Browser / device | Django `Client` / live HTTP probes |
| Database | Isolated test DB (`pytest-django`) + seeded PostgreSQL 16 |
| Test run / issue links | `35 passed` in `pytest -v`; `BUG-20261208-001`..`005` in [BUG_REGISTER.md](BUG_REGISTER.md) |

---

## 1. Authentication and account management

### Registration and login
- [ ] AUTH-001 — Register with valid required information.
- [ ] AUTH-002 — Reject missing required fields and malformed input with useful validation.
- [ ] AUTH-003 — Reject an already-registered email according to the product's identity policy.
- [ ] AUTH-004 — Verify password rules and password confirmation.
- [ ] AUTH-005 — Log in with valid credentials.
- [ ] AUTH-006 — Reject an incorrect password without revealing whether an account exists.
- [ ] AUTH-007 — Handle inactive, unverified or restricted accounts according to policy.
- [ ] AUTH-008 — Log out and verify protected pages cannot be accessed through the old session.
- [ ] AUTH-009 — Verify session expiry, renewal and logout behavior.
- [ ] AUTH-010 — Verify CSRF protection on state-changing browser requests.
- [ ] AUTH-011 — Verify login throttling / abuse protections where configured.

### Profile, identity and connections
- [ ] AUTH-012 — View and update permitted profile fields.
- [ ] AUTH-013 — Reject invalid field lengths, formats and unsupported values.
- [ ] AUTH-014 — Verify public profile displays pseudonym/public fields only.
- [ ] AUTH-015 — Verify email and other private account data are not exposed in public pages, search, APIs or HTML.
- [ ] AUTH-016 — Verify profile readiness meter reflects the documented completion rules.
- [ ] AUTH-017 — Submit, view and update a verification request as permitted.
- [ ] AUTH-018 — Submit a moderator application and verify its status lifecycle.
- [ ] AUTH-019 — Follow/connect to another member and verify the relationship state.
- [ ] AUTH-020 — Prevent duplicate or self-directed relationships if prohibited by policy.
- [ ] AUTH-021 — Verify discovery filters, pagination and empty states.
- [ ] AUTH-022 — Verify blocked, suspended or restricted users have the expected access.

## 2. Notifications
- [ ] NOTIF-001 — Generate a notification for each documented triggering action.
- [ ] NOTIF-002 — Notification recipient is the correct user.
- [ ] NOTIF-003 — A user cannot view another user's notifications by changing an ID or URL.
- [ ] NOTIF-004 — Mark one notification as read and verify persisted state.
- [ ] NOTIF-005 — Mark all notifications as read and verify the correct scope.
- [ ] NOTIF-006 — Verify unread count and list contents stay consistent.
- [ ] NOTIF-007 — Verify duplicate events do not create unintended duplicate notifications.
- [ ] NOTIF-008 — Verify deleted, unavailable or private target content is handled safely.

## 3. Social feed, posts and communities

### Posts and feed
- [ ] SOCIAL-001 — Create a valid post and verify it appears in the expected feed.
- [ ] SOCIAL-002 — Validate empty, oversized and malformed post content.
- [ ] SOCIAL-003 — Verify author identity and timestamps are correct.
- [ ] SOCIAL-004 — Edit/delete behavior follows ownership and moderation rules.
- [ ] SOCIAL-005 — A user cannot delete or modify another user's post by changing an ID.
- [ ] SOCIAL-006 — Feed pagination does not omit or duplicate entries.
- [ ] SOCIAL-007 — Feed filters and sorting return the expected records.
- [ ] SOCIAL-008 — Empty feed and unavailable content have useful states.

### Reactions, comments and bookmarks
- [ ] SOCIAL-009 — Add and remove a reaction; verify count and state.
- [ ] SOCIAL-010 — Repeated reaction requests do not create duplicate records.
- [ ] SOCIAL-011 — Add a comment and verify it is attached to the correct post.
- [ ] SOCIAL-012 — Validate comment content and length.
- [ ] SOCIAL-013 — Enforce comment edit/delete permissions.
- [ ] SOCIAL-014 — Verify nested/reply behavior and ordering if supported.
- [ ] SOCIAL-015 — Add/remove a bookmark and verify it appears in the user's bookmark list.
- [ ] SOCIAL-016 — Verify private or removed content is not exposed through bookmarks.

### Communities
- [ ] SOCIAL-017 — Create a community with valid data.
- [ ] SOCIAL-018 — Enforce community name, slug and uniqueness rules.
- [ ] SOCIAL-019 — Join and leave a community.
- [ ] SOCIAL-020 — Enforce private/restricted community membership rules.
- [ ] SOCIAL-021 — Verify manager/moderator-only community actions.
- [ ] SOCIAL-022 — Verify community feed and member counts after membership changes.

### Post escalation
- [ ] SOCIAL-023 — Escalate an eligible post into a civic report using the intended mapping.
- [ ] SOCIAL-024 — Preserve attribution and source-post linkage.
- [ ] SOCIAL-025 — Prevent unauthorized or repeated escalation where the product policy disallows it.
- [ ] SOCIAL-026 — Verify failure/rollback behavior if report creation fails midway.

## 4. Civic reports and evidence

### Report intake and lifecycle
- [ ] REPORT-001 — Submit a valid report through the full wizard.
- [ ] REPORT-002 — Submit a valid report through the quick-create path.
- [ ] REPORT-003 — Validate required fields, category, locality and description.
- [ ] REPORT-004 — Reject invalid or unknown foreign-key identifiers.
- [ ] REPORT-005 — Verify report reference/identifier generation and uniqueness.
- [ ] REPORT-006 — Verify reporter can view and track their own report.
- [ ] REPORT-007 — Verify another ordinary user cannot access a private report by guessing its ID.
- [ ] REPORT-008 — Verify report status transitions follow allowed workflow rules.
- [ ] REPORT-009 — Add an addendum and verify chronology and attribution.
- [ ] REPORT-010 — Verify report list filters, sorting and pagination.
- [ ] REPORT-011 — Verify archived, withdrawn, merged or otherwise closed reports behave as specified.

### Evidence and privacy
- [ ] REPORT-012 — Upload each supported evidence type within configured limits.
- [ ] REPORT-013 — Reject unsupported, oversized, malformed or spoofed file types.
- [ ] REPORT-014 — Verify uploaded evidence is stored outside the public media root as designed.
- [ ] REPORT-015 — Access private evidence as an authorized user.
- [ ] REPORT-016 — Deny private evidence access to unauthorized users, including direct URL access.
- [ ] REPORT-017 — Verify access checks use the current user's permissions, not only an unguessable URL.
- [ ] REPORT-018 — Verify EXIF/location metadata sanitization where applicable.
- [ ] REPORT-019 — Verify safe filenames, content disposition and download behavior.
- [ ] REPORT-020 — Verify deletion/retention behavior for evidence follows policy.

### Endorsements, relations and folders
- [ ] REPORT-021 — Endorse a report and verify count/state.
- [ ] REPORT-022 — Prevent duplicate endorsements where policy requires one per user.
- [ ] REPORT-023 — Suggest and review related/duplicate reports.
- [ ] REPORT-024 — Verify relation type, directionality and duplicate-link consistency.
- [ ] REPORT-025 — Create and manage report folders.
- [ ] REPORT-026 — Verify folder ownership and access isolation.

## 5. Moderation and governance

### Moderation cases and actions
- [ ] MOD-001 — Eligible report enters the moderation workflow exactly as intended.
- [ ] MOD-002 — Repeated intake/escalation requests do not create unintended duplicate moderation cases.
- [ ] MOD-003 — Moderation queue shows only cases visible to the current role.
- [ ] MOD-004 — Moderator can review and route an eligible case.
- [ ] MOD-005 — Non-moderator cannot access moderator actions or endpoints.
- [ ] MOD-006 — Record moderation actions with actor, target, action and timestamp.
- [ ] MOD-007 — Work updates and responses preserve chronology and attribution.
- [ ] MOD-008 — Verify status transitions, invalid transitions and concurrent updates.
- [ ] MOD-009 — Verify audit events are append-only from application-facing workflows.
- [ ] MOD-010 — Verify sensitive audit data is not exposed to ordinary users.

### Content safety flags and appeals
- [ ] MOD-011 — Submit a content flag against each supported target type.
- [ ] MOD-012 — Reject invalid target type, nonexistent target and malformed reason.
- [ ] MOD-013 — Verify reporter identity and target linkage are correct.
- [ ] MOD-014 — Verify repeat-flag behavior matches the explicit product policy (duplicate prevention, aggregation or multiple independent reports).
- [ ] MOD-015 — Moderator can resolve a flag and record the resolution.
- [ ] MOD-016 — Non-moderator cannot resolve flags.
- [ ] MOD-017 — Submit an appeal for an eligible decision.
- [ ] MOD-018 — Enforce appeal ownership, eligibility and review permissions.
- [ ] MOD-019 — Verify appeal decision and notifications.
- [ ] MOD-020 — Verify duplicate review and report-folder workflows.

### Platform administration
- [ ] MOD-021 — Verify platform-admin routes require the intended privileged role.
- [ ] MOD-022 — Verify user, content, infrastructure, verification and authority admin actions are audited.
- [ ] MOD-023 — Verify SuperAdmin isolation and that lower roles cannot elevate themselves.
- [ ] MOD-024 — Verify administrative actions cannot be forged by changing request parameters.

## 6. Challenges and milestones
- [ ] CHAL-001 — Explore/list challenges with correct filters and pagination.
- [ ] CHAL-002 — Create a challenge with valid data and permissions.
- [ ] CHAL-003 — Validate challenge title, description, category, locality and source.
- [ ] CHAL-004 — View challenge details and associated reports/initiatives.
- [ ] CHAL-005 — Enforce challenge management permissions.
- [ ] CHAL-006 — Follow/unfollow a challenge and verify state.
- [ ] CHAL-007 — Endorse a challenge and prevent duplicates if policy requires.
- [ ] CHAL-008 — Update challenge priority only for authorized roles.
- [ ] CHAL-009 — Create, edit and complete milestones according to workflow.
- [ ] CHAL-010 — Publish updates and verify author/time ordering.
- [ ] CHAL-011 — Publish an outcome report with required evidence/data.
- [ ] CHAL-012 — Review an outcome and enforce reviewer eligibility.
- [ ] CHAL-013 — Verify challenge state remains consistent after related initiative/report changes.

## 7. Initiatives
- [ ] INIT-001 — Create an initiative under an eligible challenge.
- [ ] INIT-002 — Prevent initiatives from referencing nonexistent or inaccessible challenges.
- [ ] INIT-003 — View initiative details and correct parent challenge linkage.
- [ ] INIT-004 — Publish initiative updates and verify attribution.
- [ ] INIT-005 — Verify team/workstream permissions and membership.
- [ ] INIT-006 — Submit initiative outcome and validate required information.
- [ ] INIT-007 — Review initiative outcome with eligible reviewers only.
- [ ] INIT-008 — Verify initiative progress does not incorrectly overwrite parent challenge state.

## 8. Collaboration, proposals and teams
- [ ] COLLAB-001 — Create a discussion thread with valid content.
- [ ] COLLAB-002 — Enforce thread ownership and moderation permissions.
- [ ] COLLAB-003 — Add comments and verify correct thread linkage.
- [ ] COLLAB-004 — Upvote/downvote behavior matches the product's defined model.
- [ ] COLLAB-005 — Prevent duplicate votes and handle vote changes consistently.
- [ ] COLLAB-006 — Submit a solution proposal for an eligible challenge.
- [ ] COLLAB-007 — Evaluate a proposal with authorized roles only.
- [ ] COLLAB-008 — Create a team and verify its parent initiative/challenge relationship.
- [ ] COLLAB-009 — Join a team and enforce membership limits/rules.
- [ ] COLLAB-010 — Approve, reject or remove membership according to role policy.
- [ ] COLLAB-011 — Create tasks and assign only eligible members.
- [ ] COLLAB-012 — Update task status through valid transitions.
- [ ] COLLAB-013 — Prevent non-members from accessing private team workspace data.
- [ ] COLLAB-014 — Verify task ownership, due dates and completion state.

## 9. Authorities and official responses
- [ ] AUTHORITY-001 — Authority workspace is visible only to authorized representatives.
- [ ] AUTHORITY-002 — Verify authority and department records and jurisdiction mapping.
- [ ] AUTHORITY-003 — Prevent representatives from acting outside their assigned jurisdiction.
- [ ] AUTHORITY-004 — View an assigned authority case and its permitted report details.
- [ ] AUTHORITY-005 — Submit an official response with valid content.
- [ ] AUTHORITY-006 — Publish progress updates and preserve attribution/time.
- [ ] AUTHORITY-007 — Upload and download authority documents with access checks.
- [ ] AUTHORITY-008 — Reject unauthorized case assignment, response or document access.
- [ ] AUTHORITY-009 — Verify official responses are clearly distinguished from community content.
- [ ] AUTHORITY-010 — Verify authority actions are auditable.

## 10. Impact and completion verification
- [ ] IMPACT-001 — Submit completion for an eligible challenge/initiative/report.
- [ ] IMPACT-002 — Validate required completion evidence.
- [ ] IMPACT-003 — Verify submission is visible to authorized reviewers.
- [ ] IMPACT-004 — Prevent submitter from self-verifying where policy prohibits it.
- [ ] IMPACT-005 — Enforce reviewer eligibility and independence.
- [ ] IMPACT-006 — Record community reviews and prevent unintended duplicate reviews.
- [ ] IMPACT-007 — Verify acceptance/rejection and resubmission/republish workflow.
- [ ] IMPACT-008 — Generate an impact receipt only under valid completion conditions.
- [ ] IMPACT-009 — Verify receipt contents, public/private fields and stable reference.
- [ ] IMPACT-010 — Verify archive filters and pagination.

## 11. Geography, taxonomy, public discovery and APIs
- [ ] DATA-001 — Locality hierarchy enforces valid parent-child relationships.
- [ ] DATA-002 — Reject invalid locality combinations and cycles if hierarchy can be edited.
- [ ] DATA-003 — Verify map markers include only records intended to be public.
- [ ] DATA-004 — Verify map coordinates and marker counts are correct.
- [ ] DATA-005 — Verify map API validates filters and handles empty/invalid requests.
- [ ] DATA-006 — Category and tag creation/editing follows permission and uniqueness rules.
- [ ] DATA-007 — Search returns relevant public results across supported content types.
- [ ] DATA-008 — Search never exposes private report, evidence, email or restricted moderation data.
- [ ] DATA-009 — Search handles empty query, special characters and long input safely.
- [ ] DATA-010 — Verify public guidelines and how-it-works pages render correctly.
- [ ] DATA-011 — Health endpoint returns only operational information intended for public exposure.
- [ ] DATA-012 — Verify external image proxy validates sources and resists open-proxy/SSRF behavior.

## 12. Frontend and accessibility
- [ ] UI-001 — Test primary flows on desktop, tablet and mobile viewport sizes.
- [ ] UI-002 — Navigation rail, menus and popovers open/close and preserve expected state.
- [ ] UI-003 — Keyboard navigation reaches all interactive controls in logical order.
- [ ] UI-004 — Focus indicators are visible and focus is not trapped unexpectedly.
- [ ] UI-005 — Forms expose labels, validation errors and accessible instructions.
- [ ] UI-006 — Dialogs/modals support keyboard operation and appropriate focus management.
- [ ] UI-007 — HTMX requests show loading, success and error states.
- [ ] UI-008 — Repeated clicks/submissions do not cause duplicate state-changing actions.
- [ ] UI-009 — Alpine interactions remain functional after HTMX content replacement.
- [ ] UI-010 — Command palette opens with Ctrl/Cmd+K and supports keyboard selection.
- [ ] UI-011 — Onboarding tour can be completed, skipped and revisited as intended.
- [ ] UI-012 — Map controls, popups and fallback states work without breaking page navigation.
- [ ] UI-013 — Verify no broken assets, console errors or failed network requests in core flows.
- [ ] UI-014 — Check contrast, semantic headings, alt text and screen-reader announcements.

## 13. Security and privacy
- [ ] SEC-001 — Test every protected view/API as anonymous, ordinary user, owner, moderator, authority representative and admin as relevant.
- [ ] SEC-002 — Attempt horizontal privilege escalation by changing object IDs.
- [ ] SEC-003 — Attempt vertical privilege escalation by calling privileged endpoints directly.
- [ ] SEC-004 — Verify object-level authorization in both GET and mutation requests.
- [ ] SEC-005 — Verify CSRF protection for browser-based mutations.
- [ ] SEC-006 — Verify XSS protection for posts, comments, descriptions, addendums and filenames.
- [ ] SEC-007 — Verify ORM/query handling prevents SQL injection.
- [ ] SEC-008 — Verify file upload validation, storage isolation and download authorization.
- [ ] SEC-009 — Verify secrets, debug traces and private settings are not exposed.
- [ ] SEC-010 — Verify password hashing and secure session/cookie settings.
- [ ] SEC-011 — Verify HTTPS/security headers in production configuration.
- [ ] SEC-012 — Verify rate limiting or abuse controls on sensitive/high-volume endpoints where configured.
- [ ] SEC-013 — Verify public pseudonym policy and private email protection across templates, APIs, logs and notifications.
- [ ] SEC-014 — Verify audit logs do not store passwords, tokens or unnecessary sensitive evidence.
- [ ] SEC-015 — Verify data export/deletion/retention behavior against the published privacy policy.
- [ ] SEC-016 — Verify production cannot use demo accounts or known sample credentials.

## 14. Database integrity, reliability and edge cases
- [ ] DB-001 — Run migrations from a clean database.
- [ ] DB-002 — Upgrade a database from the previous supported migration state.
- [ ] DB-003 — Verify foreign keys and deletion behavior preserve domain integrity.
- [ ] DB-004 — Verify unique constraints and check constraints at the database layer.
- [ ] DB-005 — Verify important multi-step writes use atomic transactions.
- [ ] DB-006 — Force an exception midway through a workflow and verify no partial invalid state remains.
- [ ] DB-007 — Submit the same request twice and verify idempotency or documented duplicate behavior.
- [ ] DB-008 — Simulate concurrent endorsements, reactions, flags, joins and status updates.
- [ ] DB-009 — Verify counters/aggregates remain correct after concurrent writes and deletions.
- [ ] DB-010 — Verify timezone-aware timestamps and ordering.
- [ ] DB-011 — Test boundary values: empty, minimum, maximum, unicode, long strings and invalid IDs.
- [ ] DB-012 — Verify pagination under concurrent inserts/deletes.
- [ ] DB-013 — Verify database failure produces a safe error and does not leak internals.
- [ ] DB-014 — Verify backup and restore procedure in a non-production environment.

## 15. Performance, deployment and operations
- [ ] OPS-001 — Check N+1 query behavior on feed, report list, challenge detail and moderation queue.
- [ ] OPS-002 — Verify pagination and bounded query sizes on list endpoints.
- [ ] OPS-003 — Verify indexes support actual high-frequency filters and joins.
- [ ] OPS-004 — Measure response times for critical journeys with representative data.
- [ ] OPS-005 — Load-test read-heavy and write-heavy endpoints at a modest expected load.
- [ ] OPS-006 — Verify static assets build and serve correctly in production mode.
- [ ] OPS-007 — Verify private media is not served by the public static/media server.
- [ ] OPS-008 — Verify environment variables and production settings are correctly applied.
- [ ] OPS-009 — Verify application starts and health checks work after deployment.
- [ ] OPS-010 — Verify logs capture useful request/error context without exposing secrets.
- [ ] OPS-011 — Verify monitoring/alerting for server errors and critical background failures if configured.
- [ ] OPS-012 — Verify backup schedule, restore test and incident recovery notes.
- [ ] OPS-013 — Verify rollback procedure for application and database migrations.
- [ ] OPS-014 — Verify dependency/security updates are reviewed and CI is green.

---

## 16. End-to-end critical scenarios

Run these as complete journeys, not isolated page checks.

- [ ] E2E-001 — New member registers, completes profile and discovers local public issues.
- [ ] E2E-002 — Member creates a report with evidence and later tracks its status.
- [ ] E2E-003 — Another member discovers the public report and endorses it.
- [ ] E2E-004 — Moderator reviews the report, routes it and records a work update.
- [ ] E2E-005 — Authority representative sees an in-jurisdiction case and submits an official response.
- [ ] E2E-006 — Community follows the response and receives the expected notification.
- [ ] E2E-007 — A report leads to a challenge, milestones and one or more initiatives.
- [ ] E2E-008 — Members propose a solution, form a team and complete tasks.
- [ ] E2E-009 — Completion is submitted with evidence and independently reviewed.
- [ ] E2E-010 — An impact receipt is published with correct public information.
- [ ] E2E-011 — User flags unsafe content; moderator resolves it; audit trail is preserved.
- [ ] E2E-012 — Unauthorized user attempts to access private evidence and is denied.
- [ ] E2E-013 — User tries to modify another user's post, report, appeal or team task and is denied.
- [ ] E2E-014 — Duplicate/replayed submission is handled according to the relevant business rule.
- [ ] E2E-015 — A failure during a multi-step workflow leaves no inconsistent partial records.
- [ ] E2E-016 — Public feed, map and search show only content permitted for public discovery.

## 17. Release gate

A release should not be considered ready until:

- [ ] All P0 and P1 bugs are fixed or explicitly accepted by the release owner.
- [ ] Critical authentication, authorization and private-file access tests pass.
- [ ] Core report → moderation → authority → impact journey passes.
- [ ] Database migrations pass on a clean database and an upgrade database.
- [ ] Automated test suite passes in the release environment.
- [ ] No known critical privacy leak or privilege escalation remains.
- [ ] Backup and rollback approach is documented and usable.
- [ ] Release notes and known limitations are recorded.

## Coverage notes / open product decisions

Before automating ambiguous behavior, record the agreed rule for:
- Whether a user may submit more than one content flag for the same target, and whether flags are aggregated.
- Whether endorsements, reactions, votes, follows and reviews can be changed or removed.
- Who can view report details and evidence at each report status.
- Which roles can create, route, close or reopen reports, challenges and initiatives.
- Whether authority representatives can see reporter identity or evidence metadata.
- How rejected completion submissions can be corrected and resubmitted.
- Retention and deletion rules for accounts, reports, evidence and audit events.

These decisions should be reflected in requirements, model constraints, permissions and tests.
