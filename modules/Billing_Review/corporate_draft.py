"""Model: Astra 6.2. Synthetic role fixtures and local unsigned billing review. No directory or delivery."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

CONTACT_SCHEMA = "corporate_public_contacts_v1"
DRAFT_SCHEMA = "corporate_demand_draft_v1"
OUTPUT_SCHEMA = "corporate_demand_review_v1"
DRAFT_POLICY = "corporate_billing_draft_v4"
MAX_INPUT = 64 * 1024
REVIEW_AGE_DAYS = 30
REGISTRY_SHA256 = "252d3e419131ce02a20d97c7b016245bca228e808ef57ff83d9ad7e99384cd97"
HEX = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)
MONTH = re.compile(r"[0-9]{4}-(?:0[1-9]|1[0-2])\Z", re.ASCII)
REFUND_ISSUES = ("service_outage_full_refund", "equipment_full_refund")
ISSUE = {"billing_review", "duplicate_charge", "missing_credit", *REFUND_ISSUES}
STATUS = {"verified":"Documented", "claimed":"Reported, not independently confirmed",
          "estimated":"Estimated, not a confirmed charge"}
SERVICES = {"demo_mobile":"Business wireless","demo_wireline":"Business wireline",
            "demo_enterprise":"Enterprise service","demo_home_internet":"Residential Internet",
            "demo_home_phone":"Residential phone","demo_small_business":"Small business service"}
PUBLIC_ORG = {"mock_provider_a":"Example Provider A", "mock_provider_b":"Example Provider B"}
HOSTS = {"mock_provider_a":"provider-a.example.invalid", "mock_provider_b":"provider-b.example.invalid",
         "mock_agency":"agency.example.invalid", "mock_regional_consumer":"regional-consumer.example.invalid", "mock_regional_utility":"regional-utilities.example.invalid"}
SUBJECTS = {"equipment":"equipment", "service":"service", "fees":"fees", "taxes":"taxes", "other":"other billing"}
FACT_TYPE = {"charge":"Charge line", "payment":"Payment", "credit_promised":"Credit discussed",
             "credit_pending":"Credit pending", "credit_posted":"Credit posted", "refund_paid":"Refund payment"}
COMPAT = {"charge":{"provider_invoice"}, "payment":{"payment_record","provider_invoice"},
          "credit_promised":{"published_offer","provider_written_commitment"},
          "credit_pending":{"provider_written_commitment","provider_credit_notice"},
          "credit_posted":{"provider_invoice","provider_credit_notice"}, "refund_paid":{"payment_record"}}
UNRESOLVED_CREDITS = ("credit_promised","credit_pending")
ALL_TYPES = set.union(*COMPAT.values()) | {"owner_note","provider_adjustment_allocation"}
REMEDY = {"itemized_review":"Please provide an itemized account ledger and explain how these entries were applied.",
          "correct_invoice":"Please correct any error found and provide a revised written statement."}
MONTHS = "January February March April May June July August September October November December".split()


class Hold(ValueError):
    """A fixed local reason code; never contains user data."""


def require(check, reason):
    if not check:
        raise Hold(reason)


def keys(obj, required):
    require(type(obj) is dict and set(obj) == set(required.split()), "unknown_or_missing_field")
    return obj


def field_id(text, prefix):
    require(type(text) is str and re.fullmatch(prefix+r"[1-9][0-9]{0,3}", text, re.ASCII), "invalid_local_reference")
    return text


def raw_hash(value):
    return type(value) is str and HEX.fullmatch(value) is not None and value != "0"*64


def iso_day(value):
    require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value, re.ASCII), "invalid_calendar_date")
    try:
        dt = date.fromisoformat(value)
    except ValueError:
        raise Hold("invalid_calendar_date") from None
    require(2000 <= dt.year < 2100, "invalid_calendar_date")
    return dt


def fmt_day(day):
    return f"{MONTHS[day.month - 1]} {day.day}, {day.year}"


def fmt_month(month):
    m = iso_day(month+"-01")
    return f"{MONTHS[m.month - 1]} {m.year}"


def fmt_amount(cents):
    return f"${cents//100:,}.{cents%100:02d} USD"


def official_url(value, org):
    if type(value) is not str or len(value) > 512:
        return False
    try:
        p = urlsplit(value)
        return (p.scheme == "https" and p.netloc == HOSTS.get(org) and p.path.startswith("/")
                and not p.query and not p.fragment and p.geturl() == value
                and not any(c.isspace() for c in value))
    except ValueError:
        return False


@dataclass(frozen=True)
class Contact:
    channel_id: str
    organization: str
    role: str
    kind: str
    url: str
    source_url: str
    checked_on_utc: str
    published_phone: str | None
    applicability: str


def resolve_contact(registry, company_id, channel_id, checked_on, *, service, jurisdiction):
    """Package-pinned registry only. No recipient address supplied by letter input."""
    require(type(registry) is dict and registry.get("schema") == CONTACT_SCHEMA
            and type(registry.get("rows")) is list and len(registry["rows"]) <= 32, "contact_registry_invalid")
    require(type(company_id) is str and company_id in PUBLIC_ORG and type(channel_id) is str
            and len(channel_id) <= 50 and type(service) is str and service in SERVICES
            and jurisdiction in ("DEMO_NATIONAL","DEMO_REGION"), "contact_scope_invalid")
    matches = [r for r in registry["rows"] if type(r) is dict and r.get("channel_id") == channel_id]
    require(len(matches) == 1,"contact_not_found")
    row = keys(matches[0],"channel_id org organization role kind companies services jurisdiction url source_url published_phone verification_status checked_on_utc applicability")
    require(type(row["companies"]) is list and type(row["services"]) is list and company_id in row["companies"]
            and service in row["services"] and (row["jurisdiction"] == "DEMO_NATIONAL" or row["jurisdiction"] == jurisdiction),
            "contact_not_applicable")
    require(row["verification_status"] == "verified_public_role", "contact_pending")
    verified = iso_day(row["checked_on_utc"])
    require(0 <= (checked_on-verified).days <= REVIEW_AGE_DAYS, "contact_recheck_required")
    require(type(row["org"]) is str and row["kind"] in ("company_support","company_portal","agency_form")
            and official_url(row["source_url"], row["org"]) and official_url(row["url"], row["org"]), "contact_source_invalid")
    require(row["published_phone"] is None or type(row["published_phone"]) is str and
            re.fullmatch(r"[0-9]{3}-[0-9]{3}-[0-9]{4}",row["published_phone"],re.ASCII), "contact_source_invalid")
    for label in ("role","organization","applicability"):
        require(type(row[label]) is str and 1 <= len(row[label]) <= 380
                and all(c.isprintable() for c in row[label]),"contact_source_invalid")
    return Contact(row["channel_id"],row["organization"],row["role"],row["kind"],row["url"],
                   row["source_url"],row["checked_on_utc"],row["published_phone"],row["applicability"])


def _scope(row, case):
    require(all(row[k] == case[k] for k in ("company_id","service","billing_month","invoice_ref")),
            "evidence_scope_mismatch")


def _evidence(items, case):
    require(type(items) is list and len(items) <= 24, "evidence_limit")
    seen = {}
    for item in items:
        e = keys(item,"id type company_id service billing_month invoice_ref verification sha256 visibility")
        eid = field_id(e["id"],"E")
        require(eid not in seen, "duplicate_evidence_id")
        _scope(e,case)
        require(type(e["type"]) is str and e["type"] in ALL_TYPES
                and e["visibility"] in ("private_original","public_reviewed_derivative")
                and e["verification"] in ("owner_source_compared","reported"), "evidence_type_invalid")
        require(e["sha256"] is None or raw_hash(e["sha256"]), "evidence_hash_invalid")
        require(e["verification"] != "owner_source_compared" or raw_hash(e["sha256"]), "evidence_hash_required")
        seen[eid] = e
    return seen


def _facts(items, evidence, today):
    require(type(items) is list and 1 <= len(items) <= 20, "invoice_facts_required")
    result = {}; seen = set()
    for obj in items:
        f = keys(obj,"id entry_ref kind status subject date amount_minor evidenceIds")
        fid = field_id(f["id"],"F")
        require(fid not in seen,"duplicate_fact_id")
        seen.add(fid)
        ref = field_id(f["entry_ref"],"L")
        require(type(f["status"]) is str and f["status"] in STATUS
                and type(f["kind"]) is str and f["kind"] in FACT_TYPE
                and type(f["subject"]) is str and f["subject"] in SUBJECTS,"fact_type_invalid")
        when=iso_day(f["date"])
        require(when<=today and type(f["amount_minor"]) is int and 0 < f["amount_minor"] <= 100_000_000,
                "fact_amount_or_date_invalid")
        ids=f["evidenceIds"]
        require(type(ids) is list and len(ids) <= 8, "fact_evidence_invalid")
        ids=tuple(field_id(e,"E") for e in ids)
        require(len(ids) == len(set(ids)) and all(e in evidence for e in ids), "fact_evidence_invalid")
        documented=set()
        if f["status"] == "verified":
            require(ids, "verified_fact_missing_evidence")
            for eid in ids:
                e=evidence[eid]
                require(e["verification"]=="owner_source_compared" and e["visibility"]=="private_original"
                        and e["type"] in COMPAT[f["kind"]], "incompatible_verified_evidence")
                documented.add(eid)
        key=(f["kind"],f["status"],f["subject"],when,f["amount_minor"])
        previous=result.get(ref)
        if previous:
            require(previous[0]==key,"incompatible_evidence_for_same_entry")
            documented.update(previous[1])
        result[ref]=(key,documented)
    return result


def _source_rows(items,facts,evidence):
    """Reviewed canonical document digest and one based original row ordinal, never an alias."""
    require(type(items) is list and len(items)<=20,"source_row_review_unverified")
    provider_credit={"provider_written_commitment","provider_credit_notice"}
    roles={"charge":("invoice",{"provider_invoice"}),"payment":("payment",{"payment_record"}),
           "credit_promised":("pending",provider_credit),"credit_pending":("pending",provider_credit)}
    required={ref for ref,(key,_) in facts.items() if key[1]=="verified" and key[0] in roles}
    bindings={}
    coordinates=set()
    canonical={}
    for obj in items:
        row=keys(obj,"entry_ref evidence_id row_number verification")
        ref=field_id(row["entry_ref"],"L")
        eid=field_id(row["evidence_id"],"E")
        ordinal=row["row_number"]
        require(ref in required and ref not in bindings and type(ordinal) is int and 1<=ordinal<=100000
                and row["verification"]=="owner_compared_canonical_source_row","source_row_review_unverified")
        kind=facts[ref][0][0]
        role,compatible=roles[kind]
        require(eid in facts[ref][1] and evidence[eid]["type"] in compatible,"source_row_review_unverified")
        digest=evidence[eid]["sha256"]
        coordinate=(digest,ordinal)
        require(coordinate not in coordinates and (role not in canonical or canonical[role]==digest),
                "source_row_review_unverified")
        coordinates.add(coordinate)
        canonical[role]=digest
        bindings[ref]=coordinate
    require(set(bindings)==required and len(set(canonical.values()))==len(canonical),
            "source_row_review_unverified")
    return bindings


def _adjustment_allocations(items, facts, evidence, source_rows):
    """A pending adjustment is distinct only with a positive whole allocation comparison."""
    require(type(items) is list and len(items)<=12,"adjustment_allocation_limit")
    result={}
    proof_ids=set()
    proof_digests=set()
    sums={}
    for obj in items:
        row=keys(obj,"adjustment_ref charge_ref allocation evidence_id allocated_amount_minor")
        adj_ref=field_id(row["adjustment_ref"],"L")
        charge_ref=field_id(row["charge_ref"],"L")
        proof_id=field_id(row["evidence_id"],"E")
        adjustment=facts.get(adj_ref)
        charge=facts.get(charge_ref)
        proof=evidence.get(proof_id)
        require(adj_ref not in result and proof_id not in proof_ids and adj_ref!=charge_ref
                and adj_ref in source_rows and charge_ref in source_rows
                and row["allocation"]=="owner_compared_full_adjustment_allocation"
                and adjustment is not None and adjustment[0][0] in UNRESOLVED_CREDITS
                and adjustment[0][1]=="verified"
                and charge is not None and charge[0][:2]==("charge","verified")
                and proof is not None and proof["type"]=="provider_adjustment_allocation"
                and proof["verification"]=="owner_source_compared" and proof["visibility"]=="private_original",
                "adjustment_allocation_unverified")
        digest=proof["sha256"]
        amount=row["allocated_amount_minor"]
        require(digest not in proof_digests and digest not in {c[0] for c in source_rows.values()}
                and type(amount) is int and amount==adjustment[0][4] and amount<=charge[0][4],
                "adjustment_allocation_unverified")
        sums[charge_ref]=sums.get(charge_ref,0)+amount
        require(sums[charge_ref]<=charge[0][4],"adjustment_allocation_unverified")
        result[adj_ref]=charge_ref
        proof_ids.add(proof_id)
        proof_digests.add(digest)
    return result


def _credit_caution(facts, subject, total, charge_refs, allocations, rows_verified):
    # Different labels, amounts or entry aliases are not an allocation. A full
    # documented allocation to a different, separately verified charge is positive evidence.
    pending=any(key[0] in UNRESOLVED_CREDITS
                and (ref not in allocations or allocations[ref] in charge_refs)
                for ref,(key,_) in facts.items())
    if pending:
        return ("reconcile_pending_credit",
                "A promised or pending credit may apply. It is not proof of a posted credit or a paid refund. "
                "Please provide evidence of any posting, its date, and the exact billed item it covers. "
                "Please reconcile that allocation and state whether any amount remains eligible. "
                "No new amount is requested here.")
    # Keep V2 protection for posted/refunded entries. The pending allocation
    # contract does not allow disqualifying a previously posted credit.
    posted=[key for key,_ in facts.values() if key[0] in ("credit_posted","refund_paid")]
    if any(status=="verified" and item==subject and amount==total
           for _,status,item,_,amount in posted):
        return ("reconcile_posted_adjustment",
                "A documented credit or refund of the same category and amount may already cover this item. "
                "Please confirm its allocation and reconcile the item rather than applying a second credit or refund. "
                "If an eligible amount remains, please identify it in writing before another adjustment.")
    if posted:
        return ("reconcile_posted_adjustment",
                "A posted credit or refund was documented, reported or estimated for this invoice. "
                "The available records do not show how it was allocated. Please reconcile the credit before any adjustment "
                "and identify any eligible amount not already credited or refunded. No new amount is requested here.")
    if not rows_verified:
        return ("reconcile_source_rows",
                "Please confirm which original invoice and payment entries are separate and how they were applied. "
                "The source rows or their allocation have not been independently matched in this draft. "
                "No new amount is requested here.")
    return "conditional_amount_review",None


def _refund(case, facts, evidence, checked_on, allocations, rows_verified):
    service=case["issue"]=="service_outage_full_refund"
    fields="charge_ref payment_ref allocation"+(" reported_outage_from reported_outage_through" if service
                                                 else " reported_equipment_issue")
    scope=keys(case["refund_scope"],fields)
    charge_ref,payment_ref=(field_id(scope[k],"L") for k in ("charge_ref","payment_ref"))
    require(charge_ref!=payment_ref and scope["allocation"]=="owner_compared_charge_to_documented_payment",
            "refund_payment_scope_unverified")
    charge=facts.get(charge_ref)
    payment=facts.get(payment_ref)
    subject="service" if service else "equipment"
    require(charge is not None and charge[0][:3]==("charge","verified",subject),"refund_documented_charge_required")
    require(payment is not None and payment[0][0:2]==("payment","verified")
            and any(evidence[e]["type"]=="payment_record" for e in payment[1]),"refund_documented_payment_required")
    total=charge[0][4]
    require(payment[0][2]==subject and payment[0][4]==total,"refund_payment_scope_unverified")
    if service:
        start,end=(iso_day(scope[key]) for key in ("reported_outage_from","reported_outage_through"))
        month=iso_day(case["billing_month"]+"-01")
        period_end=month.replace(day=monthrange(month.year,month.month)[1])
        require(start<=end<=checked_on and start<=period_end and end>=month,"reported_outage_scope_unverified")
        reported=f"Reported, not independently confirmed: I report a service outage from {fmt_day(start)} through {fmt_day(end)}."
    else:
        labels={"returned":"the equipment was returned","not_received":"the equipment did not arrive",
                "defective":"the equipment did not work as expected"}
        issue=scope["reported_equipment_issue"]
        require(type(issue) is str and issue in labels,"reported_equipment_scope_unverified")
        reported="Reported, not independently confirmed: I report that "+labels[issue]+"."
    actions=[f"This request concerns only billed line {charge_ref} and its separately documented payment {payment_ref}, "
             "not the whole invoice and not an estimated loss."]
    monetary_status,note=_credit_caution(facts,subject,total,{charge_ref},allocations,rows_verified)
    if note:
        actions.append(note)
    else:
        actions.append(f"If you confirm this charge qualifies for a refund under the applicable terms and no credit or refund has "
                       f"already resolved it, please issue one full refund of {fmt_amount(total)} for this paid line only and "
                       "provide a written itemized decision.")
    return reported,actions,monetary_status


def draft_letter(registry, source, checked_on):
    """Return a neutral draft only. Fixed grammar means no free-text allegations or destinations."""
    refund_mode = type(source) is dict and source.get("issue") in REFUND_ISSUES
    fields = "schema company_id channel_id service jurisdiction audience scope_reviewed billing_month invoice_ref invoice_date issue remedy requested_reply_by facts evidence"
    has_allocations = type(source) is dict and "adjustment_allocations" in source
    has_source_rows = type(source) is dict and "source_rows" in source
    main = keys(source,fields + (" refund_scope" if refund_mode else "")
                + (" adjustment_allocations" if has_allocations else "")
                + (" source_rows" if has_source_rows else ""))
    require(main["schema"]==DRAFT_SCHEMA,"wrong_schema")
    require(main["audience"] in ("private_company","private_agency"),"public_draft_blocked")
    contact=resolve_contact(registry,main["company_id"],main["channel_id"],checked_on,
                            service=main["service"],jurisdiction=main["jurisdiction"])
    agency=contact.kind=="agency_form"
    require(main["audience"]==("private_agency" if agency else "private_company"), "recipient_audience_mismatch")
    require(main["scope_reviewed"] is True,"manual_applicability_confirmation_required")
    require(type(main["billing_month"]) is str and MONTH.fullmatch(main["billing_month"]),"invoice_month_required")
    invoice_date=iso_day(main["invoice_date"])
    require(invoice_date<=checked_on,"invoice_date_future")
    field_id(main["invoice_ref"],"I")
    require(type(main["issue"]) is str and main["issue"] in ISSUE and type(main["remedy"]) is str
            and main["remedy"] in REMEDY,"known_issue_and_remedy_required")
    due=None
    if main["requested_reply_by"] is not None:
        due=iso_day(main["requested_reply_by"])
        require(1 <= (due-checked_on).days <= 60,"requested_date_outside_range")
    evidence=_evidence(main["evidence"],main)
    facts=_facts(main["facts"],evidence,checked_on)
    rows_verified=False
    allocations={}
    try:
        bindings=_source_rows(main.get("source_rows",[]),facts,evidence)
        allocations=_adjustment_allocations(main.get("adjustment_allocations",[]),facts,evidence,bindings)
        rows_verified=True
    except Hold:
        # Insufficient provenance never turns an intake into a numeric request;
        # preserve the vetted fact text and a safe reconciliation draft.
        pass
    month=fmt_month(main["billing_month"]); provider=PUBLIC_ORG[main["company_id"]]
    lead=(f"I am asking your office to review a billing concern involving {provider}." if agency
          else f"I am asking {provider} to review the billing entries below.")
    lines=[f"To: {contact.organization}, {contact.role}", f"Subject: Billing review request for {month}", "",
           lead, f"Service: {SERVICES[main['service']]}. Billing period: {month}. Invoice dated {fmt_day(invoice_date)}.",
           f"Local invoice reference: {main['invoice_ref']} (not an account number).", ""]
    for status in STATUS:
        selected=[(ref,key,items) for ref,(key,items) in sorted(facts.items()) if key[1]==status]
        if not selected: continue
        lines.append(STATUS[status]+":")
        for ref, (kind,_,subject,when,total), _ in selected:
            lines.append(f"• {FACT_TYPE[kind]} for {SUBJECTS[subject]} on {fmt_day(when)}: {fmt_amount(total)}. Reference {ref}.")
        lines.append("")
    actions=[REMEDY[main["remedy"]]]
    monetary_status="no_amount_requested"
    if main["issue"]=="duplicate_charge":
        groups={}
        for ref,(key,_) in facts.items():
            kind,status,subject,when,total=key
            if kind=="charge" and status=="verified":
                groups.setdefault((subject,total),[]).append(ref)
        pairs=[(subject,total,refs) for (subject,total),refs in groups.items() if len(refs)==2]
        potential=[x for x in groups.values() if len(x)>=2]
        if len(pairs)==1 and len(potential)==1:
            subject,total,refs=pairs[0]
            actions.append(f"Please reconcile {', '.join(sorted(refs))}. Equal amounts do not show a duplicate by themselves.")
            monetary_status,credit_note=_credit_caution(facts,subject,total,set(refs),allocations,rows_verified)
            if credit_note:
                actions.append(credit_note)
            else:
                actions.append(f"If your records confirm one duplicate and it has not already been credited or refunded, "
                               f"please credit {fmt_amount(total)} once.")
        else:
            actions.append("Please verify whether a duplicate exists. I have not established a duplicate amount from these records.")
    if main["issue"]=="missing_credit":
        promised=[key for key,_ in facts.values() if key[0] in UNRESOLVED_CREDITS and key[1]=="verified"]
        posted=[key for key,_ in facts.values() if key[0] in ("credit_posted","refund_paid") and key[1]=="verified"]
        credited=any(p[2]==q[2] and p[4]==q[4] for p in promised for q in posted)
        if credited:
            actions.append("A credit of the same category and amount appears in the reviewed entries. "
                           "Please confirm its allocation rather than issuing a second credit based on this draft.")
        else:
            actions.append("Please identify any applicable credit, the amount and the posting date. "
                           "I am not treating an expected or undocumented credit as a confirmed amount due.")
    if refund_mode:
        reported, refund_actions, monetary_status = _refund(main, facts, evidence, checked_on, allocations, rows_verified)
        lines.extend([reported,""])
        actions.extend(refund_actions)
    if agency:
        lines.append("Requested resolution from the provider:")
    lines.extend(actions)
    if due:
        lines.append(f"If possible, please respond by {fmt_day(due)}. This is a requested reply date, not a legal deadline.")
    else:
        lines.append("Please let me know when you expect to provide a written response.")
    lines.extend(["","Thank you,","[Your name and appropriate private reply channel]"])
    return {"schema":OUTPUT_SCHEMA,"draft_policy":DRAFT_POLICY,"status":"private_draft_ready_for_owner_review","may_send":False,
            "directory_mode":"synthetic_fixture_only",
            "monetary_status":monetary_status,"contact":vars(contact),"draft":"\n".join(lines), "attachment_plan":{
             "attach_automatically":False,"private_original_refs":[i for i,e in sorted(evidence.items()) if e["visibility"]=="private_original"],
             "public_reviewed_derivative_refs":[i for i,e in sorted(evidence.items()) if e["visibility"]=="public_reviewed_derivative"],
             "public_export_in_this_tool":False,
             "instruction":"Inspect exact recipient, scope, attachments and metadata before sharing. Originals remain local; no attachment is selected."},
            "deadline_check":"Verify the actual provider agreement, invoice or agency procedure on the official source before filing. No statutory deadline is inferred.",
            "channel_check":("Synthetic route only. For any real agency, verify independently whether it may share complaint information." if agency
                             else "Synthetic route only. Verify the actual organization and data requirements independently.")}


def _unique(items):
    out={}
    for key,value in items:
        require(key not in out,"duplicate_input_field")
        out[key]=value
    return out


def _raw(data):
    require(type(data) is bytes and 0<len(data)<=MAX_INPUT,"input_size")
    return json.loads(data.decode("utf-8"),object_pairs_hook=_unique)


def main(argv=None, *, stdin=None, today=lambda:datetime.now(timezone.utc).date()):
    argv=sys.argv[1:] if argv is None else argv
    try:
        require(argv==["draft"],"usage_draft_from_stdin_only")
        location=Path(__file__).with_name("Synthetic_Directory.json")
        require(not location.is_symlink() and location.is_file(), "contact_registry_file_unavailable")
        with location.open("rb") as f:
            registry_bytes=f.read(MAX_INPUT+1)
        require(sha256(registry_bytes).hexdigest() == REGISTRY_SHA256, "contact_registry_hash_mismatch")
        registry=_raw(registry_bytes)
        stream=sys.stdin.buffer if stdin is None else stdin
        result=draft_letter(registry,_raw(stream.read(MAX_INPUT+1)),today())
        code=0
    except Hold as exc:
        result={"schema":OUTPUT_SCHEMA,"draft_policy":DRAFT_POLICY,"status":"held","reason":str(exc),"may_send":False};code=2
    except (OSError, ValueError, TypeError, RecursionError):
        result={"schema":OUTPUT_SCHEMA,"draft_policy":DRAFT_POLICY,"status":"held","reason":"input_or_registry_unavailable","may_send":False};code=2
    print(json.dumps(result,sort_keys=True,ensure_ascii=True,separators=(",",":")))
    return code


if __name__=="__main__":
    raise SystemExit(main())
