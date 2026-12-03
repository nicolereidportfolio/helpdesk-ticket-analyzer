import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ticket_analyzer import Ticket, kb_gaps, repeat_issues, sla_by_priority  # noqa: E402

T0 = datetime(2026, 9, 1, 9, 0)


def ticket(n, hours=1.0, priority="P3", sub="Password reset", requester="a@x.example",
           touches=1, escalated=False, reopened=False, kb="", day=0):
    created = T0 + timedelta(days=day)
    return Ticket(f"T{n}", created, created + timedelta(hours=hours), priority, "Access", sub,
                  requester, touches, escalated, reopened, kb)


class TicketTests(unittest.TestCase):
    def test_sla_uses_priority_target(self):
        self.assertTrue(ticket(1, hours=7.9, priority="P2").met_sla)
        self.assertFalse(ticket(2, hours=8.1, priority="P2").met_sla)

    def test_first_contact_requires_one_touch_no_escalation_no_reopen(self):
        self.assertTrue(ticket(1).first_contact)
        self.assertFalse(ticket(2, touches=2).first_contact)
        self.assertFalse(ticket(3, escalated=True).first_contact)
        self.assertFalse(ticket(4, reopened=True).first_contact)

    def test_open_ticket_has_no_sla_result(self):
        t = ticket(1)
        t.resolved = None
        self.assertIsNone(t.met_sla)

    def test_sla_by_priority_rate(self):
        rows = sla_by_priority([ticket(1, hours=2, priority="P1"), ticket(2, hours=6, priority="P1")])
        self.assertEqual(rows[0]["rate"], 0.5)


class RepeatTests(unittest.TestCase):
    def test_same_person_same_issue_within_window_counts(self):
        repeats = repeat_issues([ticket(1, sub="VPN", day=0), ticket(2, sub="VPN", day=5)])
        self.assertEqual(repeats["VPN"], 1)

    def test_outside_window_or_different_person_does_not_count(self):
        repeats = repeat_issues([
            ticket(1, sub="VPN", day=0),
            ticket(2, sub="VPN", day=20),
            ticket(3, sub="VPN", day=1, requester="b@x.example"),
        ])
        self.assertEqual(repeats["VPN"], 0)


class KbGapTests(unittest.TestCase):
    def test_high_volume_low_coverage_is_a_gap(self):
        tickets = [ticket(i, sub="MFA", kb="KB1" if i < 3 else "") for i in range(25)]
        gaps = kb_gaps(tickets)
        self.assertEqual(gaps[0]["subcategory"], "MFA")
        self.assertAlmostEqual(gaps[0]["coverage"], 3 / 25)

    def test_well_covered_or_low_volume_is_not_a_gap(self):
        covered = [ticket(i, sub="Reset", kb="KB1") for i in range(30)]
        small = [ticket(i, sub="Rare") for i in range(5)]
        self.assertEqual(kb_gaps(covered + small), [])


if __name__ == "__main__":
    unittest.main()
