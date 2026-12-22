/* Author model: Astra 6.2. Neutral deterministic fixtures only. */
import test from 'node:test';
import assert from 'node:assert/strict';
import { composePlatformDraft as compose, Hold } from './Platform_Compose.mjs';

const digest = (s) => s.repeat(64);
const f=(n,kind,status='claimed',fields={})=>({fact_id:'F'+n,kind,status,day:'2026-01-02',scope:null,
  amount_minor:null,time_minutes:null,evidence_ids:[],...fields});
const e=(id,kind,hash)=>({evidence_id:id,kind,original_sha256:digest(hash),selected:false,redaction:null,monetary_review:null});
const proof=(entry,fact,claim,state,revision=1,overrides={})=>({...entry,monetary_review:{
  schema:'complaint_monetary_evidence_receipt.v2',policy_id:'private_source_row_compared_v2',reviewer_role:'owner',
  status:'operator_review_attested',case_id:'C1',revision,fact_id:fact.fact_id,evidence_id:entry.evidence_id,
  original_sha256:entry.original_sha256,claim_type:claim,settlement_state:state,scope:fact.scope,currency:'USD',
  day:fact.day,amount_minor:fact.amount_minor,source_row:Number(fact.fact_id.slice(1)),
  source_row_review:'owner_compared_canonical_source_row',...overrides,
}});
const request=(fields={})=>({schema:'complaint_platform_compose.v3',case_id:'C1',revision:1,reviewed_on:'2026-01-08',
  platform:'reddit',organization:'Example Service',organization_reviewed:true,topic:'repair_status',remedy:'explain_repair',
  media_intent:'text_only',facts:[f(1,'service_stopped')],evidence:[],prior:null,...fields});
const blackboxHold=(fn,code)=>assert.throws(fn,(error)=>error instanceof Hold&&error.code===code);
const selected=(evidence,hash='2')=>({...evidence,selected:true,redaction:{
  schema:'evidence_redaction_receipt.v1',policy_id:'opaque_defaults_v1',reviewer_role:'owner',
  status:'operator_review_attested',evidence_id:evidence.evidence_id,original_sha256:evidence.original_sha256,
  redacted_sha256:digest(hash),plan_sha256:digest('3'),public_file_name:'Evidence_'+evidence.evidence_id+'.png',
  owner_full_resolution_verified:true,original_ocr_reviewed:true,output_ocr_reviewed:true,
  enhanced_rotated_ocr_reviewed:true,meaning_preserved_verified:true,metadata_stripped_verified:true,
  identifiers_and_body_checked:true,
}});
test('all five platforms use a single bounded preview and honest first person wording',()=>{
 for(const p of ['reddit','instagram','x','threads','facebook']){
  const out=compose(request({platform:p,topic:'service_outage',remedy:'restore_service'}));
  assert.equal(out.status,'INITIAL_PRIVATE_DRAFT');
  assert.equal(out.preview.platform,p);
  assert.equal(out.may_send,false); assert.equal(out.may_publish,false);
  assert.equal(out.private_review.attachments_verified_by_this_module,false);
  assert.equal(out.preview.title,p==='reddit'?'Service interruption with Example Service':null);
  assert.match(out.preview.body,/My service stopped/u);
  assert.match(out.preview.body,/get service restored|got service restored/u);
  assert.doesNotMatch(out.preview.body,/specifically identified employee|vote|share this/u);
  assert.deepEqual(out,compose(request({platform:p,topic:'service_outage',remedy:'restore_service'})));
 }
});
test('chronological ordering and distinction between appointment status and eyewitness report',()=>{
 const out=compose(request({evidence:[e('E1','appointment_status','1')],facts:[
  f(1,'my_equipment_not_tested','claimed',{day:'2026-01-04'}),
  f(2,'appointment_completed_status','verified',{day:'2026-01-03',evidence_ids:['E1']}),
  f(3,'repair_status_unconfirmed','claimed',{day:'2026-01-07'}),
 ]})).preview.body;
 assert.ok(out.indexOf('Jan 3, 2026')<out.indexOf('Jan 4, 2026'));
 assert.match(out,/My records: The appointment status showed completed/u);
 assert.match(out,/My account: I did not see my equipment tested/u);
 assert.match(out,/I do not know whether other checks were performed/u);
 assert.doesNotMatch(out,/fraud|they never tested|Exhibit/u);
});
test('categorical repair or fraud claim cannot enter or be upgraded',()=>{
 blackboxHold(()=>compose(request({facts:[f(1,'fraud_proven')]})),'FACT_REVIEW');
 blackboxHold(()=>compose(request({facts:[f(1,'my_equipment_not_tested','verified',{evidence_ids:['E1']})],
   evidence:[e('E1','appointment_status','1')]})),'FACT_REVIEW');
});
test('exact scoped monetary records and reported payment are not summed or described as entitlement',()=>{
 const charge=f(1,'charge_shown','verified',{scope:'disputed_line',amount_minor:2405,evidence_ids:['E1']});
 const out=compose(request({topic:'billing_dispute',remedy:'scoped_refund',
  evidence:[proof(e('E1','billing_record','1'),charge,'billed_line','shown')],facts:[
  charge,
  f(2,'payment_recorded','claimed',{scope:'affected_period',amount_minor:2405}),
  f(3,'credit_pending','claimed',{scope:'disputed_line',amount_minor:975}),
 ]})).preview.body;
 assert.match(out,/My records: My bill shows a charge of \$24\.05 USD for the disputed line/u);
 assert.match(out,/My account: I report making a payment of \$24\.05 USD for the affected billing period/u);
 assert.match(out,/pending credit, not a credit received/u); assert.match(out,/eligible for a refund/u);
 assert.doesNotMatch(out,/\$48\.10|\$14\.30|owed|statutory/u);
});
test('incorrect currency precision, negative amounts and undocumented estimates do not get an exact charge',()=>{
 for(const [status,value] of [['claimed',1.6],['claimed',-100],['estimated',2405]]) {
  blackboxHold(()=>compose(request({facts:[f(1,'charge_shown',status,{scope:'disputed_line',amount_minor:value})]})),
               'AMOUNT_REVIEW');
 }
});
test('active minutes and elapsed waiting remain distinct with claimed and estimated levels',()=>{
 const draft=compose(request({facts:[f(1,'service_stopped'),f(2,'time_spent','estimated',{scope:'elapsed_wait',time_minutes:70}),
  f(3,'time_spent','claimed',{scope:'active_time',time_minutes:25})]})).preview.body;
 assert.match(draft,/My estimate: I estimate about 70 minutes of elapsed waiting, not active work/u);
 assert.match(draft,/My account: I report spending 25 minutes actively handling this/u);
 assert.doesNotMatch(draft,/95 minutes/u);
});
test('time estimates cannot be the only case fact, verified active time needs a genuine time log classification',()=>{
 blackboxHold(()=>compose(request({facts:[f(1,'time_spent','estimated',{scope:'elapsed_wait',time_minutes:70})]})),'FACT_REVIEW');
 blackboxHold(()=>compose(request({facts:[f(1,'time_spent','verified',{scope:'active_time',time_minutes:40,evidence_ids:['E1']})],
  evidence:[e('E1','support_notice','1')]})),'EVIDENCE_REFERENCE');
 const out=compose(request({facts:[f(1,'time_spent','verified',{scope:'active_time',time_minutes:40,evidence_ids:['E1']})],
  evidence:[e('E1','time_log','1')]})).preview.body;
 assert.match(out,/My notes record 40 minutes actively/u);
});
test('verified dates and evidence cannot be missing and future invalid dates hold',()=>{
 blackboxHold(()=>compose(request({facts:[f(1,'service_stopped','verified')]})),'EVIDENCE_REFERENCE');
 for(const day of [null,'2026-02-31','2026-01-09','2026-01-02T00:00:00']){
  blackboxHold(()=>compose(request({facts:[f(1,'service_stopped','verified',{day,evidence_ids:['E1']})],
   evidence:[e('E1','support_notice','1')]})),'DATE_REVIEW');
 }
});
test('exact date typed recovery is material while cosmetic platform and display changes are not',()=>{
 const original=request();
 const prior=compose(original).private_review.material;
 const withSameDetails=request({revision:2,platform:'threads',prior,remedy:'restore_service'});
 assert.equal(compose(withSameDetails).status,'NO_MATERIAL_UPDATE');
 const withRecovery={...withSameDetails,facts:[...withSameDetails.facts,f(2,'service_working','claimed',{day:'2026-01-07'})]};
 const out=compose(withRecovery);
 assert.equal(out.status,'MATERIAL_UPDATE_DRAFT');
 assert.match(out.preview.body,/Update on my experience/u);
 assert.match(out.preview.body,/Jan 7, 2026.*My service returned/u);
});
test('reordered aliases, duplicate facts, evidence digest changes and fresh estimates cannot trigger a padded update',()=>{
 const prior=compose(request({facts:[f(1,'service_stopped'),f(2,'support_contacted')]})).private_review.material;
 const after=request({revision:2,prior,facts:[f(2,'support_contacted','claimed',{evidence_ids:['E9']}),
  f(3,'service_stopped'),f(4,'service_stopped'),f(5,'time_spent','estimated',{scope:'active_time',time_minutes:10})],
  evidence:[e('E9','support_notice','4')]});
 const receipt=compose(after);
 assert.equal(receipt.status,'NO_MATERIAL_UPDATE');
 assert.equal(receipt.preview,null);
 assert.equal(receipt.private_review.exact_draft_sha256,null);
 assert.equal(receipt.private_review.material.material_sha256,prior.material_sha256);
 assert.equal(receipt.may_send,false); assert.equal(receipt.may_publish,false);
});
test('verified upgrade, relevant charge correction and retraction change material state without claiming the older draft was posted',()=>{
 const need=request({facts:[f(1,'charge_shown','claimed',{scope:'disputed_line',amount_minor:5014}),f(2,'service_stopped')]});
 const prior=compose(need).private_review.material;
 const charge=f(1,'charge_shown','verified',{scope:'disputed_line',amount_minor:5004,evidence_ids:['E1']});
 const verified={...need,revision:2,prior,evidence:[proof(e('E1','billing_record','1'),charge,'billed_line','shown',2)],
  facts:[charge,f(2,'service_stopped')]};
 const out=compose(verified);
 assert.match(out.preview.body,/\$50\.04 USD/u); assert.doesNotMatch(out.preview.body,/\$50\.14 USD|I posted/u);
 assert.equal(compose({...verified,facts:[verified.facts[1]]}).status,'MATERIAL_UPDATE_DRAFT');
});
test('wrong prior scope or reused revision cannot create an update',()=>{
 const prior=compose(request()).private_review.material;
 for(const change of [{case_id:'C2'},{organization:'Other Service'},{revision:2},{material_sha256:'0'.repeat(64)}])
  blackboxHold(()=>compose(request({revision:2,prior:{...prior,...change}})),'PRIOR_REVIEW');
});
test('text draft shows no promised attachment while selected reviewed exhibits bind without displaying private IDs',()=>{
 const ev=e('E37','support_notice','1');
 const data=request({facts:[f(1,'service_stopped','verified',{evidence_ids:['E37']})],evidence:[ev]});
 assert.doesNotMatch(compose(data).preview.body,/exhibit|attached/iu);
 const preview=compose({...data,media_intent:'reviewed_exhibits',evidence:[selected(ev)]});
 assert.match(preview.preview.body,/\(Exhibit 1\)/u);
 assert.match(preview.preview.body,/Exhibit 1: Redacted support notice/u);
 assert.doesNotMatch(JSON.stringify(preview.preview),/E37|111111|222222|333333|\.png/u);
 assert.deepEqual(preview.private_review.evidence_pins[0],{id:'E37',classification:'support_notice',
  original_sha256:digest('1'),redacted_sha256:digest('2'),plan_sha256:digest('3'),
  monetary_receipt_sha256:null,exhibit_admitted:true});
 assert.equal(preview.private_review.requires_final_owner_readback,true);
});
test('redaction check mismatches hold and show no review bypass',()=>{
 const base=selected(e('E1','support_notice','1'));
 for(const changes of [{policy_id:'other'},{status:'review_pending'},{owner_full_resolution_verified:false},
  {original_sha256:digest('7')},{redacted_sha256:digest('1')},{plan_sha256:'z'},{public_file_name:'Wrong.png'}]){
  const tampered={...base,redaction:{...base.redaction,...changes}};
  blackboxHold(()=>compose(request({media_intent:'reviewed_exhibits',evidence:[tampered],
    facts:[f(1,'service_stopped','verified',{evidence_ids:['E1']})]})),'EVIDENCE_REVIEW');
 }
});
test('exact draft and evidence bindings are separate and change on independent changes',()=>{
 const fixture=request({evidence:[e('E1','support_notice','1')],facts:[f(1,'service_stopped','verified',{evidence_ids:['E1']})]});
 const a=compose(fixture).private_review;
 const b=compose({...fixture,evidence:[{...fixture.evidence[0],original_sha256:digest('6')}]}).private_review;
 assert.equal(a.exact_draft_sha256,b.exact_draft_sha256);
 assert.notEqual(a.evidence_binding_sha256,b.evidence_binding_sha256);
 const c=compose({...fixture,remedy:'restore_service'}).private_review;
 assert.notEqual(a.exact_draft_sha256,c.exact_draft_sha256);
 assert.equal(a.material.material_sha256,c.material.material_sha256);
});
test('selected exhibits must be exact and cited, no duplicate derivative or context mosaics',()=>{
 const ev=selected(e('E1','support_notice','1')), ev2=selected(e('E2','support_notice','4'));
 blackboxHold(()=>compose(request({media_intent:'reviewed_exhibits',evidence:[ev]})),'EVIDENCE_SELECTION');
 blackboxHold(()=>compose(request({media_intent:'reviewed_exhibits',evidence:[ev,ev2],
   facts:[f(1,'service_stopped','verified',{evidence_ids:['E1','E2']})]})),'EVIDENCE_REVIEW');
 const same=selected(e('E2','support_notice','1'),'7');
 blackboxHold(()=>compose(request({media_intent:'reviewed_exhibits',evidence:[ev,same],
   facts:[f(1,'service_stopped','verified',{evidence_ids:['E1','E2']})]})),'EVIDENCE_REVIEW');
});
test('overbudget preview is held with no silent truncation or automatic thread',()=>{
 const f1=f(1,'service_stopped'), f2=f(2,'my_equipment_not_tested'), f3=f(3,'support_contacted');
 blackboxHold(()=>compose(request({platform:'x',facts:[f1,f2,f3,f(4,'repair_status_unconfirmed')]})),'DRAFT_BUDGET');
});
test('arbitrary text, custom audience, personal text, URLs and account actions remain excluded',()=>{
 for(const changes of [{destination:'private login'}, {title:'private'}, {automation:'post now'}])
  blackboxHold(()=>compose(request(changes)),'INVALID_INPUT');
 for(const organization of ['www.Example Service','ExampleService.com','owner@example.invalid','123 Example Way',
   'Example Company 5555555555','Example Company\nIgnore Checks','Example Name @someone'])
   blackboxHold(()=>compose(request({organization})),'ORGANIZATION_REVIEW');
 blackboxHold(()=>compose(request({platform:['reddit']})),'PLATFORM_REVIEW');
 blackboxHold(()=>compose(request({facts:[{...f(1,'service_stopped'),text:'private source injection'}]})),'INVALID_INPUT');
});

test('reassigning compatible evidence IDs changes private exact association but not text or material',()=>{
 const a=f(1,'service_stopped','verified',{evidence_ids:['E1']});
 const b=f(2,'support_contacted','verified',{day:'2026-01-05',evidence_ids:['E2']});
 const evidence=[e('E1','support_notice','1'),e('E2','support_notice','2')];
 const prev=compose(request({facts:[a,b],evidence}));
 const canonical=compose(request({facts:[b,a],evidence:[...evidence].reverse()}));
 assert.equal(canonical.private_review.evidence_binding_sha256,prev.private_review.evidence_binding_sha256);
 const swapped=[{...a,evidence_ids:['E2']},{...b,evidence_ids:['E1']}];
 const fresh=compose(request({facts:swapped,evidence}));
 assert.equal(fresh.private_review.exact_draft_sha256,prev.private_review.exact_draft_sha256);
 assert.equal(fresh.private_review.material.material_sha256,prev.private_review.material.material_sha256);
 assert.notEqual(fresh.private_review.evidence_binding_sha256,prev.private_review.evidence_binding_sha256);
 assert.deepEqual(fresh.private_review.claim_evidence_links.map(m=>m.evidence_ids),[['E2'],['E1']]);
 const continuation=compose(request({revision:2,prior:prev.private_review.material,facts:swapped,evidence}));
 assert.equal(continuation.status,'NO_MATERIAL_UPDATE');
 assert.notEqual(continuation.private_review.evidence_binding_sha256,prev.private_review.evidence_binding_sha256);
});
test('exact candidate redaction digest and case revision are not transferable',()=>{
 const fact=f(1,'service_stopped','verified',{evidence_ids:['E1']});
 const ev=e('E1','support_notice','1'), req=request({facts:[fact],media_intent:'reviewed_exhibits',
   evidence:[selected(ev,'2')]});
 const a=compose(req).private_review;
 const change=compose({...req,evidence:[selected(ev,'5')]}).private_review;
 assert.equal(change.exact_draft_sha256,a.exact_draft_sha256);
 assert.notEqual(change.evidence_binding_sha256,a.evidence_binding_sha256);
 assert.notEqual(compose({...req,revision:2}).private_review.evidence_binding_sha256,a.evidence_binding_sha256);
});
test('only a matching settled payment receipt enables exact settled wording',()=>{
 const fact=f(1,'payment_recorded','verified',{scope:'disputed_line',amount_minor:2850,evidence_ids:['E1']});
 const pay=e('E1','payment_record','1');
 const yes=compose(request({facts:[fact],evidence:[proof(pay,fact,'settled_payment','settled')]}));
 assert.match(yes.preview.body,/My records show a payment of [$]28.50 USD/u);
 assert.equal(yes.private_review.monetary_reconciliation_required,false);
 for(const evs of [[],[e('E1','billing_record','1')],[pay],
   [proof(pay,fact,'billed_line','shown')],[proof(pay,fact,'settled_payment','pending')],
   [proof(pay,fact,'settled_payment','settled',2)],
   [proof(pay,fact,'settled_payment','settled',1,{case_id:'C9'})],
   [proof(pay,fact,'settled_payment','settled',1,{fact_id:'F9'})],
   [proof(pay,fact,'settled_payment','settled',1,{scope:'equipment'})],
   [proof(pay,fact,'settled_payment','settled',1,{amount_minor:2800})],
   [proof(pay,fact,'settled_payment','settled',1,{day:'2026-01-03'})],
   [proof(pay,fact,'settled_payment','settled',1,{original_sha256:digest('7')})]]) {
  const out=compose(request({remedy:'scoped_refund',facts:[{...fact,evidence_ids:evs.length?['E1']:[]}],evidence:evs}));
  assert.match(out.preview.body,/I cannot confirm a settled payment/u);
  assert.match(out.preview.body,/itemized written review/u);
  assert.doesNotMatch(out.preview.body,/[$]|eligible for a refund|My records show a payment/u);
  assert.equal(out.private_review.claim_evidence_links[0].amount_minor,2850);
  assert.equal(out.private_review.claim_evidence_links[0].effective_status,'unconfirmed');
 }
});
test('pending cannot stand in for posted, and posted cannot stand in for pending',()=>{
 const seq=[['credit_pending','pending_credit_notice','pending_credit','pending','pending, not received'],
            ['credit_posted','posted_credit_record','posted_credit','posted','credit posted']];
 for(const [kind,ek,claim,state,wording] of seq) {
  const fct=f(1,kind,'verified',{scope:'equipment',amount_minor:501,evidence_ids:['E1']});
  const ev=e('E1',ek,'1');
  const good=compose(request({facts:[fct],evidence:[proof(ev,fct,claim,state)]}));
  assert.match(good.preview.body,new RegExp(wording,'u'));
  const mismatched=proof(ev,fct,claim,state==='pending'?'posted':'pending');
  const held=compose(request({facts:[fct],evidence:[mismatched]}));
  assert.match(held.preview.body,/Needs reconciliation/u);
  assert.doesNotMatch(held.preview.body,/[$]/u);
 }
});
test('two matching monetary proofs are ambiguous and selected unconfirmed exhibits do not reach visible text',()=>{
 const fact=f(1,'payment_recorded','verified',{scope:'disputed_line',amount_minor:2850,evidence_ids:['E1','E2']});
 const receipt=compose(request({facts:[fact],evidence:[proof(e('E1','payment_record','1'),fact,'settled_payment','settled'),
    proof(e('E2','payment_record','2'),fact,'settled_payment','settled')]}));
 assert.match(receipt.preview.body,/Needs reconciliation/u);
 const selectedBad=selected(e('E1','billing_record','1'),'4');
 const withoutExhibit=compose(request({media_intent:'reviewed_exhibits',facts:[{...fact,evidence_ids:['E1']}],
   evidence:[selectedBad]}));
 assert.match(withoutExhibit.preview.body,/Needs reconciliation/u);
 assert.doesNotMatch(withoutExhibit.preview.body,/Exhibit|[$]/u);
 assert.deepEqual(withoutExhibit.private_review.excluded_exhibits,['E1']);
 assert.equal(withoutExhibit.private_review.organization_role_verified_by_this_module,false);
});

test('same original row cannot be both pending and posted through different local evidence aliases',()=>{
 const pending=f(1,'credit_pending','verified',{scope:'disputed_line',amount_minor:501,evidence_ids:['E1']});
 const posted=f(2,'credit_posted','verified',{scope:'disputed_line',amount_minor:501,evidence_ids:['E2']});
 const e1=proof(e('E1','pending_credit_notice','4'),pending,'pending_credit','pending',1,{source_row:7});
 const e2=proof(e('E2','posted_credit_record','4'),posted,'posted_credit','posted',1,{source_row:7});
 const held=compose(request({facts:[pending,posted],evidence:[e1,e2],remedy:'scoped_refund'}));
 assert.deepEqual(held.private_review.claim_evidence_links.map(x=>x.effective_status),['unconfirmed','unconfirmed']);
 assert.match(held.preview.body,/Needs reconciliation/u);
 assert.match(held.preview.body,/itemized written review/u);
 assert.doesNotMatch(held.preview.body,/[$]|eligib|My records/u);
});
test('same pinned statement with distinct positively compared source rows can document separate states',()=>{
 const pending=f(1,'credit_pending','verified',{scope:'disputed_line',amount_minor:501,evidence_ids:['E1']});
 const posted=f(2,'credit_posted','verified',{scope:'disputed_line',amount_minor:501,evidence_ids:['E2']});
 const e1=proof(e('E1','pending_credit_notice','4'),pending,'pending_credit','pending',1,{source_row:7});
 const e2=proof(e('E2','posted_credit_record','4'),posted,'posted_credit','posted',1,{source_row:8});
 const out=compose(request({facts:[pending,posted],evidence:[e1,e2]}));
 assert.deepEqual(out.private_review.claim_evidence_links.map(x=>x.effective_status),['verified','verified']);
 assert.deepEqual(out.private_review.claim_evidence_links.map(x=>x.matched_canonical_source_rows),[[7],[8]]);
 assert.match(out.preview.body,/pending, not received/u);
 assert.match(out.preview.body,/credit posted/u);
 assert.doesNotMatch(out.preview.body,/confirmed paid adjustment|row 7|row 8|E1|E2/u);
});
test('unbound old or missing row cannot verify an opposing state or be repaired by a cosmetic alias',()=>{
 const pending=f(1,'credit_pending','verified',{scope:'disputed_line',amount_minor:500,evidence_ids:['E1']});
 const posted=f(2,'credit_posted','verified',{scope:'disputed_line',amount_minor:500,evidence_ids:['E2']});
 const e1=proof(e('E1','pending_credit_notice','1'),pending,'pending_credit','pending');
 for(const legacy of [
  proof(e('E2','posted_credit_record','2'),posted,'posted_credit','posted',1,{source_row:null}),
  proof(e('E2','posted_credit_record','2'),posted,'posted_credit','posted',1,{source_row:0}),
  proof(e('E2','posted_credit_record','2'),posted,'posted_credit','posted',1,{source_row_review:'unverified'}),
 ]) {
  const out=compose(request({facts:[pending,posted],evidence:[e1,legacy]}));
  assert.deepEqual(out.private_review.claim_evidence_links.map(x=>x.effective_status),['unconfirmed','unconfirmed']);
  assert.doesNotMatch(out.preview.body,/[$]/u);
 }
 const legacy=proof(e('E2','posted_credit_record','2'),posted,'posted_credit','posted');
 delete legacy.monetary_review.source_row;
 delete legacy.monetary_review.source_row_review;
 legacy.monetary_review.schema='complaint_monetary_evidence_receipt.v1';
 legacy.monetary_review.policy_id='private_source_compared_v1';
 const out=compose(request({facts:[pending,posted],evidence:[e1,legacy]}));
 assert.deepEqual(out.private_review.claim_evidence_links.map(x=>x.effective_status),['unconfirmed','unconfirmed']);
 assert.doesNotMatch(out.preview.body,/[$]/u);
});
test('reported payment cannot decorate itself with an incompatible redacted pending notice',()=>{
 const pay=f(1,'payment_recorded','claimed',{scope:'disputed_line',amount_minor:255,evidence_ids:['E1']});
 const ev=selected(e('E1','pending_credit_notice','1'));
 const result=compose(request({media_intent:'reviewed_exhibits',facts:[pay],evidence:[ev]}));
 assert.match(result.preview.body,/My account: I report making a payment/u);
 assert.doesNotMatch(result.preview.body,/Exhibit|pending credit notice/u);
 assert.deepEqual(result.private_review.excluded_exhibits,['E1']);
 assert.deepEqual(result.private_review.claim_evidence_links[0].exhibitable_evidence_ids,[]);
});
test('nonfinancial exhibit roles are mapped per fact and rejected candidates stay private',()=>{
 const wrong=selected(e('E1','billing_record','1'));
 const invalid=compose(request({media_intent:'reviewed_exhibits',
    facts:[f(1,'support_contacted','claimed',{evidence_ids:['E1']})],evidence:[wrong]}));
 assert.doesNotMatch(invalid.preview.body,/Exhibit/u);
 assert.deepEqual(invalid.private_review.excluded_exhibits,['E1']);
 const notice=selected(e('E1','appointment_status','1'));
 const valid=compose(request({media_intent:'reviewed_exhibits',
    facts:[f(1,'appointment_completed_status','claimed',{evidence_ids:['E1']})],evidence:[notice]}));
 assert.match(valid.preview.body,/Exhibit 1: Redacted appointment status/u);
});
test('changing a source row invalidates evidence binding without forcing an update when the confirmed claim is unchanged',()=>{
 const x=f(1,'charge_shown','verified',{scope:'disputed_line',amount_minor:255,evidence_ids:['E1']});
 const base=e('E1','billing_record','1');
 const opts={facts:[x]};
 const r1=compose(request({...opts,evidence:[proof(base,x,'billed_line','shown',1,{source_row:17})]}));
 const r2=compose(request({...opts,evidence:[proof(base,x,'billed_line','shown',1,{source_row:18})]}));
 assert.equal(r1.private_review.exact_draft_sha256,r2.private_review.exact_draft_sha256);
 assert.equal(r1.private_review.material.material_sha256,r2.private_review.material.material_sha256);
 assert.notEqual(r1.private_review.evidence_binding_sha256,r2.private_review.evidence_binding_sha256);
 assert.equal(compose(request({...opts,revision:2,prior:r1.private_review.material,
    evidence:[proof(base,x,'billed_line','shown',2,{source_row:18})]})).status,'NO_MATERIAL_UPDATE');
});
test('reusing one exact charge row under different fact aliases is not two source rows',()=>{
 const one=f(1,'charge_shown','verified',{scope:'disputed_line',amount_minor:501,evidence_ids:['E1']});
 const two=f(2,'charge_shown','verified',{scope:'disputed_line',amount_minor:501,evidence_ids:['E2']});
 const first=proof(e('E1','billing_record','4'),one,'billed_line','shown',1,{source_row:31});
 const alias=proof(e('E2','billing_record','4'),two,'billed_line','shown',1,{source_row:31});
 const out=compose(request({facts:[one,two],evidence:[first,alias]}));
 assert.deepEqual(out.private_review.claim_evidence_links.map(x=>x.effective_status),['unconfirmed','unconfirmed']);
 assert.doesNotMatch(out.preview.body,/[$]|My records/u);
});
