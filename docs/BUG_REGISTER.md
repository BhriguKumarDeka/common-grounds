# Common Grounds — Bug Register

> Use one entry per independently reproducible defect. Keep reports factual and reproducible. Do not include real user passwords, access tokens, private evidence or unnecessary personal information.

## Bug workflow

**Statuses**
- **New** — reported, not yet triaged.
- **Triaged** — severity, owner and expected behavior confirmed.
- **In progress** — fix is being implemented.
- **Ready for verification** — fix is available for retest.
- **Verified** — original reproduction no longer occurs and regression checks pass.
- **Closed** — accepted as resolved.
- **Deferred** — intentionally postponed with a reason.
- **Cannot reproduce** — insufficient or conflicting evidence; record what was attempted.

**Severity**
| Priority | Meaning | Examples |
|---|---|---|
| P0 — Critical | Platform-wide outage, data loss/corruption, major privacy breach or authentication/authorization bypass. | Private evidence publicly accessible; users can become admin. |
| P1 — High | Core journey blocked or serious security/data-integrity defect with no reasonable workaround. | Reports cannot be submitted; moderator actions affect wrong case. |
| P2 — Medium | Important feature is broken or unreliable, but a workaround exists. | Incorrect feed pagination; notification count stale. |
| P3 — Low | Minor visual, copy, usability or low-impact edge-case defect. | Alignment issue; unclear helper text. |

Severity describes impact, not implementation effort. Set priority after assessing scope, likelihood, affected users and data sensitivity.

## Bug report template

Copy this section for each new defect.

---

### BUG-YYYYMMDD-001 — Short, specific title

| Field | Details |
|---|---|
| Status | New |
| Priority | P2 |
| Area | e.g. Reports / Moderation / Accounts |
| Environment | Local / Test / Staging / Production |
| Build / commit | |
| Reported by | |
| Date reported | |
| Assignee | |
| Related test ID | e.g. REPORT-015 |
| Related issue / PR | |

**Summary**

Describe what is wrong in one or two sentences.

**Preconditions / test data**

- User role(s):
- Relevant records:
- Required setup:

**Steps to reproduce**

1.
2.
3.

**Expected result**

Describe the behavior required by the product rule or acceptance criteria.

**Actual result**

Describe exactly what happened.

**Reproducibility**

- Frequency: Always / Sometimes / Once
- Attempts:
- Affected browsers/devices:

**Evidence**

- Screenshot/video:
- Request URL and method (remove secrets):
- Sanitized response/error:
- Relevant log excerpt:
- Test output:

**Impact**

Explain which users, data, workflows or privacy/security properties are affected.

**Suspected cause (optional)**

Do not present a guess as a confirmed root cause.

**Fix notes**

- Code / migration / configuration changed:
- Commit / PR:
- Tests added or updated:

**Verification**

- [ ] Original reproduction passes.
- [ ] Relevant regression tests pass.
- [ ] Permission/privacy checks pass where relevant.
- [ ] No unintended side effect found.
- Verified by:
- Verification date:

---

## Triage checklist

- [ ] Can another person reproduce it using the written steps?
- [ ] Is expected behavior documented or agreed with the product owner?
- [ ] Is the affected role and data scope clear?
- [ ] Could this expose private information or permit unauthorized actions?
- [ ] Could it corrupt, duplicate or lose records?
- [ ] Is the issue caused by code, configuration, environment or test data?
- [ ] Is there an existing duplicate bug?
- [ ] Is severity based on impact rather than annoyance or effort?
- [ ] Is there a regression test that should be added?

## Defect quality rules

1. Report one root problem per issue; split unrelated symptoms.
2. Include the exact role and ownership context used during reproduction.
3. Use synthetic test accounts and records.
4. Sanitize logs, screenshots and request payloads before attaching them.
5. Record both expected and actual behavior.
6. Link the failed QA checklist ID and the automated test, if one exists.
7. Close only after verification, not merely after a code change is committed.

---

## Verified Defects Found & Resolved During Full-Site QA (`2026-12-08`)

### BUG-20261208-001 — Community-Only Posts Exposed in Public Feed & Global Search
- **Status:** Verified · **Priority:** P1 · **Related Test IDs:** SOCIAL-020, DATA-008
- **Summary:** `hub_view` and `search_view` queried `Post` without filtering `visibility=Post.Visibility.PUBLIC` or active community state, allowing `COMMUNITY_ONLY` posts to appear publicly in `/feed/` and `/search/`. `community_detail_view` and `add_post_comment_htmx` also lacked non-member `COMMUNITY_ONLY` guards.
- **Fix & Verification:** Added `Post.Visibility.PUBLIC` + active community filters in `apps/public/views.py`, member access check `_can_access_post` in `apps/social/views.py`, and regression checks in `tests/test_site_qa_suite.py::test_social_visibility_idor_bookmarks_escalation_and_xss`.

### BUG-20261208-002 — Bookmark Endpoint Permitted Bookmarking Private Pending Reports & Draft Challenges
- **Status:** Verified · **Priority:** P1 · **Related Test ID:** SOCIAL-016
- **Summary:** `toggle_bookmark_view` and `bookmarks_list_view` accepted any `ProblemReport`, `Challenge`, or `Post` identifier without checking viewer visibility rules.
- **Fix & Verification:** Enforced visibility checks (`404` on restricted records) in `apps/social/views.py` and verified via `tests/test_site_qa_suite.py::test_social_visibility_idor_bookmarks_escalation_and_xss`.

### BUG-20261208-003 — Community Member Counts & Joined Badges Counted Removed Members
- **Status:** Verified · **Priority:** P2 · **Related Test ID:** SOCIAL-022
- **Summary:** `communities_list_view` and `hub_view` aggregated `Count("memberships")` without filtering `status="active"`, inflating member counts with `REMOVED` memberships and marking removed members in `joined_ids`.
- **Fix & Verification:** Filtered active memberships in both views and verified in `tests/test_site_qa_suite.py::test_social_visibility_idor_bookmarks_escalation_and_xss`.

### BUG-20261208-004 — Content Flag Submission Accepted Nonexistent Targets and Unvalidated Redirect Referers
- **Status:** Verified · **Priority:** P2 · **Related Test ID:** MOD-012
- **Summary:** `flag_content_view` did not verify whether `target_id` existed and redirected to raw `HTTP_REFERER` without host validation.
- **Fix & Verification:** Added `_flag_target_exists()` lookup and `url_has_allowed_host_and_scheme()` redirect validation in `apps/moderation/views.py`, verified by `tests/test_site_qa_suite.py::test_moderation_flags_validation_collaboration_and_authority_jurisdiction`.

### BUG-20261208-005 — Comment Upvote Toggle Skipped `CommentUpvote` Sync & Escalation Needed Single Atomic Scope
- **Status:** Verified · **Priority:** P2 · **Related Test IDs:** COLLAB-005, SOCIAL-026
- **Summary:** `upvote_comment_htmx` updated `comment.upvotes` M2M without syncing `CommentUpvote` records, and `escalate_post_to_report_view` linked `escalated_report` outside `submit_report`'s atomic transaction.
- **Fix & Verification:** Synced `CommentUpvote` in `apps/collaboration/views.py` and wrapped `escalate_post_to_report_view` in `transaction.atomic()` in `apps/social/views.py`.

### BUG-20261208-006 — Unlimited Repeat Content Flags Flooded Moderator Flags Queue
- **Status:** Verified · **Priority:** P1 · **Related Test ID:** MOD-014
- **Summary:** One user could submit unlimited duplicate `ContentFlag` requests against the same post/comment/thread/challenge, flooding `flags_queue` with duplicate open entries.
- **Fix & Verification:** Added partial `UniqueConstraint` `unique_open_content_flag_per_reporter` on `ContentFlag` (`apps/moderation/models.py`, migration `0006`) and deduplicated in `flag_content_view` (`apps/moderation/views.py`), while still allowing independent reports from distinct users. Verified in `tests/test_site_qa_suite.py`.

### BUG-20261208-007 — Duplicate Open Report & Completion Submissions Could Flood Queues on Replay/Double-Click
- **Status:** Verified · **Priority:** P2 · **Related Test IDs:** DB-007, REPORT-001, IMPACT-001
- **Summary:** Submitting identical open `ProblemReport` payloads or replaying `submit_completion` while an open `CompletionSubmission` existed created duplicate queue entries.
- **Fix & Verification:** Deduplicated identical active open reports inside `submit_report` (`apps/reports/services.py`) and prevented duplicate open `CompletionSubmission` creation in `submit_completion_view` (`apps/impact/views.py`), plus added `_can_access_post` check to `toggle_post_like_htmx` (`apps/social/views.py`). Verified in `tests/test_site_qa_suite.py`.

