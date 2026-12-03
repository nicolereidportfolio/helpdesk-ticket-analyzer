"""Turn a helpdesk ticket export into a service review.

Reports SLA performance, first-contact resolution, repeat issues and
knowledge-base gaps, then suggests where to act first. Standard library only.

    python ticket_analyzer.py samples/tickets.csv --out reports
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

SLA_HOURS = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}
REPEAT_WINDOW = timedelta(days=14)
KB_GAP_MIN_TICKETS = 20
KB_GAP_MAX_COVERAGE = 0.30


@dataclass
class Ticket:
    ticket_id: str
    created: datetime
    resolved: datetime | None
    priority: str
    category: str
    subcategory: str
    requester: str
    touches: int
    escalated: bool
    reopened: bool
    kb_article: str

    @property
    def hours_to_resolve(self) -> float | None:
        if self.resolved is None:
            return None
        return (self.resolved - self.created).total_seconds() / 3600

    @property
    def met_sla(self) -> bool | None:
        hours = self.hours_to_resolve
        return None if hours is None else hours <= SLA_HOURS[self.priority]

    @property
    def first_contact(self) -> bool:
        return self.touches == 1 and not self.escalated and not self.reopened


def load_tickets(path: Path) -> list[Ticket]:
    tickets = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            tickets.append(Ticket(
                ticket_id=row["ticket_id"],
                created=datetime.fromisoformat(row["created"]),
                resolved=datetime.fromisoformat(row["resolved"]) if row["resolved"] else None,
                priority=row["priority"],
                category=row["category"],
                subcategory=row["subcategory"],
                requester=row["requester"].lower(),
                touches=int(row["touches"] or 0),
                escalated=row["escalated"].lower() == "true",
                reopened=row["reopened"].lower() == "true",
                kb_article=row["kb_article"],
            ))
    return tickets


def pct(part: float, whole: float) -> str:
    return f"{(100 * part / whole):.0f}%" if whole else "n/a"


def sla_by_priority(tickets: list[Ticket]) -> list[dict]:
    rows = []
    for priority in SLA_HOURS:
        group = [t for t in tickets if t.priority == priority and t.resolved]
        if not group:
            continue
        met = sum(1 for t in group if t.met_sla)
        rows.append({"priority": priority, "target_h": SLA_HOURS[priority], "resolved": len(group),
                     "met": met, "rate": met / len(group),
                     "median_h": median(t.hours_to_resolve for t in group)})
    return rows


def repeat_issues(tickets: list[Ticket]) -> Counter:
    """Count tickets where the same person raised the same issue within the repeat window."""
    history: dict[tuple[str, str], list[datetime]] = defaultdict(list)
    repeats: Counter = Counter()
    for t in sorted(tickets, key=lambda t: t.created):
        key = (t.requester, t.subcategory)
        if any(t.created - earlier <= REPEAT_WINDOW for earlier in history[key]):
            repeats[t.subcategory] += 1
        history[key].append(t.created)
    return repeats


def kb_gaps(tickets: list[Ticket]) -> list[dict]:
    """High-volume issues that agents rarely resolve with a knowledge-base article."""
    by_sub: dict[str, list[Ticket]] = defaultdict(list)
    for t in tickets:
        by_sub[t.subcategory].append(t)
    gaps = []
    for sub, group in by_sub.items():
        coverage = sum(1 for t in group if t.kb_article) / len(group)
        if len(group) >= KB_GAP_MIN_TICKETS and coverage <= KB_GAP_MAX_COVERAGE:
            gaps.append({"subcategory": sub, "category": group[0].category, "tickets": len(group),
                         "coverage": coverage,
                         "fcr": sum(1 for t in group if t.first_contact) / len(group),
                         "score": len(group) * (1 - coverage)})
    return sorted(gaps, key=lambda g: g["score"], reverse=True)


def bar_chart_svg(items: list[tuple[str, int, float]], title: str) -> str:
    """Horizontal bars: total tickets, with the KB-resolved share drawn darker."""
    width, label_w, bar_h, gap, top = 720, 200, 22, 10, 48
    plot_w = width - label_w - 70
    biggest = max(n for _, n, _ in items) or 1
    height = top + len(items) * (bar_h + gap) + 30
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Segoe UI, Helvetica, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="16" y="28" font-size="17" font-weight="600" fill="#1b1f24">{title}</text>',
    ]
    for i, (label, total, kb_share) in enumerate(items):
        y = top + i * (bar_h + gap)
        w = plot_w * total / biggest
        parts += [
            f'<text x="{label_w - 10}" y="{y + 15}" font-size="13" fill="#3d444d" text-anchor="end">{label}</text>',
            f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="3" fill="#b6d4fe"/>',
            f'<rect x="{label_w}" y="{y}" width="{w * kb_share:.1f}" height="{bar_h}" rx="3" fill="#1f6feb"/>',
            f'<text x="{label_w + w + 8:.1f}" y="{y + 15}" font-size="12" fill="#3d444d">{total}</text>',
        ]
    legend_y = height - 14
    parts += [
        f'<rect x="{label_w}" y="{legend_y - 10}" width="12" height="12" fill="#1f6feb"/>',
        f'<text x="{label_w + 18}" y="{legend_y}" font-size="12" fill="#3d444d">KB article used</text>',
        f'<rect x="{label_w + 210}" y="{legend_y - 10}" width="12" height="12" fill="#b6d4fe"/>',
        f'<text x="{label_w + 228}" y="{legend_y}" font-size="12" fill="#3d444d">No KB article</text>',
        "</svg>",
    ]
    return "\n".join(parts)


def build_report(tickets: list[Ticket], chart_name: str) -> str:
    start = min(t.created for t in tickets).date()
    end = max(t.created for t in tickets).date()
    resolved = [t for t in tickets if t.resolved]
    met = sum(1 for t in resolved if t.met_sla)
    fcr = sum(1 for t in resolved if t.first_contact)
    reopened = sum(1 for t in tickets if t.reopened)
    repeats = repeat_issues(tickets)
    gaps = kb_gaps(tickets)
    sla = sla_by_priority(tickets)
    volume = Counter(t.subcategory for t in tickets)
    repeat_rank = sorted(
        ({"subcategory": s, "tickets": volume[s], "repeats": n, "rate": n / volume[s]}
         for s, n in repeats.items() if volume[s] >= KB_GAP_MIN_TICKETS),
        key=lambda r: r["rate"], reverse=True)

    lines = [
        f"# Helpdesk service review, {start:%b %d} to {end:%b %d, %Y}",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Tickets opened | {len(tickets):,} |",
        f"| Still open | {len(tickets) - len(resolved)} |",
        f"| Resolved within SLA | {pct(met, len(resolved))} |",
        f"| First-contact resolution | {pct(fcr, len(resolved))} |",
        f"| Reopened | {pct(reopened, len(tickets))} |",
        f"| Repeat contacts (same person, same issue, {REPEAT_WINDOW.days} days) | {sum(repeats.values())} |",
        "",
        "## SLA by priority",
        "",
        "| Priority | Target | Resolved | Within SLA | Median time |",
        "|---|---|---|---|---|",
        *[f"| {r['priority']} | {r['target_h']} h | {r['resolved']} | {r['rate']:.0%} | {r['median_h']:.1f} h |" for r in sla],
        "",
        "## Where the volume is",
        "",
        f"![Tickets by issue]({chart_name})",
        "",
        "## Repeat issues",
        "",
        "The same person coming back with the same problem usually means the first fix didn't hold. Ranked by the share of each issue's tickets that were repeats.",
        "",
        "| Issue | Tickets | Repeat contacts | Repeat rate |",
        "|---|---|---|---|",
        *[f"| {r['subcategory']} | {r['tickets']} | {r['repeats']} | {r['rate']:.0%} |" for r in repeat_rank[:5]],
        "",
        "## Knowledge-base gaps",
        "",
        f"Issues with at least {KB_GAP_MIN_TICKETS} tickets where {KB_GAP_MAX_COVERAGE:.0%} or fewer were "
        "resolved with a KB article. Ranked by tickets an article could have helped.",
        "",
        "| Issue | Category | Tickets | KB used | First-contact resolution |",
        "|---|---|---|---|---|",
        *[f"| {g['subcategory']} | {g['category']} | {g['tickets']} | {g['coverage']:.0%} | {g['fcr']:.0%} |" for g in gaps],
        "",
        "## Recommended next steps",
        "",
    ]

    steps = []
    if gaps:
        steps.append(f"Write a KB article and an agent intake template for **{gaps[0]['subcategory']}**. "
                     f"It had {gaps[0]['tickets']} tickets and only {gaps[0]['coverage']:.0%} used an article.")
    if repeat_rank:
        top = repeat_rank[0]
        steps.append(f"Find the root cause behind **{top['subcategory']}**: {top['rate']:.0%} of its tickets were "
                     "the same person back within two weeks, which points to a workaround, not a fix. "
                     "Open a problem record.")
    worst = min(sla, key=lambda r: r["rate"]) if sla else None
    if worst and worst["rate"] < 0.9:
        steps.append(f"Review **{worst['priority']}** handling: {worst['rate']:.0%} met the {worst['target_h']}-hour "
                     "target. Check routing and escalation paths for that priority.")
    lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)] or ["No action needed."]
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tickets", type=Path, help="ticket export CSV")
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()

    tickets = load_tickets(args.tickets)
    args.out.mkdir(parents=True, exist_ok=True)

    by_sub: dict[str, list[Ticket]] = defaultdict(list)
    for t in tickets:
        by_sub[t.subcategory].append(t)
    top = sorted(by_sub.items(), key=lambda kv: len(kv[1]), reverse=True)[:10]
    chart = [(sub, len(g), sum(1 for t in g if t.kb_article) / len(g)) for sub, g in top]
    chart_name = "tickets-by-issue.svg"
    (args.out / chart_name).write_text(bar_chart_svg(chart, "Top 10 issues by ticket volume"), encoding="utf-8")
    (args.out / "service-review.md").write_text(build_report(tickets, chart_name), encoding="utf-8")
    print(f"Analyzed {len(tickets):,} tickets. Report: {args.out / 'service-review.md'}")


if __name__ == "__main__":
    main()
