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
