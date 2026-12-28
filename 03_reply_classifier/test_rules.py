"""Offline tests for the rules kept in code. No API calls.

Usage: python -m unittest test_rules
"""

import unittest
from datetime import date

from classify import build_result, check_bounce, follow_up_date, has_opt_out

BLANK = dict(quarter=None, month=None, day=None, year=None, amount=None, unit="none")


def when(kind, **values):
    return {**BLANK, "kind": kind, **values}


def answer(category, return_time=None, contact=None, interest="none", confidence=0.95):
    return {"category": category, "interest_type": interest,
            "return_time": return_time or when("none"), "referral_contact": contact,
            "confidence": confidence}


class Dates(unittest.TestCase):
    def check(self, expected, received, phrase):
        got = follow_up_date(phrase, date.fromisoformat(received))
        self.assertEqual(got and got.isoformat(), expected)

    def test_quarters(self):
        self.check("2027-07-01", "2026-12-22", when("quarter", quarter=3))
        self.check("2027-01-01", "2026-12-22", when("quarter", quarter=1))
        self.check("2027-10-01", "2027-05-10", when("quarter", quarter=4))
        self.check("2028-04-01", "2027-05-10", when("quarter", quarter=2))

    def test_months_and_days(self):
        self.check("2027-04-01", "2026-12-22", when("month", month=4))
        self.check("2027-12-01", "2026-12-22", when("month", month=12))
        self.check("2027-02-16", "2026-12-22", when("on_date", month=2, day=16))
        self.check("2027-01-05", "2026-12-22", when("through_date", month=1, day=4))
        self.check("2027-01-01", "2026-12-22", when("through_date", month=12, day=31))
        self.check("2026-12-23", "2026-12-22", when("through_date", month=12, day=22))

    def test_relative(self):
        self.check("2027-02-02", "2026-12-22", when("relative", amount=6, unit="weeks"))
        self.check("2027-02-28", "2026-12-31", when("relative", amount=2, unit="months"))

    def test_never_guess(self):
        self.check(None, "2026-12-22", when("none"))
        self.check(None, "2026-12-22", when("fiscal_quarter", quarter=3))
        self.check(None, "2026-12-22", when("month"))
        self.check(None, "2026-12-22", when("on_date", month=2, day=30))
        self.check(None, "2026-12-22", when("relative", amount=2))


class Bounces(unittest.TestCase):
    def test_bounces(self):
        self.assertEqual(check_bounce("Undeliverable: 550 5.1.10 Recipient not found."), "hard")
        self.assertEqual(check_bounce("Delivery delayed: 452 4.2.2 Mailbox full"), "soft")
        self.assertEqual(check_bounce("Undeliverable: 552 5.2.2 Mailbox full"), "soft")
        self.assertEqual(check_bounce("Undeliverable: 550 5.7.1 Blocked by policy"), "unclear")
        self.assertEqual(check_bounce("Undeliverable: your message"), "unclear")
        self.assertIsNone(check_bounce("We run version 5.1.1 of our HRIS. Send pricing."))


class Results(unittest.TestCase):
    received = date(2026, 12, 22)

    def test_suppress_is_set_by_category(self):
        for category, reason in [("unsubscribe", "opt_out"), ("invalid_contact", "invalid_address"),
                                 ("out_of_office", None), ("referral", None),
                                 ("interested", None), ("not_interested", None)]:
            result = build_result(answer(category), "text", self.received)
            self.assertEqual((result["suppress"], result["suppress_reason"]), (reason is not None, reason))

    def test_guessed_email_is_dropped(self):
        contact = {"name": "Tom Becker", "title": None, "email": "tom.becker@example.com"}
        result = build_result(answer("referral", contact=contact), "Try Tom Becker.", self.received)
        self.assertIsNone(result["referral_contact"]["email"])

    def test_meeting_date_is_not_a_follow_up(self):
        result = build_result(answer("interested", when("on_date", month=1, day=7), interest="meeting"),
                              "text", self.received)
        self.assertIsNone(result["follow_up_date"])
        self.assertEqual(result["next_action"], "book_meeting")

    def test_low_confidence_goes_to_a_person(self):
        for confidence, review in [(0.69, True), (0.7, False), (0.95, False)]:
            result = build_result(answer("not_interested", confidence=confidence), "text", self.received)
            self.assertEqual(result["needs_review"], review)
            self.assertEqual(result["next_action"], "human_review" if review else "nurture")

    def test_unsure_opt_out_stays_suppressed(self):
        result = build_result(answer("unsubscribe", confidence=0.5), "text", self.received)
        self.assertTrue(result["suppress"])
        self.assertEqual(result["next_action"], "human_review")

    def test_fiscal_quarter_goes_to_a_person(self):
        result = build_result(answer("not_interested", when("fiscal_quarter", quarter=3)), "text", self.received)
        self.assertTrue(result["needs_review"])
        self.assertIsNone(result["follow_up_date"])


class OptOutSafetyNet(unittest.TestCase):
    def test_model_mislabels_an_opt_out(self):
        reply = "We're happy with what we have, so please stop emailing me. Great new year!"
        result = build_result(answer("not_interested", confidence=0.95), reply, date(2026, 12, 22))
        self.assertTrue(result["suppress"])
        self.assertEqual(result["suppress_reason"], "opt_out")
        self.assertEqual(result["next_action"], "human_review")
        self.assertEqual(result["category"], "not_interested")  # kept, so the mistake is visible

    def test_clear_opt_outs_in_english_and_spanish(self):
        for reply in ["unsubscribe", "STOP", "Not interested, stop reaching out.",
                      "I don't want to receive these emails.", "Ya no me escriban.", "Hi. Please unsubscribe me.", "Take me off your mailing list",
                      "Wrong person. Take me off this.", "Don\u2019t contact me again.",
                      "We're good, no more of these please.", "Por favor quíteme de su lista.",
                      "No me vuelva a escribir.", "Quiero darme de baja.", "Deje de enviarme correos.",
                      "No me envíe más correos."]:
            self.assertTrue(has_opt_out(reply), reply)

    def test_lookalikes_are_not_opt_outs(self):
        for reply in ["Our payroll vendor won't stop emailing me. Can you do better?",
                      "Please don't remove me from your list, just try again in April.",
                      "Can employees opt out of paper pay stubs?",
                      "We need to stop sending emails to terminated staff. Can your tool do that?",
                      "Don't email me the deck, let's meet instead.",
                      "¿Cómo se da de baja a un empleado en su sistema?",
                      "Send pricing.\n\nOn Mon, Dec 21, 2026 at 9:02 AM Sam wrote:\n> Hi\n> Unsubscribe",
                      "Mándeme precios.\n\nEl lun, 21 dic 2026, Sam escribió:\nHola\nUnsubscribe"]:
            self.assertFalse(has_opt_out(reply), reply)


if __name__ == "__main__":
    unittest.main()
