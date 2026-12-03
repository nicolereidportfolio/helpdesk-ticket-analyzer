# Helpdesk service review, Sep 01 to Nov 30, 2026

| Measure | Value |
|---|---|
| Tickets opened | 1,500 |
| Still open | 11 |
| Resolved within SLA | 88% |
| First-contact resolution | 58% |
| Reopened | 3% |
| Repeat contacts (same person, same issue, 14 days) | 239 |

## SLA by priority

| Priority | Target | Resolved | Within SLA | Median time |
|---|---|---|---|---|
| P1 | 4 h | 16 | 100% | 1.3 h |
| P2 | 8 h | 372 | 80% | 4.1 h |
| P3 | 24 h | 826 | 91% | 10.8 h |
| P4 | 72 h | 275 | 89% | 35.0 h |

## Where the volume is

![Tickets by issue](tickets-by-issue.svg)

## Repeat issues

The same person coming back with the same problem usually means the first fix didn't hold. Ranked by the share of each issue's tickets that were repeats.

| Issue | Tickets | Repeat contacts | Repeat rate |
|---|---|---|---|
| VPN won't connect | 137 | 48 | 35% |
| Password reset | 350 | 73 | 21% |
| MFA enrollment | 167 | 31 | 19% |
| Printer offline | 134 | 23 | 17% |
| Account lockout | 160 | 26 | 16% |

## Knowledge-base gaps

Issues with at least 20 tickets where 30% or fewer were resolved with a KB article. Ranked by tickets an article could have helped.

| Issue | Category | Tickets | KB used | First-contact resolution |
|---|---|---|---|---|
| MFA enrollment | Access | 167 | 12% | 33% |
| Shared mailbox access | Email | 111 | 21% | 47% |
| Teams audio issues | Applications | 71 | 24% | 61% |

## Recommended next steps

1. Write a KB article and an agent intake template for **MFA enrollment**. It had 167 tickets and only 12% used an article.
2. Find the root cause behind **VPN won't connect**: 35% of its tickets were the same person back within two weeks, which points to a workaround, not a fix. Open a problem record.
3. Review **P2** handling: 80% met the 8-hour target. Check routing and escalation paths for that priority.
