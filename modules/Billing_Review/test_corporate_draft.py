"""Model: Astra 6.2. Neutral fixtures, no real cases or outbound communication."""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import date
from io import StringIO, BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import corporate_draft as app

TODAY = date(2026,12,22)
REGISTRY = json.loads(Path(__file__).with_name("Synthetic_Directory.json").read_text())


def specimen():
    case = {"schema":app.DRAFT_SCHEMA,"company_id":"mock_provider_a","channel_id":"mock_provider_a_mobile",
            "service":"demo_mobile","jurisdiction":"DEMO_REGION","audience":"private_company",
            "scope_reviewed":True,"billing_month":"2026-12","invoice_ref":"I1",
            "invoice_date":"2026-12-10","issue":"duplicate_charge","remedy":"itemized_review",
            "requested_reply_by":"2027-01-05","evidence":[],"facts":[]}
    scope = {k:case[k] for k in ("company_id","service","billing_month","invoice_ref")}
    case["evidence"]=[dict(scope,id="E1",type="provider_invoice",verification="owner_source_compared",sha256="1"*64,visibility="private_original")]
    case["facts"]=[{"id":"F"+str(i),"entry_ref":"L"+str(i),"kind":"charge","status":"verified",
                    "subject":"service","date":"2026-12-10","amount_minor":2450,"evidenceIds":["E1"]} for i in (1,2)]
    return case


def refunded(issue="service_outage_full_refund"):
    case=specimen()
    case["issue"]=issue
    subject="service" if issue=="service_outage_full_refund" else "equipment"
    case["facts"][0]["subject"]=subject
    case["facts"][1].update(kind="payment",subject=subject,evidenceIds=["E2"],date="2026-12-11")
    case["evidence"].append(dict(case["evidence"][0],id="E2",type="payment_record",sha256="2"*64))
    base={"charge_ref":"L1","payment_ref":"L2","allocation":"owner_compared_charge_to_documented_payment"}
    if issue=="service_outage_full_refund":
        base.update(reported_outage_from="2026-12-03",reported_outage_through="2026-12-07")
    else:
        base.update(reported_equipment_issue="returned")
    case["refund_scope"]=base
    return case


def with_credit(case, status="verified", subject="service", amount=2450):
    case["facts"].append(dict(case["facts"][0],id="F3",entry_ref="L3",kind="credit_posted",
                              status=status,subject=subject,amount_minor=amount,date="2026-12-12"))
    return case


def with_unresolved(case, kind, status="verified", subject="service", amount=2450):
    with_credit(case,status,subject,amount)
    case["facts"][-1]["kind"]=kind
    if status=="verified":
        case["facts"][-1]["evidenceIds"]=["E3"]
        case["evidence"].append(dict(case["evidence"][0],id="E3",type="provider_written_commitment",sha256="3"*64))
    else:
        case["facts"][-1]["evidenceIds"]=[]
    return case


def with_attested_allocation(case, *, to_ref="L4"):
    if to_ref=="L4":
        # Deliberately use the same charge category with a different amount:
        # only the explicit reviewed allocation explains why it is separate.
        case["facts"].append(dict(case["facts"][0],id="F4",entry_ref="L4",amount_minor=7700))
    case["evidence"].append(dict(case["evidence"][0],id="E4",type="provider_adjustment_allocation",sha256="4"*64))
    case["adjustment_allocations"]=[{"adjustment_ref":"L3","charge_ref":to_ref,
                                     "allocated_amount_minor":case["facts"][2]["amount_minor"],
                                     "allocation":"owner_compared_full_adjustment_allocation","evidence_id":"E4"}]
    return case


def fixture_rows(case):
    """Use known ordinals only for this generated neutral fixture corpus."""
    rows={}
    for fact in case.get("facts",[]):
        if fact["status"]!="verified" or fact["kind"] not in ("charge","payment","credit_pending","credit_promised"):
            continue
        if not fact["evidenceIds"]:
            continue
        eid=fact["evidenceIds"][0]
        rows[fact["entry_ref"]]={"entry_ref":fact["entry_ref"],"evidence_id":eid,
                                 "row_number":int(fact["entry_ref"][1:]),
                                 "verification":"owner_compared_canonical_source_row"}
    return list(rows.values())


class Workflow(unittest.TestCase):
    def run_cli(self,case,today=TODAY):
        out=StringIO()
        if "source_rows" not in case:
            case=dict(case,source_rows=fixture_rows(case))
        payload=json.dumps(case).encode()
        with redirect_stdout(out):
            code=app.main(["draft"],stdin=BytesIO(payload),today=lambda:today)
        self.assertEqual(out.getvalue().count("\n"),1)
        return code,json.loads(out.getvalue())

    def assert_hold(self,case,reason,today=TODAY):
        code,r=self.run_cli(case,today)
        self.assertEqual((code,r["reason"],r["may_send"]),(2,reason,False))
        self.assertNotIn("draft",r)
        self.assertNotIn("contact",r)

    def test_direct_route_scope_and_requested_date(self):
        data=specimen()
        code,out=self.run_cli(data)
        self.assertEqual(code,0)
        self.assertEqual(out,self.run_cli(data)[1])
        self.assertEqual(out["contact"]["published_phone"],"212-555-0100")
        self.assertFalse(out["may_send"])
        self.assertIn("December 2026",out["draft"])
        self.assertIn("Invoice dated December 10, 2026",out["draft"])
        self.assertIn("January 5, 2027",out["draft"])
        self.assertIn("not a legal deadline",out["draft"])
        self.assertNotIn("30 days",out["draft"])

    def test_wrong_organization_service_or_role_never_yields_draft(self):
        self.assert_hold(dict(specimen(), channel_id="mock_provider_b_residential"),"contact_not_applicable")
        self.assert_hold(dict(specimen(),channel_id="mock_provider_a_wireline"),"contact_not_applicable")
        self.assert_hold(dict(specimen(),channel_id="unpublished_executive"),"contact_not_found")
        self.assert_hold(dict(specimen(),audience="private_agency"),"recipient_audience_mismatch")
        self.assert_hold(dict(specimen(),scope_reviewed=False),"manual_applicability_confirmation_required")

    def test_stale_and_future_directory_check(self):
        for today in (date(2027,2,8),date(2026,12,21)):
            self.assert_hold(specimen(),"contact_recheck_required",today)

    def test_pending_channel_does_not_invent_endpoint(self):
        self.assert_hold(dict(specimen(),company_id="mock_provider_b",channel_id="mock_provider_b_small_business",
                              service="demo_small_business"),"contact_pending")

    def test_registry_never_trusts_lookalike_domain(self):
        fake=deepcopy(REGISTRY)
        fake["rows"][0]["url"]="https://lookalike.example.invalid/checkout"
        with self.assertRaisesRegex(app.Hold,"contact_source_invalid"):
            app.draft_letter(fake,specimen(),TODAY)

    def test_cli_directory_must_match_exact_reviewed_bytes(self):
        with patch.object(app,"REGISTRY_SHA256","0"*64):
            self.assert_hold(specimen(),"contact_registry_hash_mismatch")

    def test_mock_agency_intake_remains_manual_and_not_direct_company(self):
        _,out=self.run_cli(dict(specimen(),channel_id="mock_agency_general_intake",audience="private_agency"))
        self.assertIn("To: Example Consumer Office",out["draft"])
        self.assertIn("may share",out["channel_check"])
        self.assertNotIn("30 days",out["draft"])
        self.assert_hold(dict(specimen(),channel_id="mock_regional_landline_intake",audience="private_agency"),
                         "contact_not_applicable")

    def test_equal_charges_get_conditional_once_only_credit_not_allegation(self):
        out=self.run_cli(specimen())[1]
        self.assertIn("Equal amounts do not show a duplicate by themselves",out["draft"])
        self.assertIn("please credit $24.50 USD once",out["draft"])

    def test_repeated_same_evidence_and_entry_is_not_a_second_charge(self):
        data=specimen()
        data["facts"][1]["entry_ref"]="L1"
        _,out=self.run_cli(data)
        self.assertEqual(out["draft"].count("Charge line"),1)
        self.assertNotIn("credit $24.50 USD once",out["draft"])

    def test_incompatible_amount_for_same_entry_blocks(self):
        data=specimen()
        data["facts"][1].update(entry_ref="L1", amount_minor=1234)
        self.assert_hold(data,"incompatible_evidence_for_same_entry")

    def test_wrong_evidence_scope_type_and_unsupported_verified_claim(self):
        data=specimen()
        data["evidence"][0]["company_id"]="mock_provider_b"
        self.assert_hold(data,"evidence_scope_mismatch")
        data=specimen()
        data["evidence"][0]["type"]="owner_note"
        self.assert_hold(data,"incompatible_verified_evidence")
        data=specimen()
        data["facts"][0]["evidenceIds"]=[]
        self.assert_hold(data,"verified_fact_missing_evidence")

    def test_claimed_and_estimated_have_separate_labels_no_refund_total(self):
        data=specimen()
        data["facts"][0]["status"]="claimed"
        data["facts"][1]["status"]="estimated"
        out=self.run_cli(data)[1]["draft"]
        self.assertIn("Reported, not independently confirmed",out)
        self.assertIn("Estimated, not a confirmed charge",out)
        self.assertNotIn("please credit $24.50 USD once",out)

    def test_matching_documented_credit_is_not_asked_for_twice(self):
        data=specimen()
        data["issue"]="missing_credit"
        data["facts"][0].update(kind="credit_promised",evidenceIds=["E2"])
        data["facts"][1].update(kind="credit_posted")
        data["evidence"].append(dict(data["evidence"][0],id="E2",type="provider_written_commitment",sha256="2"*64))
        self.assertIn("rather than issuing a second credit",self.run_cli(data)[1]["draft"])

    def test_public_draft_and_attachment_separation(self):
        data=specimen()
        data["evidence"].append(dict(data["evidence"][0],id="E2",visibility="public_reviewed_derivative",sha256="2"*64))
        _,out=self.run_cli(data)
        self.assertEqual(out["attachment_plan"]["private_original_refs"],["E1"])
        self.assertEqual(out["attachment_plan"]["public_reviewed_derivative_refs"],["E2"])
        self.assertFalse(out["attachment_plan"]["attach_automatically"])
        self.assertFalse(out["attachment_plan"]["public_export_in_this_tool"])
        self.assertNotIn("1"*64,json.dumps(out))
        self.assert_hold(dict(data,audience="public"),"public_draft_blocked")
        data["facts"][0]["evidenceIds"]=["E2"]
        self.assert_hold(data,"incompatible_verified_evidence")

    def test_duplicate_pair_with_matching_posted_credit_reconciles_without_second_credit(self):
        out=self.run_cli(with_credit(specimen()))[1]["draft"]
        self.assertIn("may already cover this item",out)
        self.assertIn("Please confirm its allocation",out)
        self.assertNotIn("please credit $24.50 USD once",out)

    def test_duplicate_pair_with_ambiguous_credit_never_subtracts_or_requests_amount(self):
        for status,subject,amount in (("verified","service",1000),("claimed","service",2450),
                                      ("estimated","other",1000)):
            with self.subTest(status=status,subject=subject,amount=amount):
                out=self.run_cli(with_credit(specimen(),status,subject,amount))[1]["draft"]
                self.assertIn("The available records do not show how it was allocated",out)
                self.assertNotIn("please credit $24.50 USD",out)
                self.assertNotIn("$14.50",out)

    def test_service_outage_full_refund_is_limited_to_documented_payment_and_reported_dates(self):
        code,result=self.run_cli(refunded())
        self.assertEqual(code,0)
        out=result["draft"]
        self.assertIn("I report a service outage from December 3, 2026 through December 7, 2026",out)
        self.assertIn("Payment for service on December 11, 2026: $24.50 USD",out)
        self.assertIn("one full refund of $24.50 USD for this paid line only",out)
        self.assertIn("under the applicable terms and no credit or refund has already resolved it",out)
        self.assertNotIn("required by law",out)
        self.assertEqual(result["draft_policy"],"corporate_billing_draft_v4")

    def test_equipment_full_refund_is_one_paid_item_not_all_charges(self):
        data=refunded("equipment_full_refund")
        data["facts"].append(dict(data["facts"][0],id="F3",entry_ref="L3",amount_minor=9000))
        out=self.run_cli(data)[1]["draft"]
        self.assertIn("I report that the equipment was returned",out)
        self.assertIn("one full refund of $24.50 USD",out)
        self.assertNotIn("refund of $90.00 USD",out)
        self.assertNotIn("refund of $114.50 USD",out)

    def test_full_refund_requires_actual_allocated_payment_not_bill_or_estimate(self):
        data=refunded()
        data["facts"][1]["status"]="claimed"
        self.assert_hold(data,"refund_documented_payment_required")
        data=refunded()
        data["facts"][1]["evidenceIds"]=["E1"]
        self.assert_hold(data,"refund_documented_payment_required")
        data=refunded()
        data["facts"][1]["amount_minor"]=2000
        self.assert_hold(data,"refund_payment_scope_unverified")
        data=refunded()
        data["refund_scope"]["allocation"]="matching_amount_only"
        self.assert_hold(data,"refund_payment_scope_unverified")
        data=refunded()
        data["facts"]=data["facts"][:1]
        self.assert_hold(data,"refund_documented_payment_required")

    def test_full_refund_holds_new_amount_if_posted_or_uncertain_credit_exists(self):
        for status,amount in (("verified",2450),("claimed",900)):
            with self.subTest(status=status,amount=amount):
                code,result=self.run_cli(with_credit(refunded(),status,"service",amount))
                self.assertEqual(code,0)
                self.assertIn("reconcile",result["draft"])
                self.assertNotIn("one full refund of $24.50 USD",result["draft"])
                self.assertNotIn("$15.50",result["draft"])

    def test_documented_prior_refund_is_never_requested_again(self):
        data=with_credit(refunded("equipment_full_refund"),"verified","equipment")
        data["facts"][-1].update(kind="refund_paid",evidenceIds=["E3"])
        data["evidence"].append(dict(data["evidence"][1],id="E3",sha256="3"*64))
        _,r=self.run_cli(data)
        self.assertIn("Refund payment for equipment",r["draft"])
        self.assertIn("rather than applying a second credit or refund",r["draft"])
        self.assertNotIn("one full refund of $24.50 USD",r["draft"])

    def test_outage_full_refund_requires_valid_dates_overlapping_billing_month(self):
        data=refunded()
        data["refund_scope"].update(reported_outage_from="2026-11-01",reported_outage_through="2026-11-05")
        self.assert_hold(data,"reported_outage_scope_unverified")
        data=refunded()
        data["refund_scope"]["reported_outage_through"]="2026-12-23"
        self.assert_hold(data,"reported_outage_scope_unverified")
        data=refunded("equipment_full_refund")
        data["refund_scope"]["reported_equipment_issue"]="unsupported"
        self.assert_hold(data,"reported_equipment_scope_unverified")

    def assert_pending(self,case):
        code,result=self.run_cli(case)
        self.assertEqual((code,result["monetary_status"],result["may_send"]),(0,"reconcile_pending_credit",False))
        out=result["draft"]
        self.assertIn("not proof of a posted credit or a paid refund",out)
        self.assertIn("evidence of any posting, its date, and the exact billed item",out)
        self.assertIn("No new amount is requested here",out)
        self.assertNotIn("please credit $",out)
        self.assertNotIn("one full refund of $",out)
        return out

    def test_duplicate_reconciles_promised_and_pending_credit_with_reported_and_estimated_status(self):
        for kind in app.UNRESOLVED_CREDITS:
            for status in app.STATUS:
                with self.subTest(kind=kind,status=status):
                    case=with_unresolved(specimen(),kind,status,subject="other",amount=901)
                    out=self.assert_pending(case)
                    self.assertIn(app.STATUS[status]+":",out)
                    self.assertIn(app.FACT_TYPE[kind]+" for other billing",out)

    def test_each_single_paid_line_refund_reconciles_promised_and_pending_before_new_amount(self):
        for issue in app.REFUND_ISSUES:
            for kind in app.UNRESOLVED_CREDITS:
                for status in app.STATUS:
                    with self.subTest(issue=issue,kind=kind,status=status):
                        out=self.assert_pending(with_unresolved(refunded(issue),kind,status))
                        self.assertIn("separately documented payment",out)

    def test_valid_distinct_documented_charge_allocation_releases_only_scoped_amount_in_both_modes(self):
        for factory,expected in [(specimen,"please credit $24.50 USD once"),
                                  (refunded,"one full refund of $24.50 USD"),
                                  (lambda:refunded("equipment_full_refund"),"one full refund of $24.50 USD")]:
            for kind in app.UNRESOLVED_CREDITS:
                with self.subTest(factory=factory,kind=kind):
                    case=with_attested_allocation(with_unresolved(factory(),kind,subject="equipment"))
                    code,result=self.run_cli(case)
                    self.assertEqual((code,result["monetary_status"],result["may_send"]),
                                     (0,"conditional_amount_review",False))
                    self.assertIn(expected,result["draft"])
                    self.assertNotIn("refund of $77.00 USD",result["draft"])
                    self.assertNotIn("please credit $77.00 USD",result["draft"])

    def test_confirmed_allocation_to_same_charge_or_duplicate_pair_still_holds_amount(self):
        for factory,ref in [(specimen,"L1"),(specimen,"L2"),(refunded,"L1"),
                            (lambda:refunded("equipment_full_refund"),"L1")]:
            for kind in app.UNRESOLVED_CREDITS:
                with self.subTest(factory=factory,ref=ref,kind=kind):
                    self.assert_pending(with_attested_allocation(with_unresolved(factory(),kind),to_ref=ref))

    def test_unrelated_claim_label_or_amount_without_whole_allocation_never_releases_numeric_request(self):
        for factory in (specimen,refunded):
            case=with_attested_allocation(with_unresolved(factory(),"credit_pending",subject="equipment",amount=7700))
            del case["adjustment_allocations"]
            self.assert_pending(case)
            case=with_attested_allocation(with_unresolved(factory(),"credit_pending","claimed"))
            self.assert_pending(case)

    def test_allocation_proof_must_be_compatible_private_distinct_and_apply_to_documented_charge(self):
        for failure in ("wrong_visibility","wrong_type","unverified","missing_charge","duplicate_pair","partial","date",
                        "wrong_invoice","payment_instead_of_charge","one_proof_for_multiple"):
            with self.subTest(failure=failure):
                case=with_attested_allocation(with_unresolved(refunded(),"credit_pending"))
                reason="adjustment_allocation_unverified"
                if failure=="wrong_visibility": case["evidence"][-1]["visibility"]="public_reviewed_derivative"
                if failure=="wrong_type": case["evidence"][-1]["type"]="provider_invoice"
                if failure=="unverified": case["evidence"][-1]["verification"]="reported"
                if failure=="missing_charge": case["adjustment_allocations"][0]["charge_ref"]="L5"
                if failure=="duplicate_pair": case["adjustment_allocations"]*=2
                if failure=="partial": case["adjustment_allocations"][0]["allocation"]="partial"
                if failure=="date":
                    case["facts"][-1]["date"]="2026-12-23"
                    reason="fact_amount_or_date_invalid"
                if failure=="wrong_invoice":
                    case["evidence"][-1]["invoice_ref"]="I2"
                    reason="evidence_scope_mismatch"
                if failure=="payment_instead_of_charge": case["adjustment_allocations"][0]["charge_ref"]="L2"
                if failure=="one_proof_for_multiple":
                    case["facts"].append(dict(case["facts"][2],id="F5",entry_ref="L5"))
                    case["adjustment_allocations"].append(dict(case["adjustment_allocations"][0],adjustment_ref="L5"))
                if reason=="adjustment_allocation_unverified": self.assert_pending(case)
                else: self.assert_hold(case,reason)

    def test_any_unallocated_second_credit_still_triggers_pending_hold(self):
        for factory in (specimen,refunded):
            case=with_attested_allocation(with_unresolved(factory(),"credit_pending"))
            case["facts"].append(dict(case["facts"][2],id="F5",entry_ref="L5",kind="credit_promised",status="claimed"))
            self.assert_pending(case)

    def test_posted_adjustment_remains_held_when_distinct_pending_credit_is_excluded(self):
        for factory in (specimen,refunded):
            case=with_attested_allocation(with_unresolved(factory(),"credit_pending"))
            case["facts"].append(dict(case["facts"][0],id="F5",entry_ref="L5",kind="credit_posted"))
            result=self.run_cli(case)[1]
            self.assertEqual(result["monetary_status"],"reconcile_posted_adjustment")
            self.assertNotIn("please credit $",result["draft"])
            self.assertNotIn("one full refund of $",result["draft"])

    def assert_source_rows_reconciled(self,case):
        code,out=self.run_cli(case)
        self.assertEqual((code,out["monetary_status"],out["may_send"]),(0,"reconcile_source_rows",False))
        self.assertIn("No new amount is requested here",out["draft"])
        self.assertNotIn("please credit $",out["draft"])
        self.assertNotIn("one full refund of $",out["draft"])
        self.assertIn("Charge line",out["draft"])
        return out

    def test_without_source_row_proofs_numeric_output_is_never_admitted_by_all_modes(self):
        for factory in (specimen,refunded,lambda:refunded("equipment_full_refund")):
            case=factory()
            # Call the public API with an actual old-format case as well as a supplied empty list.
            out=app.draft_letter(REGISTRY,case,TODAY)
            self.assertEqual(out["monetary_status"],"reconcile_source_rows")
            self.assert_source_rows_reconciled(dict(case,source_rows=[]))

    def test_same_original_invoice_row_under_two_evidence_and_line_aliases_does_not_make_a_duplicate(self):
        case=specimen()
        case["evidence"].append(dict(case["evidence"][0],id="E2"))
        case["facts"][1]["evidenceIds"]=["E2"]
        rows=fixture_rows(case)
        rows[1]["row_number"]=rows[0]["row_number"]
        self.assert_source_rows_reconciled(dict(case,source_rows=rows))

    def test_a_second_snapshot_or_unsupported_source_cannot_prove_unique_invoice_rows(self):
        case=specimen()
        case["evidence"].append(dict(case["evidence"][0],id="E2",sha256="9"*64))
        case["facts"][1]["evidenceIds"]=["E2"]
        self.assert_source_rows_reconciled(case)
        case=refunded()
        case["evidence"][1]["sha256"]=case["evidence"][0]["sha256"]
        self.assert_source_rows_reconciled(case)

    def test_unrelated_full_amount_even_by_one_cent_cannot_exceed_verified_charge(self):
        for factory in (specimen,refunded,lambda:refunded("equipment_full_refund")):
            for amount in (7701,10000):
                case=with_attested_allocation(with_unresolved(factory(),"credit_pending",amount=amount))
                self.assert_pending(case)

    def test_full_amount_must_equal_credit_and_respect_cumulative_total_for_target(self):
        for factory in (specimen,refunded):
            case=with_attested_allocation(with_unresolved(factory(),"credit_pending",amount=6500))
            case["adjustment_allocations"][0]["allocated_amount_minor"]=6400
            self.assert_pending(case)
            case["adjustment_allocations"][0]["allocated_amount_minor"]=6500
            case["facts"].append(dict(case["facts"][2],id="F5",entry_ref="L5",kind="credit_promised"))
            case["evidence"].append(dict(case["evidence"][-1],id="E6",sha256="6"*64))
            case["adjustment_allocations"].append(dict(case["adjustment_allocations"][0],adjustment_ref="L5",evidence_id="E6"))
            self.assert_pending(case)
            # Exactly 7700 total with separate verified rows and proofs is legitimate.
            case["facts"][-1]["amount_minor"]=1200
            case["adjustment_allocations"][-1]["allocated_amount_minor"]=1200
            self.assertEqual(self.run_cli(case)[1]["monetary_status"],"conditional_amount_review")

    def test_different_proof_alias_cannot_reuse_identical_digest(self):
        for factory in (specimen,refunded):
            case=with_attested_allocation(with_unresolved(factory(),"credit_pending",amount=1500))
            case["facts"].append(dict(case["facts"][2],id="F5",entry_ref="L5",kind="credit_promised"))
            case["evidence"].append(dict(case["evidence"][-1],id="E6"))
            case["adjustment_allocations"].append(dict(case["adjustment_allocations"][0],adjustment_ref="L5",evidence_id="E6"))
            self.assert_pending(case)
            # Same proof evidence cannot be recast as a distinct Source Row artifact.
            case["evidence"][-1]["sha256"]=case["evidence"][1 if factory is specimen else 2]["sha256"]
            self.assert_pending(case)

    def test_forged_row_review_and_out_of_range_ordinal_never_open_numeric_remedy(self):
        for change in ({"verification":"unknown"},{"row_number":False},{"row_number":0},{"evidence_id":"E9"}):
            case=specimen()
            rows=fixture_rows(case)
            rows[-1].update(change)
            self.assert_source_rows_reconciled(dict(case,source_rows=rows))

    def test_missing_fact_or_raw_identity_is_held(self):
        self.assert_hold(dict(specimen(),facts=[]),"invoice_facts_required")
        self.assert_hold(dict(specimen(),billing_month=""),"invoice_month_required")
        self.assert_hold(dict(specimen(),requested_reply_by="2026-12-21"),"requested_date_outside_range")
        self.assert_hold(dict(specimen(),account_number="private fixture"),"unknown_or_missing_field")
        self.assert_hold(dict(specimen(),recipient="unverified"),"unknown_or_missing_field")

    def test_malformed_json_and_duplicate_key_no_raw_echo(self):
        out=StringIO()
        with redirect_stdout(out):
            code=app.main(["draft"],stdin=BytesIO(b'{"secret":"x","secret":"y"}'),today=lambda:TODAY)
        self.assertEqual(code,2)
        self.assertEqual(json.loads(out.getvalue())["reason"],"duplicate_input_field")
        self.assertNotIn("secret",out.getvalue())


if __name__=="__main__":
    unittest.main()
