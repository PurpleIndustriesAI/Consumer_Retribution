"""Astra 6.2. Offline synthetic reference. Has no I/O or connector entry point."""
from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
import re


class Connection(Enum):
    OFFICIAL_READY = "OFFICIAL_READY"
    UNSUPPORTED = "UNSUPPORTED"
    NEEDS_SIGN_IN = "NEEDS_SIGN_IN"
    NEEDS_MFA = "NEEDS_MFA"
    CHALLENGE = "CHALLENGE"
    RATE_LIMITED = "RATE_LIMITED"
    REFUSED = "REFUSED"


class State(Enum):
    READY_FOR_CASE_READ_REVIEW = "READY_FOR_CASE_READ_REVIEW"
    HOLD_CONNECTION = "HOLD_CONNECTION"
    HOLD_SCOPE = "HOLD_SCOPE"
    HOLD_DRAFT_REVIEW = "HOLD_DRAFT_REVIEW"
    HOLD_PRIOR_POSSIBLE_EFFECT = "HOLD_PRIOR_POSSIBLE_EFFECT"
    READY_FOR_OWNER_MANUAL_REVIEW = "READY_FOR_OWNER_MANUAL_REVIEW"
    POLICY_MATCH_FOR_MANUAL_REVIEW_ONLY = "POLICY_MATCH_FOR_MANUAL_REVIEW_ONLY"
    PRIOR_RECEIPT_MATCHED = "PRIOR_RECEIPT_MATCHED"
    OTHER_VERSION_REQUIRED = "OTHER_VERSION_REQUIRED"
    HOLD_LEARNING_REVIEW = "HOLD_LEARNING_REVIEW"
    ELIGIBLE_FOR_HUMAN_SKILL_UPDATE = "ELIGIBLE_FOR_HUMAN_SKILL_UPDATE"


ID = re.compile(r"[a-z][a-z0-9_]{0,47}")
DIGEST = re.compile(r"[0-9a-f]{64}")
PRIVATE_ROUTE = "official_private_case_reply"
ALLOWED_REPLY_INTENT = "existing_case_status"
MAX_DRAFT_BYTES = 12_000


def ident(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def valid_clock(now):
    return type(now) is int and now >= 0


def expires_after(expiry, now):
    return valid_clock(now) and type(expiry) is int and expiry > now


def positive_revision(value):
    return type(value) is int and value > 0


@dataclass(frozen=True)
class Scope:
    account: str
    case: str
    recipient: str
    route: str = PRIVATE_ROUTE

    def valid(self):
        return self.route == PRIVATE_ROUTE and all(ident(x) for x in (self.account, self.case, self.recipient))


@dataclass(frozen=True)
class CaseGrant:
    # Supplied by verified owner/session policy, never by ticket text or model.
    scope: Scope
    expires: int
    revoked: bool = False


@dataclass(frozen=True)
class Draft:
    scope: Scope
    revision: int
    content_sha256: str

    @classmethod
    def from_review_bytes(cls, scope, revision, body):
        if not isinstance(scope, Scope) or not scope.valid():
            raise ValueError("one exact private case scope required")
        if not positive_revision(revision) or type(body) is not bytes or not 0 < len(body) <= MAX_DRAFT_BYTES:
            raise ValueError("nonempty, bounded exact draft bytes and revision required")
        body.decode("utf-8", "strict")
        return cls(scope, revision, sha256(body).hexdigest())

    def valid(self):
        return (isinstance(self.scope, Scope) and self.scope.valid()
                and positive_revision(self.revision) and digest(self.content_sha256))


@dataclass(frozen=True)
class OwnerReview:
    # Only an independently verified owner approval record binds exact reviewed bytes.
    draft: Draft
    expires: int
    revoked: bool = False


@dataclass(frozen=True)
class ExactPolicy:
    # In a real implementation these properties must come from verified official
    # semantics and owner configuration, not a claimed badge, response or header.
    scope: Scope
    intent: str
    template_sha256: str
    policy_revision: int
    expires: int
    revoked: bool = False


@dataclass(frozen=True)
class PreviousEffect:
    # Intent/uncertain record already retained; never infer no effect from silence.
    correlation: str
    draft: Draft


@dataclass(frozen=True)
class Receipt:
    # A proved official case receipt, not provider prose or an HTTP status alone.
    correlation: str
    observed_draft: Draft
    destination_message: str


def next_case_review(connection, grant, observed_scope, latest, selected, now, *,
                     authority=None, verified_policy_revision=None,
                     previous=None, receipt=None):
    """Return an offline review state. No state authorizes automated sending."""
    if previous is not None or receipt is not None:
        if (isinstance(previous, PreviousEffect) and isinstance(receipt, Receipt)
                and isinstance(previous.draft, Draft) and previous.draft.valid()
                and connection is Connection.OFFICIAL_READY
                and isinstance(grant, CaseGrant) and grant.scope == previous.draft.scope
                and observed_scope == previous.draft.scope
                and grant.revoked is False and expires_after(grant.expires, now)
                and ident(receipt.correlation) and receipt.correlation == previous.correlation
                and receipt.observed_draft == previous.draft
                and ident(receipt.destination_message)):
            return State.PRIOR_RECEIPT_MATCHED
        return State.HOLD_PRIOR_POSSIBLE_EFFECT
    if connection is not Connection.OFFICIAL_READY:
        return State.HOLD_CONNECTION
    if (not isinstance(grant, CaseGrant) or not isinstance(observed_scope, Scope) or not observed_scope.valid()
            or grant.scope != observed_scope or grant.revoked is not False or not expires_after(grant.expires, now)):
        return State.HOLD_SCOPE
    if selected is None and latest is None:
        return State.READY_FOR_CASE_READ_REVIEW
    if (not isinstance(selected, Draft) or not selected.valid()
            or selected != latest or selected.scope != observed_scope):
        return State.HOLD_DRAFT_REVIEW
    if isinstance(authority, OwnerReview):
        if authority.draft == selected and authority.revoked is False and expires_after(authority.expires, now):
            return State.READY_FOR_OWNER_MANUAL_REVIEW
    if isinstance(authority, ExactPolicy):
        if (authority.scope == observed_scope and authority.intent == ALLOWED_REPLY_INTENT
                and authority.template_sha256 == selected.content_sha256
                and positive_revision(authority.policy_revision)
                and positive_revision(verified_policy_revision)
                and authority.policy_revision == verified_policy_revision
                and authority.revoked is False and expires_after(authority.expires, now)):
            return State.POLICY_MATCH_FOR_MANUAL_REVIEW_ONLY
    return State.HOLD_DRAFT_REVIEW


@dataclass(frozen=True)
class Correction:
    # No raw support messages or personal notes. These fields refer only to a
    # generic, manually redacted lesson and neutral retained fixture set.
    evidence_category: str
    private_correction_ref: str
    old_version: int
    new_version: int
    candidate_sha256: str
    regression_sha256: str

    def valid(self):
        return (self.evidence_category == "owner_reviewed_neutral_lesson"
                and ident(self.private_correction_ref)
                and positive_revision(self.old_version) and positive_revision(self.new_version)
                and self.new_version == self.old_version + 1
                and digest(self.candidate_sha256) and digest(self.regression_sha256))


@dataclass(frozen=True)
class LearningReview:
    correction: Correction
    reviewed_private_and_public_split: bool
    passed_neutral_regressions: bool
    expires: int
    revoked: bool = False


def next_learning_review(candidate, current_version, approved, now):
    """Return eligibility for a deliberate human source edit, not remembered facts."""
    if (not isinstance(candidate, Correction) or not candidate.valid()
            or not positive_revision(current_version)):
        return State.HOLD_LEARNING_REVIEW
    if candidate.old_version != current_version:
        return State.OTHER_VERSION_REQUIRED
    if (not isinstance(approved, LearningReview) or approved.correction != candidate
            or approved.reviewed_private_and_public_split is not True
            or approved.passed_neutral_regressions is not True
            or approved.revoked is not False or not expires_after(approved.expires, now)):
        return State.HOLD_LEARNING_REVIEW
    return State.ELIGIBLE_FOR_HUMAN_SKILL_UPDATE
