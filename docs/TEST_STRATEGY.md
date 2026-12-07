# Common Grounds — Test Strategy

## 1. Purpose

This document defines how the Common Grounds team verifies correctness, security, privacy, reliability and usability as the platform evolves. It is intended for an individual developer initially and can scale to a team.

The strategy complements:
- [QA_MASTER_CHECKLIST.md](QA_MASTER_CHECKLIST.md) — functional and release checks.
- [BUG_REGISTER.md](BUG_REGISTER.md) — defect recording and verification.

The platform is documented as a Django modular monolith with domain apps for accounts, social, geography, taxonomy, reports, moderation, challenges, initiatives, collaboration, authorities, impact and public discovery. Tests should respect these domain boundaries while also verifying the complete cross-domain journeys.

## 2. Testing principles

1. **Test behavior, not implementation details.** Assert externally meaningful outcomes and domain invariants.
2. **Test permissions explicitly.** A hidden button is not authorization; call the endpoint as an unauthorized user.
3. **Protect private data by default.** Include negative tests for reports, evidence, email, moderation records and authority workspaces.
4. **Keep tests deterministic.** Avoid dependence on real email, external services, current time or network availability unless specifically testing integration.
5. **Use the database as a correctness boundary.** Validate constraints and transactions, not only form validation.
6. **Cover failure paths.** Test invalid input, missing records, duplicate requests, permission denial and partial failure.
7. **Add a regression test for every fixed defect.**
8. **Prefer fast feedback.** Unit tests should be quick; reserve browser and load tests for the workflows that need them.
9. **Do not equate coverage with quality.** Coverage indicates execution, not whether assertions are meaningful.
10. **Document product rules before encoding ambiguous behavior.**

## 3. Test levels and recommended balance

| Level | Purpose | Typical Common Grounds examples |
|---|---|---|
| Unit | Test a small function or domain rule in isolation. | Status transition rules, validators, report reference generation, permission helpers. |
| Model / database | Verify constraints and persistence behavior. | Unique endorsements, valid locality hierarchy, foreign keys, atomic operations. |
| Integration | Verify collaborating Django components. | View + service + ORM, report intake creating its moderation record. |
| API / request | Verify HTTP contract, authentication, permissions and response. | Map markers, search, health endpoint, private evidence download. |
| End-to-end | Verify a real user journey across apps. | Report → moderation → authority response → impact review. |
| Exploratory / manual | Find usability and unexpected workflow gaps. | Mobile layouts, moderation queue, map interactions. |
| Security | Verify confidentiality, integrity and access boundaries. | IDOR, role escalation, XSS, CSRF, upload abuse. |
| Performance | Detect slow queries and capacity issues. | Feed, search, map markers, moderation queue. |

A practical starting point is a test pyramid: many unit/model tests, a solid number of integration/request tests, and a smaller set of high-value browser end-to-end tests.

## 4. Project test environment

The repository documents pytest-django and a test settings module at `config.settings.test`, with the test runner configured in `pytest.ini`.

Start by confirming the project dependencies and commands in the current checkout. The expected baseline command is:

```bash
pytest
```

Useful focused commands (assuming pytest is installed):

```bash
# Run one test module
pytest apps/reports/tests/

# Run tests matching a name
pytest -k report

# Show print/log output for a focused investigation
pytest -s apps/reports/tests/

# Run with coverage after installing/configuring pytest-cov
pytest --cov=apps --cov-report=term-missing
```

If a command differs from the repository's current dependency configuration, update this document rather than silently adding a new tool.

### Environment rules

- Use a dedicated test database and test settings.
- Do not point automated tests at production.
- Use synthetic emails, names, evidence files and locations.
- Do not depend on production credentials or real private records.
- Keep secrets in environment variables; never commit them.
- Use temporary media storage for upload tests.
- Mock external network calls and email delivery in ordinary tests.
- Run a smaller fast suite locally and the full suite in CI.

## 5. Test organization

Follow the existing repository structure where possible. Avoid creating a new test architecture without inspecting the current tests first.

Suggested grouping:

```text
apps/
  accounts/
    tests/
      test_models.py
      test_views.py
      test_permissions.py
      test_services.py
  reports/
    tests/
      test_models.py
      test_services.py
      test_views.py
      test_private_evidence.py
  moderation/
    tests/
      test_flags.py
      test_cases.py
      test_permissions.py
tests/
  e2e/
  security/
```

This is a suggested pattern, not a mandatory directory migration. Keep tests near the app they verify if that matches the existing project.

### Naming

- Test files: `test_<feature>.py`
- Test functions: `test_<expected_behavior>_<condition>()`
- Use descriptive names that state the rule, not the implementation.
- Group related tests in classes only when shared setup or organization improves readability.

## 6. What each domain should test

| Domain | Main test responsibilities |
|---|---|
| Accounts | Signup/login, session lifecycle, profile privacy, verification and moderator applications, follow/connect rules. |
| Social | Feed visibility, post ownership, reactions, comments, bookmarks, communities and escalation. |
| Geography | Locality hierarchy, coordinate validation, map marker visibility and filtering. |
| Taxonomy | Category/tag validation, uniqueness and relationships. |
| Reports | Intake validation, report lifecycle, addendums, evidence storage/access, endorsements, relations and folders. |
| Moderation | Queue visibility, case routing, actions, flags, appeals, audit trail and admin isolation. |
| Challenges | Creation, following, endorsements, priority, milestones, updates and outcome reviews. |
| Initiatives | Parent challenge relationship, updates, teams and outcome workflow. |
| Collaboration | Discussions, comments, proposals, teams, membership, tasks and permissions. |
| Authorities | Jurisdiction, representative access, case visibility, official responses and documents. |
| Impact | Completion submissions, evidence, independent review, community review and receipts. |
| Public | Feed, search, map API, guidelines and health endpoint. |

For each domain, test:
- Valid path.
- Invalid input.
- Anonymous access.
- Authenticated but unauthorized access.
- Owner access versus another user's access.
- Boundary values and missing records.
- Duplicate/replayed requests.
- Concurrent requests where state or counters are affected.
- Failure during multi-step operations.

## 7. Fixtures and test data

Use small, explicit factories or fixtures. Avoid giant fixtures that create an entire platform for every test.

Create reusable helpers for common roles:
- Anonymous client.
- Ordinary member.
- Content/report owner.
- Moderator.
- Authority representative with a defined jurisdiction.
- Platform administrator / SuperAdmin.

Test role differences directly. Do not assume that a user with a staff flag automatically has the intended domain permission.

Use distinct users for actor, owner, reviewer and recipient. This helps reveal self-review and ownership mistakes.

For file tests:
- Use small synthetic image/document files.
- Include invalid extension, invalid content, oversize and malformed cases.
- Assert that private files are not served from public paths.
- Assert authorization on the download endpoint itself.

## 8. Database, transactions and concurrency

For every workflow that writes more than one related record, identify its consistency invariant.

Examples:
- A report intake operation should not leave an invalid partial report/moderation state.
- An endorsement should not create unintended duplicates.
- A completion receipt should not exist before the required verification state.
- A team task should not be assigned to a user who is not eligible under the membership policy.

Use Django transaction tools and database constraints where appropriate. A Python-level check alone can race under concurrent requests. For invariants such as one endorsement per user per target, use an appropriate database uniqueness constraint if that is the agreed product rule.

Concurrency testing should target high-risk writes: endorsements, reactions, flags, team joins, status transitions and repeated form submissions. Verify final database state, not just HTTP status codes.

Do not assume `get_or_create()` by itself guarantees correctness under all concurrency conditions; its behavior depends on suitable database uniqueness constraints and transaction handling.

## 9. Security and privacy testing

Security tests should be part of feature tests, not a one-time final phase.

### Authorization matrix

For each sensitive object and endpoint, test relevant combinations:

| Actor | Own object | Another user's object | Privileged action |
|---|---:|---:|---:|
| Anonymous | Deny unless explicitly public | Deny unless explicitly public | Deny |
| Ordinary member | Allow only permitted actions | Deny or public read only | Deny |
| Moderator | Allow within moderation scope | Allow within assigned scope | Allow only defined actions |
| Authority representative | Allow within jurisdiction | Deny outside jurisdiction | Allow only authority actions |
| Platform admin | Allow according to admin policy | Allow according to admin policy | Audited privileged actions |

Replace this illustrative matrix with the actual permission policy for each model and endpoint.

### Minimum security checks

- Object-level access: changing an ID must not reveal or mutate another user's object.
- Role-level access: direct requests must enforce the same permission as the UI.
- Private media: direct file URLs must not bypass the permission-checked view.
- Input handling: test HTML/script payloads and unsafe filenames.
- CSRF: verify browser mutation endpoints require valid CSRF protection.
- Secrets: ensure settings, debug pages, logs and error responses do not reveal secrets.
- Privacy: inspect rendered HTML, API responses, search results, notifications and logs for private email/evidence data.
- Uploads: verify actual file content and safe storage behavior, not just extension.

Use the OWASP Web Security Testing Guide as a reference for a structured security review.

## 10. Manual and exploratory testing

Manual testing is valuable for visual behavior and discovering missing requirements. It should still be repeatable.

For each exploratory session, record:
- Build/commit and environment.
- Feature and user role.
- Scenario and test data.
- What was tried.
- Expected versus observed behavior.
- Screenshots or sanitized logs.
- Bugs created.

Use the master checklist for planned regression. Explore beyond it by varying roles, browser history, refreshes, network interruption, repeated clicks, slow requests and empty states.

## 11. Browser end-to-end testing

Automate only a small number of journeys initially. Choose workflows with high user impact and multiple app boundaries.

Recommended first browser journeys:
1. Register/login and complete a profile.
2. Submit a report and track it.
3. Moderator reviews and routes the report.
4. Authority representative submits a response.
5. Completion is submitted and independently reviewed.
6. Unauthorized user is denied access to private evidence.

Playwright is a suitable browser automation option if the project adopts it. Keep browser tests isolated, use dedicated test users, and avoid depending on unstable production-like external services.

## 12. Performance and query testing

Prioritize the feed, report list, challenge detail, moderation queue, search and map marker endpoints.

- Inspect query counts and look for N+1 patterns.
- Verify list endpoints are paginated.
- Use `select_related()` and `prefetch_related()` only where query inspection shows they help.
- Add indexes based on real filters, joins and query plans.
- Measure representative data volumes.
- Establish a baseline before setting performance thresholds.
- Use a load-testing tool such as Locust only after critical correctness and authorization tests are in place.

Do not optimize based only on intuition; measure first.

## 13. CI and pull request quality gate

A practical CI pipeline should progressively include:

1. Install pinned project dependencies.
2. Run formatting/lint checks (for example Ruff, if adopted).
3. Run Django system checks using the intended settings.
4. Run migrations/check migration drift.
5. Run the automated test suite.
6. Publish test and coverage results.
7. Build frontend assets if required by the deployment process.

Every pull request should:
- Explain the behavior change.
- Link its requirement or bug.
- Include tests for changed behavior.
- Include migration notes where relevant.
- Mention security/privacy impact for sensitive workflows.
- Pass required CI checks before merge.

Do not add a linter, browser framework or coverage tool without checking whether the repository already uses it.

## 14. Definition of done

A feature or bug fix is done when:

- [ ] Expected behavior and permissions are clear.
- [ ] Happy path and important failure paths are tested.
- [ ] Relevant ownership and role checks are covered.
- [ ] Database invariants are enforced and tested.
- [ ] Privacy/security impact is considered.
- [ ] Regression test is added for a fixed defect.
- [ ] Relevant manual checks are completed.
- [ ] Automated suite passes.
- [ ] Documentation is updated where behavior or setup changed.
- [ ] Logs/errors do not expose secrets or private information.

## 15. Suggested implementation sequence

Use this order to build confidence without attempting to automate every feature at once:

### Phase 1 — Establish the baseline
- Run the current test suite and record the result.
- Inspect existing tests and settings.
- Identify test gaps by domain.
- Add a small set of tests for current critical behavior without changing application logic.

### Phase 2 — Protect the highest-risk boundaries
- Authentication and session behavior.
- Object-level and role-level authorization.
- Private report/evidence access.
- Report intake and moderation case consistency.
- Audit-event integrity.

### Phase 3 — Cover core civic workflows
- Report → moderation → authority response.
- Challenge → initiative → collaboration.
- Completion → independent review → impact receipt.

### Phase 4 — Reliability and quality
- Duplicate/replayed submissions.
- Database constraints and transaction rollback.
- Concurrent writes.
- Search/map privacy.
- Query performance and pagination.

### Phase 5 — Broader regression automation
- Expand per-app tests.
- Add a small Playwright suite.
- Add CI coverage and lint checks.
- Add repeatable staging smoke tests.

## 16. Learning references

Prefer official documentation and use it alongside small changes in this repository:

- Django testing: https://docs.djangoproject.com/en/stable/topics/testing/
- Django database transactions: https://docs.djangoproject.com/en/stable/topics/db/transactions/
- Django constraints: https://docs.djangoproject.com/en/stable/ref/models/constraints/
- pytest: https://docs.pytest.org/
- pytest-django: https://pytest-django.readthedocs.io/
- Coverage.py: https://coverage.readthedocs.io/
- Playwright: https://playwright.dev/python/
- OWASP Web Security Testing Guide: https://owasp.org/www-project-web-security-testing-guide/
- Locust: https://docs.locust.io/

Re-check the project's pinned Django version before using examples from the latest documentation.
