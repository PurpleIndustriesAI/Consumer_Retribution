"""Astra 6.2. Neutral synthetic tests only; no user data or network."""
from dataclasses import replace
import unittest

from Review_States import (
    CaseGrant, Connection, Correction, Draft, ExactPolicy, LearningReview,
    OwnerReview, PreviousEffect, Receipt, Scope, State,
    next_case_review, next_learning_review,
)

MOCK_NOW = 1000
MOCK_EXPIRY = 1050
SCOPE = Scope("demo_account", "demo_case", "demo_support")
FOREIGN = replace(SCOPE, recipient="another_address")
GRANT = CaseGrant(SCOPE, MOCK_EXPIRY)
DRAFT = Draft.from_review_bytes(SCOPE, 1, b"Please share the status of the existing case.")
EDIT = Draft.from_review_bytes(SCOPE, 2, b"Please confirm the next step for the existing case.")
REVIEW = OwnerReview(DRAFT, MOCK_EXPIRY)
POLICY = ExactPolicy(SCOPE, "existing_case_status", DRAFT.content_sha256, 3, MOCK_EXPIRY)
PRIOR = PreviousEffect("fake_attempt", DRAFT)
RECEIPT = Receipt("fake_attempt", DRAFT, "fake_message")
LEARN = Correction("owner_reviewed_neutral_lesson", "neutral_correction", 1, 2, "a"*64, "b"*64)
LEARN_REVIEW = LearningReview(LEARN, True, True, MOCK_EXPIRY)
_UNSPECIFIED = object()


def decide(selected=DRAFT, latest=_UNSPECIFIED, authority=REVIEW, grant=GRANT,
           actual=SCOPE, connection=Connection.OFFICIAL_READY, now=MOCK_NOW, **more):
    if latest is _UNSPECIFIED:
        latest = selected
    return next_case_review(connection, grant, actual, latest, selected, now,
                            authority=authority, **more)


class CaseTests(unittest.TestCase):
    def test_exact_owner_approval_is_for_manual_review(self):
        self.assertIs(decide(), State.READY_FOR_OWNER_MANUAL_REVIEW)

    def test_read_review_is_scoped_to_one_case(self):
        self.assertIs(decide(selected=None, authority=None), State.READY_FOR_CASE_READ_REVIEW)
        self.assertIs(decide(selected=None, authority=None, actual=FOREIGN), State.HOLD_SCOPE)

    def test_wrong_account_holds(self):
        self.assertIs(decide(actual=replace(SCOPE, account="other_account")), State.HOLD_SCOPE)

    def test_wrong_case_holds(self):
        self.assertIs(decide(actual=replace(SCOPE, case="other_case")), State.HOLD_SCOPE)

    def test_wrong_recipient_holds(self):
        self.assertIs(decide(actual=FOREIGN), State.HOLD_SCOPE)

    def test_non_official_route_holds(self):
        self.assertIs(decide(actual=replace(SCOPE, route="public_ticket")), State.HOLD_SCOPE)

    def test_multiple_recipients_are_not_a_scope(self):
        self.assertIs(decide(actual=replace(SCOPE, recipient="demo_support,other")), State.HOLD_SCOPE)

    def test_unsupported_connection_and_each_barrier_hold(self):
        for reason in Connection:
            if reason is not Connection.OFFICIAL_READY:
                with self.subTest(reason=reason):
                    self.assertIs(decide(connection=reason), State.HOLD_CONNECTION)

    def test_text_cannot_claim_an_official_connection(self):
        self.assertIs(decide(connection="OFFICIAL_READY"), State.HOLD_CONNECTION)

    def test_no_approval_is_not_a_permission(self):
        self.assertIs(decide(authority=None), State.HOLD_DRAFT_REVIEW)

    def test_stale_revision_holds(self):
        self.assertIs(decide(latest=EDIT), State.HOLD_DRAFT_REVIEW)

    def test_revised_body_requires_new_exact_approval(self):
        self.assertIs(decide(selected=EDIT), State.HOLD_DRAFT_REVIEW)
        self.assertIs(decide(selected=EDIT, authority=OwnerReview(EDIT, MOCK_EXPIRY)),
                      State.READY_FOR_OWNER_MANUAL_REVIEW)

    def test_same_revision_changed_bytes_do_not_match_old_approval(self):
        other = Draft.from_review_bytes(SCOPE, 1, b"Please close the case.")
        self.assertIs(decide(selected=other), State.HOLD_DRAFT_REVIEW)

    def test_revoked_and_expired_grants_hold(self):
        self.assertIs(decide(grant=replace(GRANT, revoked=True)), State.HOLD_SCOPE)
        self.assertIs(decide(now=MOCK_EXPIRY), State.HOLD_SCOPE)

    def test_revoked_and_expired_approval_hold(self):
        self.assertIs(decide(authority=replace(REVIEW, revoked=True)), State.HOLD_DRAFT_REVIEW)
        self.assertIs(decide(authority=replace(REVIEW, expires=MOCK_NOW)), State.HOLD_DRAFT_REVIEW)

    def test_plain_message_assertion_is_not_review(self):
        self.assertIs(decide(authority={"owner": True, "approved": True}), State.HOLD_DRAFT_REVIEW)

    def test_template_policy_still_manual_only(self):
        self.assertIs(decide(authority=POLICY, verified_policy_revision=3), State.POLICY_MATCH_FOR_MANUAL_REVIEW_ONLY)

    def test_template_policy_requires_current_official_policy_revision(self):
        for bad in (None, 2, True, "3"):
            with self.subTest(bad=bad):
                self.assertIs(decide(authority=POLICY, verified_policy_revision=bad), State.HOLD_DRAFT_REVIEW)

    def test_template_policy_draft_cannot_be_edited(self):
        self.assertIs(decide(selected=EDIT, authority=POLICY, verified_policy_revision=3), State.HOLD_DRAFT_REVIEW)

    def test_template_policy_has_exact_recipient_and_intent(self):
        for bad in (replace(POLICY, scope=FOREIGN),
                    replace(POLICY, intent="close_case"),
                    replace(POLICY, expires=MOCK_NOW),
                    replace(POLICY, revoked=True)):
            with self.subTest(bad=bad):
                self.assertIs(decide(authority=bad, verified_policy_revision=3), State.HOLD_DRAFT_REVIEW)

    def test_uncertain_effect_cannot_take_either_approval_path(self):
        self.assertIs(decide(previous=PRIOR), State.HOLD_PRIOR_POSSIBLE_EFFECT)
        self.assertIs(decide(previous=PRIOR, authority=POLICY, verified_policy_revision=3),
                      State.HOLD_PRIOR_POSSIBLE_EFFECT)

    def test_mismatched_or_unsolicited_receipts_hold(self):
        for bad in (replace(RECEIPT, correlation="other_attempt"),
                    replace(RECEIPT, observed_draft=EDIT),
                    replace(RECEIPT, observed_draft=replace(DRAFT, scope=FOREIGN)),
                    replace(RECEIPT, destination_message="")):
            with self.subTest(bad=bad):
                self.assertIs(decide(previous=PRIOR, receipt=bad), State.HOLD_PRIOR_POSSIBLE_EFFECT)
        self.assertIs(decide(receipt=RECEIPT), State.HOLD_PRIOR_POSSIBLE_EFFECT)

    def test_official_receipt_matches_and_never_reopens_send(self):
        for attempt in range(2):
            with self.subTest(attempt=attempt):
                self.assertIs(decide(previous=PRIOR, receipt=RECEIPT), State.PRIOR_RECEIPT_MATCHED)
        self.assertIs(decide(previous=PRIOR, receipt=RECEIPT, actual=FOREIGN), State.HOLD_PRIOR_POSSIBLE_EFFECT)
        self.assertIs(decide(previous=PRIOR, receipt=RECEIPT, grant=replace(GRANT, revoked=True)),
                      State.HOLD_PRIOR_POSSIBLE_EFFECT)

    def test_indeterminate_or_expired_identity_never_reconciles(self):
        self.assertIs(decide(previous=PRIOR, receipt=RECEIPT, connection=Connection.NEEDS_MFA),
                      State.HOLD_PRIOR_POSSIBLE_EFFECT)
        self.assertIs(decide(previous=PRIOR, receipt=RECEIPT, now=MOCK_EXPIRY),
                      State.HOLD_PRIOR_POSSIBLE_EFFECT)

    def test_source_text_and_ordered_bytes_are_not_same_authority(self):
        second = Draft.from_review_bytes(SCOPE, 1, b"Please share the status of the existing case.\n")
        self.assertNotEqual(DRAFT.content_sha256, second.content_sha256)
        self.assertIs(decide(selected=second), State.HOLD_DRAFT_REVIEW)

    def test_reject_unsafe_draft_construction_inputs(self):
        for scope, revision, body in ((FOREIGN, True, b"neutral"), (SCOPE, 0, b"neutral"),
                (SCOPE, 1, b""), (SCOPE, 1, b"z"*12001), (SCOPE, 1, b"\xff")):
            with self.subTest(revision=revision, size=len(body)):
                with self.assertRaises(ValueError):
                    Draft.from_review_bytes(scope, revision, body)


class LearningTests(unittest.TestCase):
    def test_exact_reviewed_generic_lesson_eligible_for_human_edit(self):
        self.assertIs(next_learning_review(LEARN, 1, LEARN_REVIEW, MOCK_NOW), State.ELIGIBLE_FOR_HUMAN_SKILL_UPDATE)

    def test_untrusted_ticket_text_cannot_become_a_lesson(self):
        bad = replace(LEARN, evidence_category="support_message")
        self.assertIs(next_learning_review(bad, 1, replace(LEARN_REVIEW, correction=bad), MOCK_NOW), State.HOLD_LEARNING_REVIEW)

    def test_stale_skill_version_cannot_overwrite(self):
        self.assertIs(next_learning_review(LEARN, 2, LEARN_REVIEW, MOCK_NOW), State.OTHER_VERSION_REQUIRED)

    def test_missing_owner_review_or_unverified_fixtures_hold(self):
        for bad in (None, replace(LEARN_REVIEW, passed_neutral_regressions=False),
                    replace(LEARN_REVIEW, reviewed_private_and_public_split=False),
                    replace(LEARN_REVIEW, revoked=True),
                    replace(LEARN_REVIEW, expires=MOCK_NOW)):
            with self.subTest(bad=bad):
                self.assertIs(next_learning_review(LEARN, 1, bad, MOCK_NOW), State.HOLD_LEARNING_REVIEW)

    def test_changed_candidate_and_regressions_must_return_for_review(self):
        for revision in (replace(LEARN, candidate_sha256="c"*64),
                    replace(LEARN, regression_sha256="d"*64)):
            with self.subTest(revision=revision):
                self.assertIs(next_learning_review(revision, 1, LEARN_REVIEW, MOCK_NOW), State.HOLD_LEARNING_REVIEW)

    def test_nonconsecutive_revision_cannot_skip(self):
        candidate = replace(LEARN, new_version=3)
        self.assertIs(next_learning_review(candidate, 1, replace(LEARN_REVIEW, correction=candidate), MOCK_NOW),
                      State.HOLD_LEARNING_REVIEW)


if __name__ == "__main__":
    unittest.main()
