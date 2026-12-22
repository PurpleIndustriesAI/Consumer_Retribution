/* Model: Astra 6.2. Synthetic neutral review only. */
import test from 'node:test';
import assert from 'node:assert/strict';
import { planConsumerRoute as plan, recordLaterOwnerReceipt as record, reviewFormObservation as observe, Held, USA, NAAG } from './Consumer_Routes.mjs';

const hash=x=>x.repeat(64);
const fact=(i=1,fields={})=>({id:'F'+i,kind:'billing',status:'reported',day:'2026-12-19',
  text:'I asked for an itemized review of the disputed service charge.',scope:'disputed_item',evidence_ids:[],...fields});
const doc=(i=1,fields={})=>({id:'E'+i,kind:'invoice',case_id:'C1',scopes:['disputed_item'],source_sha256:hash('1'),
  selected_copy_sha256:null,selection:'source_only',review:'source_recorded',...fields});
const q=(fields={})=>({schema:'consumer_route_review_request.v1',case_id:'C1',revision:1,reviewed_on:'2026-12-22',
  venue:'state_consumer',state:'OR',state_and_scope_reviewed:true,account_kind:'consumer',issue:'billing_service',
  goal:'billing_review',company_route:'none',company_label:null,facts:[fact()],documents:[],prior:null,...fields});
const held=(fn,code)=>assert.throws(fn,e=>e instanceof Held&&e.code===code);
const receipt=(p,fields={})=>({schema:'consumer_owner_reported_receipt.v1',case_id:p.review.case_id,venue:p.review.venue,
 route_id:p.review.route_id,plan_sha256:p.plan_sha256,receipt_sha256:hash('8'),submitted_on:'2026-12-23',
 source:'issuer_confirmation_page',owner_record_compared:true,...fields});

test('Oregon, Washington and California return one canonical state route and privacy caveat',()=>{
 for(const [state,route,domain] of [['OR','or_doj','www.doj.state.or.us'],['WA','wa_ag','www.atg.wa.gov'],
                                     ['CA','ca_doj','oag.ca.gov']]){
  const out=plan(q({state})); assert.equal(out.status,'DRAFT_ONLY');assert.equal(out.route.id,route);
  assert.equal(new URL(out.route.url).hostname,domain);assert.ok(out.route.privacy.length>20);
  assert.equal(out.may_submit,false);assert.equal(out.may_send,false);assert.equal(out.may_attach,false);
  assert.equal(out.legal_advice,false);
 }
});
test('Other states and territories use only official directory links, no guessed endpoint',()=>{
 for(const state of ['NY','PR','DC','AK','GU','MP','VI','AS']){
  const out=plan(q({state}));
  assert.equal(out.status,'DIRECTORY_ONLY');assert.equal(out.route,null);
  assert.deepEqual(out.directory,{state_code:state,direct_route_status:'not_individually_verified',
    usagov:USA,naag:NAAG,directory_accepts_complaints:false});
 }
 assert.equal(plan(q({state:null})).status,'STATE_SELECTION_REQUIRED');
 held(()=>plan(q({state:'XX'})),'STATE_REVIEW');
});
test('Business account is not assumed to be within a private consumer state or FCC route',()=>{
 assert.equal(plan(q({account_kind:'business'})).status,'STATE_SCOPE_REVIEW');
 assert.equal(plan(q({venue:'fcc',issue:'telecom_internet',account_kind:'business'})).status,'FCC_SCOPE_REVIEW');
});
test('FCC applies to the reviewed telecom category rather than a service or sales dispute',()=>{
 const out=plan(q({venue:'fcc',issue:'telecom_internet'}));
 assert.equal(out.route.id,'fcc');assert.equal(out.private_fields.subject_category,'Internet');
 assert.match(out.route.privacy,/served on the provider/u);
 assert.equal(plan(q({venue:'fcc',issue:'retail_purchase'})).status,'FCC_SCOPE_REVIEW');
 assert.equal(plan(q({venue:'fcc',issue:'telecom_phone',goal:'report_patterns'})).status,'FCC_SCOPE_REVIEW');
});
test('FTC is for a reported concern, not a routine route for reimbursement or a fraud determination',()=>{
 assert.equal(plan(q({venue:'ftc'})).status,'FTC_SCOPE_REVIEW');
 assert.equal(plan(q({venue:'ftc',issue:'suspected_scam'})).status,'FTC_SCOPE_REVIEW');
 const out=plan(q({venue:'ftc',issue:'suspected_scam',goal:'report_patterns',
    facts:[fact(1,{kind:'reported_suspicion',scope:'reported_concern',text:'I received an unexpected payment request.'})]}));
 assert.equal(out.route.type,'federal_enforcement_tip');assert.equal(out.private_fields.chronology[0].status,'reported');
 assert.match(out.private_fields.requested_outcome,/not seeking an individual ruling/u);
 assert.match(out.route.privacy,/does not resolve individual complaints/u);
});
test('CFPB routes financial products only; no fintech scope inferred from telecom billing',()=>{
 assert.equal(plan(q({venue:'cfpb',issue:'telecom_phone'})).status,'CFPB_SCOPE_REVIEW');
 assert.equal(plan(q({venue:'cfpb',issue:'consumer_credit_card',account_kind:'business'})).status,'CFPB_SCOPE_REVIEW');
 const out=plan(q({venue:'cfpb',issue:'consumer_credit_card'}));
 assert.equal(out.route.type,'federal_financial_product');assert.match(out.route.privacy,/shares or publishes/u);
});
test('BBB remains a private process with publication risk',()=>{
 const out=plan(q({venue:'bbb',issue:'repair_service',goal:'repair'}));
 assert.equal(out.route.type,'private_nonprofit');assert.match(out.route.privacy,/may be published/u);
 assert.equal(plan(q({venue:'bbb',issue:'suspected_scam',goal:'report_patterns'})).status,'BBB_SCOPE_REVIEW');
});
test('company routes cannot substitute account types, named departments or unverified forms',()=>{
 const v=q({venue:'company',issue:'telecom_phone',account_kind:'business',company_route:'verizon_my_business_wireless'});
 assert.equal(plan(v).route.id,'vz_support');
 assert.equal(plan({...v,company_route:'verizon_enterprise_center'}).route.id,'vz_vec');
 assert.equal(plan({...v,company_route:'centurylink_residential'}).status,'COMPANY_SCOPE_REVIEW');
 assert.equal(plan({...v,account_kind:'consumer',company_route:'centurylink_residential'}).route.id,'cl_home');
 assert.equal(plan({...v,company_route:'other'}).status,'COMPANY_SCOPE_REVIEW');
 held(()=>plan({...v,company_route:'https://example.invalid'}),'COMPANY_SCOPE_REVIEW');
});
test('Court and arbitration options are information only, not filed and no private case data carried through',()=>{
 for(const [state,route] of [['OR','or_court'],['WA','wa_court'],['CA','ca_court']]){
  const out=plan(q({venue:'small_claims_info',state,goal:'legal_information'}));
  assert.equal(out.route.id,route);assert.equal(out.status,'INFORMATION_ONLY');
  assert.equal(out.private_fields,undefined);assert.equal(out.may_submit,false);
 }
 assert.equal(plan(q({venue:'arbitration_info',goal:'legal_information'})).route.type,'arbitration_information');
 assert.equal(plan(q({venue:'small_claims_info',state:'NY',goal:'legal_information'})).status,'COURT_SCOPE_REVIEW');
 assert.equal(plan(q({venue:'arbitration_info'})).status,'ARBITRATION_SCOPE_REVIEW');
});
test('Unknown optional fields are absent, chronology ordered and exact owner words unchanged',()=>{
 const out=plan(q({facts:[fact(2,{day:null}),fact(3,{day:'2026-12-20'}),fact(1)]}));
 assert.equal(out.private_fields.organization,undefined);
 assert.deepEqual(out.private_fields.chronology.map(x=>x.id),['F1','F3','F2']);
 assert.equal(out.private_fields.chronology[2].day,undefined);
 assert.equal(out.private_fields.chronology[2].statement,fact().text);
 const absent=plan(q({facts:[]}));assert.equal(absent.status,'DRAFT_NEEDS_FACTS');
 assert.equal(absent.private_fields.chronology,undefined);
});
test('Cited private document selection is exact scope and copies do not grant an attachment',()=>{
 const privateCopy=doc(1,{selected_copy_sha256:hash('3'),selection:'minimal_private_copy',review:'owner_compared_minimal_copy'});
 const data=q({documents:[privateCopy,doc(2)],facts:[fact(1,{status:'documented',evidence_ids:['E1']})]});
 const out=plan(data);assert.equal(out.private_documents.length,1);
 assert.equal(out.private_documents[0].selected_copy_sha256,hash('3'));
 assert.equal(out.private_documents[0].may_attach,false);
 assert.notEqual(out.plan_sha256,plan({...data,documents:[{...privateCopy,selected_copy_sha256:hash('4')}]}).plan_sha256);
 held(()=>plan({...data,documents:[{...privateCopy,selected_copy_sha256:privateCopy.source_sha256}]}),'DOCUMENT_REVIEW');
 held(()=>plan({...data,documents:[{...privateCopy,case_id:'C2'}]}),'DOCUMENT_REVIEW');
 held(()=>plan({...data,documents:[{...privateCopy,scopes:['reported_concern']}]}),'FACT_EVIDENCE');
 held(()=>plan({...data,documents:[{...privateCopy,kind:'personal_timeline'}]}),'FACT_EVIDENCE');
});
test('Incorrect facts, unsupported grade escalation, raw contacts and arbitrary destination hold',()=>{
 held(()=>plan(q({facts:[fact(1,{status:'documented'})]})),'FACT_EVIDENCE');
 held(()=>plan(q({documents:[doc(1)],facts:[fact(1,{kind:'reported_suspicion',status:'documented',evidence_ids:['E1']})]})),
  'FACT_EVIDENCE');
 held(()=>plan(q({facts:[fact(1,{day:'2026-12-23'})]})),'DATE_REVIEW');
 held(()=>plan(q({company_label:'reply@example.invalid'})),'COMPANY_LABEL_REVIEW');
 held(()=>plan(q({destination:'example.invalid'})),'INVALID_PACKET');
 held(()=>plan(q({state_and_scope_reviewed:false})),'OWNER_SCOPE_REVIEW');
});
test('Official route snapshot is explicitly stale after thirty days and not usable before verification',()=>{
 assert.equal(plan(q({reviewed_on:'2027-01-21'})).status,'DRAFT_ONLY');
 for(const reviewed_on of ['2026-12-21','2027-01-22']) held(()=>plan(q({reviewed_on})),'SOURCE_RECHECK_REQUIRED');
});
test('Later receipt is owner reported, bound exactly, and suppresses blind retry',()=>{
 const draft=plan(q()), r=receipt(draft);
 const result=record(draft,r,'2026-12-23');
 assert.equal(result.status,'OWNER_REPORTED_RECEIPT');assert.equal(result.issuer_verified_by_tool,false);
 assert.equal(result.submission_verified_by_tool,false);
 const newer=plan(q({revision:2,prior:result.prior}));assert.equal(newer.status,'HOLD_EXISTING_SUBMISSION_REVIEW');
 assert.equal(newer.private_fields,undefined);assert.equal(newer.may_send,false);
 for(const diff of [{route_id:'wa_ag'},{case_id:'C9'},{venue:'bbb'},{plan_sha256:hash('6')},
   {receipt_sha256:'z'},{owner_record_compared:false},{submitted_on:'2026-12-21'},{submitted_on:'2026-12-24'},
   {source:'draft_saved'}]) held(()=>record(draft,{...r,...diff},'2026-12-23'),'RECEIPT_SCOPE_REVIEW');
 held(()=>plan(q({state:'WA',prior:result.prior})),'RECEIPT_SCOPE_REVIEW');
});

const observed=(fields={})=>({schema:'manual_form_observation.v1',surface:'consumer_venue',kind:'rate_limit',
 observed_at_utc:'2026-12-23T09:00:00Z',retry_after_seconds:null,retry_after_utc:null,
 submission_may_have_happened:false,receipt:null,...fields});
test('site rate window is read from supplied seconds or exact UTC; it never dispatches',()=>{
 const first=observe(observed({retry_after_seconds:90}));
 assert.equal(first.owner_review_not_before_utc,'2026-12-23T09:01:30Z');
 assert.equal(first.status,'PAUSED_RATE_LIMIT'); assert.equal(first.may_retry,false);assert.equal(first.may_dispatch,false);
 assert.equal(observe(observed({retry_after_utc:'2026-12-23T10:00:00Z'})).owner_review_not_before_utc,'2026-12-23T10:00:00Z');
 assert.equal(observe(observed()).owner_review_not_before_utc,undefined);
 held(()=>observe(observed({retry_after_seconds:1,retry_after_utc:'2026-12-23T10:00:00Z'})),'OBSERVATION_REVIEW');
 held(()=>observe(observed({retry_after_utc:'2026-12-23T08:59:00Z'})),'OBSERVATION_REVIEW');
});
test('challenge, sign in, explicit refusal, generic refusal and validation are separate no dispatch states',()=>{
 for(const [kind,state] of [['challenge','PAUSED_OWNER_CHALLENGE'],['sign_in','PAUSED_OWNER_SIGN_IN'],
   ['explicit_automation_refusal','STOPPED_AUTOMATION_REFUSED'],['generic_refusal','STOPPED_UNCLASSIFIED_REFUSAL'],
   ['validation','PAUSED_FORM_VALIDATION']]){
  const o=observe(observed({kind}));assert.equal(o.status,state);
  assert.equal(o.may_dispatch,false);assert.equal(o.may_retry,false);
  assert.equal(o.keep_draft_private,true);
 }
 assert.match(observe(observed({kind:'generic_refusal'})).instruction,/Do not guess/u);
});
test('possible submission wins over retry window or validation and demands readback',()=>{
 for(const kind of ['rate_limit','validation','challenge','uncertain_submission','explicit_automation_refusal']){
  const out=observe(observed({kind,retry_after_seconds:kind==='rate_limit'?900:null,submission_may_have_happened:true}));
  assert.equal(out.status,'HOLD_SUBMISSION_READBACK');assert.equal(out.may_dispatch,false);
  assert.equal(out.owner_review_not_before_utc,undefined);assert.match(out.instruction,/Do not submit again/u);
 }
});
test('later confirmation of selected case returns owner verified only, not tool verified or repeat authority',()=>{
 const original=plan(q());
 const out=observe(observed({kind:'receipt_owner_verified',submission_may_have_happened:true,
    receipt:receipt(original)}),original);
 assert.equal(out.status,'OWNER_VERIFIED_RECEIPT_RECORDED');
 assert.equal(out.receipt_verified_by_tool,false);assert.equal(out.may_dispatch,false);
 assert.equal(out.owner_reported_receipt.plan_sha256,original.plan_sha256);
 held(()=>observe(observed({kind:'receipt_owner_verified',receipt:receipt(original,{route_id:'wa_ag'})}),original),
   'RECEIPT_SCOPE_REVIEW');
});
test('social confirmation needs its own exact action digest and never becomes a complaint receipt',()=>{
 const action={surface:'social_composer',action_sha256:hash('5')};
 const native={schema:'social_owner_receipt.v1',action_sha256:action.action_sha256,receipt_sha256:hash('8'),
    owner_record_compared:true,source:'native_post_confirmation'};
 const out=observe(observed({surface:'social_composer',kind:'receipt_owner_verified',receipt:native}),action);
 assert.equal(out.status,'OWNER_VERIFIED_RECEIPT_RECORDED');assert.equal(out.receipt_verified_by_tool,false);
 assert.equal(out.owner_reported_receipt.action_sha256,action.action_sha256);
 held(()=>observe(observed({surface:'social_composer',kind:'receipt_owner_verified',
  receipt:{...native,action_sha256:hash('3')}}),action),'RECEIPT_SCOPE_REVIEW');
});
test('misclassified unexpected state never triggers another dispatch',()=>{
 held(()=>observe(observed({kind:'hidden_js_signal'})),'OBSERVATION_REVIEW');
 held(()=>observe(observed({observed_at_utc:'2026-02-31T09:00:00Z'})),'OBSERVATION_TIME');
 held(()=>observe(observed({kind:'validation',receipt:{unverified:'value'}})),'OBSERVATION_REVIEW');
});

test('presence of a source file alone does not prove a documented fact',()=>{
  const f=fact(1,{status:'documented',evidence_ids:['E1']});
  held(()=>plan(q({documents:[doc()],facts:[f]})),'FACT_EVIDENCE');
  const out=plan(q({documents:[doc(1,{review:'owner_compared_source'})],facts:[f]}));
  assert.equal(out.private_fields.chronology[0].status,'documented');
  assert.equal(out.private_documents[0].plan,'reference_only_never_attach_original');
});
