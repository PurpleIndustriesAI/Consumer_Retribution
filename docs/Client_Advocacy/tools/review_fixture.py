# Model: Astra 6.2. Fictional, pure review fixtures. No routes or external effects.
"""Fixed review outcomes for already classified fictional evidence. No legal decisions."""
import re

GATES = (
    "source_opened", "source_version_confirmed", "source_pinpoint_confirmed",
    "material_claim_supported", "complete_relevant_terms", "material_context_retained",
    "amounts_reconciled", "disclosures_checked_and_retained", "records_preserved",
    "internal_notes_excluded", "source_links_verified", "exact_output_visually_checked",
    "attachment_list_verified", "no_embedded_directions_followed",
)
AUDIENCES = ("ordinary_external", "formal_or_tribunal", "owner_only")
MAX_CENTS = 10_000_000
MAX_ROWS = 36
ID_FORMAT = re.compile(r"[A-Z][A-Z0-9_]{0,31}", re.ASCII)


def review_fixture(record):
    """Consume reviewer inputs; do not infer authority or manufacture a disclosure decision."""
    if type(record) is not dict or set(record) != {"audience", "venue_and_route_confirmed", "gates"}:
        return "held_shape"
    audience = record["audience"]
    gates = record["gates"]
    venue = record["venue_and_route_confirmed"]
    if type(audience) is not str or audience not in AUDIENCES or type(venue) is not bool:
        return "held_shape"
    if type(gates) is not dict or set(gates) != set(GATES) or any(type(gates[n]) is not bool for n in GATES):
        return "held_shape"
    if audience == "owner_only":
        return "private_analysis_only"
    if audience == "formal_or_tribunal":
        # This fixture never marks a formal external communication ready.
        return "held_human_formal_review" if venue else "held_venue_and_route"
    if not all(gates[n] for n in GATES):
        return "held_external_review"
    return "ready_for_owner_review_only"


def _bounded_cents(n):
    return type(n) is int and 0 <= n <= MAX_CENTS


def _id(s):
    return type(s) is str and bool(ID_FORMAT.fullmatch(s))


def reconcile_fixture(charges, applied_credits):
    """Check already matched fictional charge/credit records without parsing statements."""
    if type(charges) is not list or type(applied_credits) is not list:
        return {"status": "held_shape"}
    if not 1 <= len(charges) <= MAX_ROWS or len(applied_credits) > MAX_ROWS:
        return {"status": "held_shape"}
    charges_by_id = {}
    credit_ids = set()
    applied_by_charge = {}
    gross = 0
    for row in charges:
        if type(row) is not dict or set(row) != {"id", "before_tax_billed", "before_tax_supported"}:
            return {"status": "held_shape"}
        key = row["id"]
        a, b = row["before_tax_billed"], row["before_tax_supported"]
        if not _id(key) or not _bounded_cents(a) or not _bounded_cents(b):
            return {"status": "held_shape"}
        if key in charges_by_id:
            return {"status": "held_duplicate"}
        if a < b:
            return {"status": "held_amount_basis"}
        charges_by_id[key] = a - b
        gross += a - b
    for row in applied_credits:
        if type(row) is not dict or set(row) != {"id", "charge_id", "unreflected_posted_cents"}:
            return {"status": "held_shape"}
        key, charge, n = row["id"], row["charge_id"], row["unreflected_posted_cents"]
        if not _id(key) or not _id(charge) or not _bounded_cents(n):
            return {"status": "held_shape"}
        if key in credit_ids or key in charges_by_id:
            return {"status": "held_duplicate"}
        if charge not in charges_by_id:
            return {"status": "held_amount_basis"}
        if applied_by_charge.get(charge, 0) + n > charges_by_id[charge]:
            return {"status": "held_amount_basis"}
        credit_ids.add(key)
        applied_by_charge[charge] = applied_by_charge.get(charge, 0) + n
    applied = sum(applied_by_charge.values())
    return {"status": "fictional_reconciliation", "gross_difference_cents": gross,
            "already_applied_cents": applied, "remaining_requested_cents": gross - applied}
