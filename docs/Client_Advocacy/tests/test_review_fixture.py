# Model: Astra 6.2. Only neutral offline structural and numeric tests.
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIB = runpy.run_path(str(ROOT / "tools/review_fixture.py"))
GATES = LIB["GATES"]
review = LIB["review_fixture"]
reconcile = LIB["reconcile_fixture"]


class Highlight(HTMLParser):
    def __init__(self):
        super().__init__()
        self.mark_depth = 0
        self.mark = []
        self.tags = []
        self.links = []
        self.handlers = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.handlers.extend(n for n, _ in attrs if n.startswith("on"))
        if tag == "mark":
            self.mark_depth += 1
        if tag == "a":
            self.links.append((len(self.tags), dict(attrs)["href"]))

    def handle_endtag(self, tag):
        if tag == "mark":
            self.mark_depth -= 1

    def handle_data(self, data):
        if self.mark_depth:
            self.mark.append(data)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.record = {"audience": "ordinary_external", "venue_and_route_confirmed": False,
                       "gates": dict.fromkeys(GATES, True)}
        self.charges = [
            {"id": "B1", "before_tax_billed": 6950, "before_tax_supported": 4200},
            {"id": "B2", "before_tax_billed": 6950, "before_tax_supported": 4200},
        ]
        self.credits = [{"id": "C1", "charge_id": "B1", "unreflected_posted_cents": 1000}]

    def test_ready_is_review_only(self):
        self.assertEqual(review(self.record), "ready_for_owner_review_only")

    def test_owner_only_has_no_release_state(self):
        self.record["audience"] = "owner_only"
        self.assertEqual(review(self.record), "private_analysis_only")

    def test_formal_needs_verified_scope(self):
        self.record["audience"] = "formal_or_tribunal"
        self.assertEqual(review(self.record), "held_venue_and_route")

    def test_formal_always_needs_human(self):
        self.record.update(audience="formal_or_tribunal", venue_and_route_confirmed=True)
        self.assertEqual(review(self.record), "held_human_formal_review")

    def test_each_evidentiary_gate_fails_closed(self):
        for name in GATES:
            with self.subTest(name=name):
                candidate = deepcopy(self.record)
                candidate["gates"][name] = False
                self.assertEqual(review(candidate), "held_external_review")

    def test_malformed_nonboolean_flag(self):
        self.record["gates"]["material_claim_supported"] = "yes"
        self.assertEqual(review(self.record), "held_shape")

    def test_unknown_top_level_key_not_echoed(self):
        self.record["internal"] = "Fictional private strategy"
        self.assertEqual(review(self.record), "held_shape")

    def test_unknown_audience_not_echoed(self):
        self.record["audience"] = "arbitrary payload"
        self.assertEqual(review(self.record), "held_shape")

    def test_missing_disclosure_field(self):
        del self.record["gates"]["disclosures_checked_and_retained"]
        self.assertEqual(review(self.record), "held_shape")

    def test_exact_fictional_math(self):
        self.assertEqual(reconcile(self.charges, self.credits),
                         {"status": "fictional_reconciliation", "gross_difference_cents": 5500,
                          "already_applied_cents": 1000, "remaining_requested_cents": 4500})

    def test_duplicate_charge_held(self):
        self.assertEqual(reconcile(self.charges + self.charges[:1], self.credits),
                         {"status": "held_duplicate"})

    def test_duplicate_credit_held(self):
        self.assertEqual(reconcile(self.charges, self.credits * 2), {"status": "held_duplicate"})

    def test_credit_cannot_reuse_charge_source_id(self):
        self.credits[0]["id"] = "B2"
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_duplicate"})

    def test_offer_cap_not_a_credit(self):
        self.credits[0]["advertised_cap_cents"] = 8000
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_shape"})

    def test_amount_segment_timestamp_needs_same_source(self):
        self.credits[0]["charge_id"] = "UNKNOWN_PERIOD"
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_amount_basis"})

    def test_amount_refuses_excess_posted_credit(self):
        self.credits[0]["unreflected_posted_cents"] = 2751
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_amount_basis"})

    def test_refuses_reflection_ambiguity(self):
        self.credits[0]["posted_or_reflected_cents"] = self.credits[0].pop("unreflected_posted_cents")
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_shape"})

    def test_refuses_huge_and_boolean_cents(self):
        for value in (10**800, False, 4.25, "6", -1):
            with self.subTest(value_type=type(value)):
                q = deepcopy(self.charges)
                q[0]["before_tax_billed"] = value
                self.assertEqual(reconcile(q, self.credits), {"status": "held_shape"})

    def test_source_ids_have_strict_bounds(self):
        self.charges[0]["id"] = "A" * 100
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_shape"})

    def test_zero_and_excessive_number_of_rows_held(self):
        for rows in ([], self.charges * 19):
            self.assertEqual(reconcile(rows, []), {"status": "held_shape"})

    def test_negative_comparison_is_not_a_refund(self):
        self.charges[0]["before_tax_billed"] = 4199
        self.assertEqual(reconcile(self.charges, self.credits), {"status": "held_amount_basis"})

    def test_final_highlight_contains_full_source_in_context(self):
        text = (ROOT / "examples/Fictional_Exhibit_Highlight.html").read_text()
        workbook = (ROOT / "examples/Fictional_Exhibit_Workbook.md").read_text()
        p = Highlight()
        p.feed(text)
        full = "".join(p.mark)
        self.assertTrue(full.startswith("An open subscription with confirmed enrollment"))
        self.assertTrue(full.endswith("optional retrieval or media charges."))
        self.assertIn(full, workbook)
        self.assertEqual(p.mark_depth, 0)
        self.assertLess(p.links[0][0], p.tags.index("mark"))
        self.assertFalse(p.handlers)
        self.assertTrue(set(p.tags).isdisjoint({"script", "form", "iframe", "object", "img"}))
        self.assertNotIn("overflow:hidden", text.replace(" ", "").lower())

    def test_logical_counts_are_input_order_independent(self):
        self.assertEqual(reconcile(self.charges, self.credits), reconcile(self.charges[::-1], self.credits))

    def test_workbook_does_not_assert_a_false_attachment(self):
        text = (ROOT / "examples/Fictional_Exhibit_Workbook.md").read_text()
        draft = text.split("## Proposed external wording", 1)[1].split("## Internal review sample", 1)[0]
        body = draft.strip().split("\n\n", 1)[0]
        self.assertNotIn("attached", body)
        self.assertIn("$45.00", body)
        self.assertNotIn("$80", body)
