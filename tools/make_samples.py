"""Generate a fictional 90-day helpdesk export in ../samples/tickets.csv.

Seeded so the output is the same every run. A few patterns are planted on
purpose (an MFA issue with no KB article, VPN problems that keep coming
back, slow P2 email tickets) so the analyzer has something real to find.
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(7)
START = datetime(2026, 9, 1, 7, 0)
DAYS = 90
OUT = Path(__file__).resolve().parent.parent / "samples" / "tickets.csv"

# subcategory: (category, weight, kb_rate, fcr_rate, repeat_rate, typical_priority, slow)
ISSUES = {
    "Password reset":         ("Access", 22, 0.85, 0.90, 0.05, "P3", False),
    "Account lockout":        ("Access", 10, 0.70, 0.80, 0.08, "P3", False),
    "MFA enrollment":         ("Access", 9,  0.10, 0.35, 0.10, "P3", False),
    "VPN won't connect":      ("Network", 8, 0.40, 0.45, 0.35, "P2", False),
    "Shared mailbox access":  ("Email", 7,  0.20, 0.50, 0.05, "P3", False),
    "Email not syncing":      ("Email", 6,  0.50, 0.55, 0.10, "P2", True),
    "Printer offline":        ("Hardware", 8, 0.60, 0.65, 0.20, "P3", False),
    "New laptop setup":       ("Hardware", 6, 0.75, 0.30, 0.02, "P4", False),
    "EHR login error":        ("Applications", 5, 0.55, 0.50, 0.10, "P2", False),
    "Teams audio issues":     ("Applications", 5, 0.25, 0.60, 0.12, "P4", False),
    "Software install":       ("Applications", 6, 0.80, 0.40, 0.02, "P4", False),
    "Site-wide outage":       ("Network", 1, 0.00, 0.00, 0.00, "P1", False),
}
PEOPLE = [f"user{n:03d}@contoso-health.example" for n in range(1, 241)]


def resolution_hours(priority, slow):
    target = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}[priority]
    hours = random.lognormvariate(0, 0.6) * target * 0.45
    if slow:
        hours *= 2.2
    return max(0.2, hours)


def main():
    OUT.parent.mkdir(exist_ok=True)
    names = list(ISSUES)
    weights = [ISSUES[n][1] for n in names]
    rows, last_by_person = [], {}
    for i in range(1, 1501):
        created = START + timedelta(days=random.random() * DAYS, hours=random.random() * 10)
        sub = random.choices(names, weights)[0]
        category, _, kb_rate, fcr_rate, repeat_rate, priority, slow = ISSUES[sub]
        # Repeat issues: reuse someone who reported this before
        key_pool = [p for (p, s) in last_by_person if s == sub]
        person = random.choice(key_pool) if key_pool and random.random() < repeat_rate else random.choice(PEOPLE)
        prev = last_by_person.get((person, sub))
        if prev and random.random() < repeat_rate:
            created = min(prev + timedelta(days=random.uniform(1, 12)), START + timedelta(days=DAYS))
        last_by_person[(person, sub)] = created
        if priority == "P3" and random.random() < 0.1:
            priority = "P2"
        first = random.random() < fcr_rate
        resolved = created + timedelta(hours=resolution_hours(priority, slow))
        still_open = created > START + timedelta(days=DAYS - 2) and random.random() < 0.5
        rows.append({
            "ticket_id": f"HD-{20000 + i}",
            "created": created.isoformat(timespec="minutes"),
            "resolved": "" if still_open else resolved.isoformat(timespec="minutes"),
            "priority": priority,
            "category": category,
            "subcategory": sub,
            "requester": person,
            "touches": 1 if first else random.randint(2, 6),
            "escalated": "false" if first else str(random.random() < 0.4).lower(),
            "reopened": str((not first) and random.random() < 0.08).lower(),
            "kb_article": f"KB{random.randint(1000, 1099)}" if random.random() < kb_rate else "",
        })
    rows.sort(key=lambda r: r["created"])
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} tickets to {OUT}")


if __name__ == "__main__":
    main()
