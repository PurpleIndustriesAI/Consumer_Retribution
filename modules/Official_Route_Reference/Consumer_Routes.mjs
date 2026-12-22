/* Model: Astra 6.2. Offline resource selection and private review; no network or file IO. */
import { createHash } from 'node:crypto';
const CHECKED='2026-12-22';
export const USA='https://www.usa.gov/state-consumer';
export const NAAG='https://www.naag.org/our-work/center-for-consumer-protection/consumer-file-a-complaint/';
const routes=Object.freeze({
  or_doj:['Oregon Department of Justice','state_intake','https://www.doj.state.or.us/consumer-protection/consumer-complaints/',
    'https://www.doj.state.or.us/oregon-department-of-justice/legal-notice/','Reviews, referrals, and public records disclosure may apply.'],
  wa_ag:['Washington Attorney General','state_intake','https://www.atg.wa.gov/file-complaint',
    'https://www.atg.wa.gov/consumer-complaints','Informal complaint support, not personal counsel or a ruling. Verify information sharing.'],
  ca_doj:['California Department of Justice','state_intake','https://oag.ca.gov/contact/consumer-complaint-against-business-or-company',
    'https://oag.ca.gov/consumers','Check the referral table first. The business complaint form terms may authorize disclosure to the company.'],
  fcc:['FCC Consumer Inquiries and Complaints Center','federal_telecom','https://consumercomplaints.fcc.gov/hc/en-us',
    'https://consumercomplaints.fcc.gov/hc/en-us/articles/202752940-How-the-FCC-Handles-Your-Complaint',
    'Use an informal complaint category, not a story. Some eligible complaints are served on the provider.'],
  ftc:['FTC ReportFraud','federal_enforcement_tip','https://reportfraud.ftc.gov/',
    'https://consumer.ftc.gov/articles/solving-problems-business-returns-refunds-and-other-resolutions',
    'For suspect conduct. The reporting system does not resolve individual complaints.'],
  cfpb:['Consumer Financial Protection Bureau','federal_financial_product','https://www.consumerfinance.gov/complaint/',
    'https://www.consumerfinance.gov/complaint/data-use/','Relevant consumer financial products only. Check what data the CFPB shares or publishes.'],
  bbb:['Better Business Bureau','private_nonprofit','https://www.bbb.org/file-a-complaint',
    'https://www.bbb.org/process-of-complaints-and-reviews/complaints','Not a regulator or court. Complaint and response text may be published.'],
  vz_support:['Verizon Business Support','corporate','https://www.verizon.com/business/support/contact-us/',
    'https://www.verizon.com/business/support/contact-us/','Match the My Business Wireless or Fios Business section to the exact account.'],
  vz_vec:['Verizon Enterprise Center','corporate','https://www.verizon.com/business/support/vec/billing/billing-questions-credits-disputes/',
    'https://www.verizon.com/business/support/vec/billing/billing-questions-credits-disputes/','Enterprise Center only. Check the agreement and whether a case already exists.'],
  cl_home:['CenturyLink Residential Support','corporate','https://www.centurylink.com/home/help/contact.html',
    'https://www.centurylink.com/aboutus/legal/internet-subscriber-agreement.html','Residential support only; separate from a business account. Regional contact options differ.'],
  or_court:['Oregon Judicial Department','court_information','https://www.courts.oregon.gov/forms/pages/small-claims.aspx',
    'https://www.courts.oregon.gov/forms/pages/small-claims.aspx','Check current local rules and get legal advice where needed. No eligibility is inferred.'],
  wa_court:['Washington Courts','court_information','https://info.courts.wa.gov/support/solutions/articles/72000577084-file-a-small-claim-in-washington-state',
    'https://www.courts.wa.gov/newsinfo/resources/?altMenu=smal&fa=newsinfo_jury.display&fileID=who&folderID=brochure_scc',
    'Check current proper district court and local requirements. No eligibility is inferred.'],
  ca_court:['California Courts','court_information','https://selfhelp.courts.ca.gov/small-claims-california',
    'https://selfhelp.courts.ca.gov/small-claims/before-you-start','Review the official guide and local small claims advisor. No eligibility is inferred.'],
  arbitration:['United States Courts legal glossary','arbitration_information','https://www.uscourts.gov/glossary',
    'https://www.uscourts.gov/glossary','General terms only. Examine the actual contract, current forum rules, and qualified advice.'],
});
const byState=Object.freeze({OR:['or_doj','or_court'],WA:['wa_ag','wa_court'],CA:['ca_doj','ca_court']});
const STATES=new Set(('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC AS GU MP PR VI').split(' '));
const VENUES=new Set(['company','state_consumer','fcc','ftc','cfpb','bbb','small_claims_info','arbitration_info']);
const telecom=Object.freeze({telecom_phone:'Phone',telecom_internet:'Internet',telecom_tv:'TV'});
const finance=Object.freeze({bank_account:'Bank account',consumer_credit_card:'Consumer card',consumer_debt_collection:'Consumer debt collection',
  consumer_credit_reporting:'Consumer credit reporting',consumer_loan:'Consumer loan'});
const common=Object.freeze({billing_service:'Service billing',repair_service:'Product or service repair',retail_purchase:'Retail purchase'});
const goals=Object.freeze({billing_review:'Please give me a written review and explain the billing entries.',
  repair:'Please explain what was checked and what repair or replacement is available.',
  written_response:'Please explain the review and proposed resolution in writing.',
  report_patterns:'I am reporting a concern for review, not seeking an individual ruling through this system.',
  legal_information:null});
const kinds=new Set(['transaction','billing','service','repair_status','contact_attempt','provider_response','reported_suspicion']);
const types=new Set(['receipt','invoice','contract_excerpt','provider_notice','personal_timeline','case_confirmation']);
const grades=new Set(['documented','reported','estimated']);
const scopes=new Set(['disputed_item','affected_service_period','prior_contact','reported_concern']);
const byFact=Object.freeze({
 transaction:['receipt','invoice','contract_excerpt'], billing:['invoice','receipt','provider_notice'],
 service:['provider_notice','personal_timeline'], repair_status:['provider_notice','personal_timeline'],
 contact_attempt:['provider_notice','personal_timeline','case_confirmation'],
 provider_response:['provider_notice','case_confirmation'], reported_suspicion:[],
});
const MATCH=/^[a-f0-9]{64}$/u;
const pin=v=>typeof v==='string'&&MATCH.test(v)&&v!=='0'.repeat(64);
const h=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const id=(v,p)=>typeof v==='string'&&new RegExp('^'+p+'[1-9][0-9]{0,4}$','u').test(v);
const text=(v,cap)=>typeof v==='string'&&v.length&&v.length<=cap&&v===v.trim()&&v.normalize('NFKC')===v&&
   !/[@<>\x60|]|[\p{Cc}\p{Cf}]|https?:|www\.|[0-9](?:[(). +_:-]*[0-9]){5}/iu.test(v);
export class Held extends Error { constructor(code){super(code);this.code=code;} }
const need=(condition,code='INVALID_PACKET')=>{ if(!condition) throw new Held(code); };
const exact=(o,fields)=>need(o!==null&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).length===fields.length&&
 fields.every(k=>Object.hasOwn(o,k)));
const cmp=(a,b)=>a<b?-1:a>b?1:0;
function iso(v){
  need(typeof v==='string'&&/^20\d{2}-\d{2}-\d{2}$/u.test(v),'DATE_REVIEW');
  const d=Date.parse(v+'T00:00:00Z');
  need(Number.isFinite(d)&&new Date(d).toISOString().slice(0,10)===v,'DATE_REVIEW');return d;
}
function directory(state){
  return {state_code:state,direct_route_status:state!==null&&Object.hasOwn(byState,state)
    ?'checked_subset':'not_individually_verified',usagov:USA,naag:NAAG,directory_accepts_complaints:false};
}
function route(id){
  const [label,type,url,authority,privacy]=routes[id];
  return {id,label,type,url,authority,privacy,checked_on_utc:CHECKED,mode:'manual_review_only'};
}
function select(x){
  const {venue,issue,account_kind:kind,goal,state,company_route:co}=x;
  const consumer=kind==='consumer', t=Object.hasOwn(telecom,issue), f=Object.hasOwn(finance,issue), c=Object.hasOwn(common,issue);
  if(venue==='state_consumer'){
    if(!state) return ['STATE_SELECTION_REQUIRED'];
    if(!consumer||(!c&&!t&&issue!=='suspected_scam')||goal==='legal_information'||
        (goal==='report_patterns'&&issue!=='suspected_scam')) return ['STATE_SCOPE_REVIEW'];
    return Object.hasOwn(byState,state) ? ['DRAFT_ONLY',byState[state][0],'General consumer concern'] : ['DIRECTORY_ONLY'];
  }
  if(venue==='company'){
    if(['report_patterns','legal_information'].includes(goal)) return ['COMPANY_SCOPE_REVIEW'];
    if(kind==='business'&&((co==='verizon_my_business_wireless'&&issue==='telecom_phone')||
       (co==='verizon_fios_business'&&issue==='telecom_internet'))) return ['DRAFT_ONLY','vz_support',telecom[issue]];
    if(co==='verizon_enterprise_center'&&kind==='business'&&t&&goal==='billing_review') return ['DRAFT_ONLY','vz_vec',telecom[issue]];
    if(co==='centurylink_residential'&&consumer&&['telecom_internet','telecom_phone'].includes(issue))
      return ['DRAFT_ONLY','cl_home',telecom[issue]];
    return ['COMPANY_SCOPE_REVIEW'];
  }
  if(venue==='fcc') return t&&consumer&&['billing_review','repair','written_response'].includes(goal)
    ? ['DRAFT_ONLY','fcc',telecom[issue]]:['FCC_SCOPE_REVIEW'];
  if(venue==='ftc') return issue==='suspected_scam'&&consumer&&goal==='report_patterns'
    ? ['DRAFT_ONLY','ftc','Suspected scam or deceptive conduct'] : ['FTC_SCOPE_REVIEW'];
  if(venue==='cfpb') return f&&consumer&&['billing_review','written_response'].includes(goal)
    ? ['DRAFT_ONLY','cfpb',finance[issue]]:['CFPB_SCOPE_REVIEW'];
  if(venue==='bbb') return consumer&&(t||c)&&['billing_review','repair','written_response'].includes(goal)
    ? ['DRAFT_ONLY','bbb','Business dispute'] : ['BBB_SCOPE_REVIEW'];
  if(venue==='small_claims_info') return goal==='legal_information'&&state&&Object.hasOwn(byState,state)
    ? ['INFORMATION_ONLY',byState[state][1]] : ['COURT_SCOPE_REVIEW'];
  return goal==='legal_information' ? ['INFORMATION_ONLY','arbitration'] : ['ARBITRATION_SCOPE_REVIEW'];
}
function factsAndDocs(input){
  need(Array.isArray(input.facts)&&input.facts.length<=20&&Array.isArray(input.documents)&&input.documents.length<=16);
  const docs=new Map();
  for(const d of input.documents){
    exact(d,['id','kind','case_id','scopes','source_sha256','selected_copy_sha256','selection','review']);
    need(id(d.id,'E')&&!docs.has(d.id)&&types.has(d.kind)&&d.case_id===input.case_id&&Array.isArray(d.scopes)&&d.scopes.length>=1&&d.scopes.length<=4&&
      new Set(d.scopes).size===d.scopes.length&&d.scopes.every(x=>scopes.has(x))&&pin(d.source_sha256)&&
      ['source_only','minimal_private_copy'].includes(d.selection),'DOCUMENT_REVIEW');
    need(d.selection==='source_only' ? d.selected_copy_sha256===null&&['source_recorded','owner_compared_source'].includes(d.review) :
      pin(d.selected_copy_sha256)&&d.source_sha256!==d.selected_copy_sha256&&d.review==='owner_compared_minimal_copy','DOCUMENT_REVIEW');
    docs.set(d.id,{...d,scopes:[...d.scopes].sort(cmp)});
  }
  const used=new Set(), facts=[], when=iso(input.reviewed_on);
  for(const f of input.facts){
    exact(f,['id','kind','status','day','text','scope','evidence_ids']);
    need(id(f.id,'F')&&!used.has(f.id)&&kinds.has(f.kind)&&grades.has(f.status)&&text(f.text,400)&&
      scopes.has(f.scope),'FACT_REVIEW');
    used.add(f.id);
    if(f.day!==null) need(iso(f.day)<=when,'DATE_REVIEW');
    need(Array.isArray(f.evidence_ids)&&f.evidence_ids.length<=6&&new Set(f.evidence_ids).size===f.evidence_ids.length&&
      f.evidence_ids.every(e=>docs.has(e)&&docs.get(e).scopes.includes(f.scope))&&(f.status!=='documented'||
        (f.evidence_ids.length>=1&&f.evidence_ids.every(e=>byFact[f.kind].includes(docs.get(e).kind)&&docs.get(e).review!=='source_recorded'))),'FACT_EVIDENCE');
    need(f.kind!=='reported_suspicion'||f.status==='reported','FACT_REVIEW');
    facts.push({id:f.id,kind:f.kind,status:f.status,...(f.day!==null?{day:f.day}:{}),statement:f.text,scope:f.scope,
      evidence_ids:[...f.evidence_ids].sort(cmp)});
  }
  facts.sort((a,b)=>cmp(a.day??'9999',b.day??'9999')||cmp(a.id,b.id));
  return {facts,docs:[...docs.values()].sort((a,b)=>cmp(a.id,b.id))};
}
const privacy={may_submit:false,may_send:false,may_call:false,may_attach:false,legal_advice:false};
export function planConsumerRoute(input) {
  exact(input,['schema','case_id','revision','reviewed_on','venue','state','state_and_scope_reviewed','account_kind','issue','goal',
    'company_route','company_label','facts','documents','prior']);
  need(input.schema==='consumer_route_review_request.v1'&&id(input.case_id,'C')&&Number.isSafeInteger(input.revision)&&
    input.revision>0&&input.revision<=1000000&&VENUES.has(input.venue),'CASE_REVIEW');
  need(input.state===null||STATES.has(input.state),'STATE_REVIEW');
  need(['consumer','business','unknown'].includes(input.account_kind)&&typeof input.issue==='string'&&
    (Object.hasOwn(common,input.issue)||Object.hasOwn(finance,input.issue)||Object.hasOwn(telecom,input.issue)||
      input.issue==='suspected_scam')&&typeof input.goal==='string'&&Object.hasOwn(goals,input.goal),'ISSUE_REVIEW');
  need(['none','verizon_my_business_wireless','verizon_fios_business','verizon_enterprise_center',
    'centurylink_residential','other'].includes(input.company_route)&&(input.venue==='company'||input.company_route==='none'),
    'COMPANY_SCOPE_REVIEW');
  need(input.company_label===null||text(input.company_label,70),'COMPANY_LABEL_REVIEW');
  need(input.state_and_scope_reviewed===true,'OWNER_SCOPE_REVIEW');
  const age=(iso(input.reviewed_on)-iso(CHECKED))/86400000;
  need(age>=0&&age<=30,'SOURCE_RECHECK_REQUIRED');
  const [status,rid,classification]=select(input), candidate=rid?route(rid):null;
  const base={schema:'consumer_route_plan.v1',status,route:candidate,...privacy};
  if(status!=='DRAFT_ONLY') return {...base,...(input.venue==='state_consumer'?{directory:directory(input.state)}:{})};
  const {facts,docs}=factsAndDocs(input);
  const privateFields={subject_category:classification,...(input.company_label!==null?{organization:input.company_label}:{}),
    ...(facts.length?{chronology:facts}:{}),requested_outcome:goals[input.goal]};
  const cited=new Set(facts.flatMap(z=>z.evidence_ids));
  const documentPlan=docs.filter(d=>cited.has(d.id)).map(d=>({...d,may_attach:false,
    plan:d.selection==='minimal_private_copy'?'manual_channel_privacy_review':'reference_only_never_attach_original'}));
  const bind=h(['consumer_route_plan.v1',input.case_id,input.revision,input.reviewed_on,input.venue,input.state,
    input.account_kind,input.issue,input.goal,input.company_route,rid,privateFields,documentPlan]);
  if(input.prior!==null){
    exact(input.prior,['schema','case_id','venue','route_id','plan_sha256','receipt_sha256']);
    need(input.prior.schema==='consumer_owner_reported_receipt.v1'&&input.prior.case_id===input.case_id&&
      input.prior.venue===input.venue&&input.prior.route_id===rid&&pin(input.prior.plan_sha256)&&pin(input.prior.receipt_sha256),
      'RECEIPT_SCOPE_REVIEW');
    return {...base,status:'HOLD_EXISTING_SUBMISSION_REVIEW'};
  }
  return {...base,status:facts.length?'DRAFT_ONLY':'DRAFT_NEEDS_FACTS',private_fields:privateFields,
    private_documents:documentPlan,plan_sha256:bind,review:{case_id:input.case_id,venue:input.venue,route_id:rid,
      reviewed_on:input.reviewed_on,owner_must_verify_actual_form:true,omit_unknown_fields:true,
      contact_only_in_verified_official_form:true,company_label_verified_by_tool:false,review_disclosure:true,
      prior_review_does_not_transfer:true}};
}
export function recordLaterOwnerReceipt(plan,r,observedOn) {
  exact(r,['schema','case_id','venue','route_id','plan_sha256','receipt_sha256','submitted_on','source','owner_record_compared']);
  need(plan&&plan.schema==='consumer_route_plan.v1'&&plan.status==='DRAFT_ONLY'&&plan.may_submit===false&&pin(plan.plan_sha256)&&
    plan.review&&r.schema==='consumer_owner_reported_receipt.v1'&&r.case_id===plan.review.case_id&&r.venue===plan.review.venue&&
    r.route_id===plan.review.route_id&&r.plan_sha256===plan.plan_sha256&&pin(r.receipt_sha256)&&r.owner_record_compared===true&&
    ['issuer_confirmation_page','issuer_confirmation_email'].includes(r.source)&&iso(r.submitted_on)>=iso(plan.review.reviewed_on)&&iso(r.submitted_on)<=iso(observedOn),
    'RECEIPT_SCOPE_REVIEW');
  return {status:'OWNER_REPORTED_RECEIPT',issuer_verified_by_tool:false,submission_verified_by_tool:false,may_submit:false,
    prior:{schema:r.schema,case_id:r.case_id,venue:r.venue,route_id:r.route_id,plan_sha256:r.plan_sha256,receipt_sha256:r.receipt_sha256}};
}

const observations=Object.freeze({
  rate_limit:'PAUSED_RATE_LIMIT',
  challenge:'PAUSED_OWNER_CHALLENGE',
  sign_in:'PAUSED_OWNER_SIGN_IN',
  explicit_automation_refusal:'STOPPED_AUTOMATION_REFUSED',
  validation:'PAUSED_FORM_VALIDATION',
  uncertain_submission:'HOLD_SUBMISSION_READBACK',
  generic_refusal:'STOPPED_UNCLASSIFIED_REFUSAL',
  receipt_owner_verified:'OWNER_VERIFIED_RECEIPT_RECORDED',
});
function exactUTC(v) {
  need(typeof v==='string'&&/^20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/u.test(v),'OBSERVATION_TIME');
  const n=Date.parse(v);
  need(Number.isFinite(n)&&new Date(n).toISOString().replace('.000','')===v,'OBSERVATION_TIME');
  return n;
}
export function reviewFormObservation(observation,plan=null) {
  exact(observation,['schema','surface','kind','observed_at_utc','retry_after_seconds','retry_after_utc',
    'submission_may_have_happened','receipt']);
  const o=observation;
  need(o.schema==='manual_form_observation.v1'&&['consumer_venue','social_composer'].includes(o.surface)&&
    typeof o.kind==='string'&&Object.hasOwn(observations,o.kind)&&typeof o.submission_may_have_happened==='boolean',
    'OBSERVATION_REVIEW');
  const observed=exactUTC(o.observed_at_utc), max=30*86400*1000, wants=o.kind==='rate_limit';
  need(wants||(o.retry_after_seconds===null&&o.retry_after_utc===null),'OBSERVATION_REVIEW');
  need(o.retry_after_seconds===null||o.retry_after_utc===null,'OBSERVATION_REVIEW');
  let next=null;
  if(o.retry_after_seconds!==null) {
    need(Number.isSafeInteger(o.retry_after_seconds)&&o.retry_after_seconds>=0&&o.retry_after_seconds<=max/1000,
      'OBSERVATION_REVIEW');
    next=observed+o.retry_after_seconds*1000;
  } else if(o.retry_after_utc!==null) {
    next=exactUTC(o.retry_after_utc);need(next>=observed&&next-observed<=max,'OBSERVATION_REVIEW');
  }
  const result={schema:'manual_form_review.v1',surface:o.surface,status:observations[o.kind],
    may_dispatch:false,may_retry:false,keep_draft_private:true,receipt_verified_by_tool:false};
  if(o.kind==='receipt_owner_verified'){
    // Consumer forms require the same private plan, exact draft scope and owner's independent comparison.
    if(o.surface==='consumer_venue') {
      const record=recordLaterOwnerReceipt(plan,o.receipt,o.observed_at_utc.slice(0,10));
      return {...result,owner_reported_receipt:record.prior,instruction:'Compare the saved confirmation with the exact earlier action. Do not refile.'};
    }
    exact(o.receipt,['schema','action_sha256','receipt_sha256','owner_record_compared','source']);
    need(plan&&plan.surface==='social_composer'&&pin(plan.action_sha256)&&
      o.receipt.schema==='social_owner_receipt.v1'&&o.receipt.action_sha256===plan.action_sha256&&pin(o.receipt.receipt_sha256)&&
      o.receipt.owner_record_compared===true&&o.receipt.source==='native_post_confirmation','RECEIPT_SCOPE_REVIEW');
    return {...result,owner_reported_receipt:{source:o.receipt.source,action_sha256:o.receipt.action_sha256,
       receipt_sha256:o.receipt.receipt_sha256},instruction:'Compare the native confirmation to the earlier action. Do not repost.'};
  }
  need(o.receipt===null,'OBSERVATION_REVIEW');
  if(o.submission_may_have_happened||o.kind==='uncertain_submission')
    return {...result,status:'HOLD_SUBMISSION_READBACK',instruction:'Read the exact existing case or post confirmation before deciding whether any repeat is needed. Do not submit again.'};
  if(wants) return {...result,...(next!==null?{owner_review_not_before_utc:new Date(next).toISOString().replace('.000','')}:{}),
    instruction:'Respect the site window; only the owner may resume a normal reviewed workflow. No automatic retry.'};
  const instructions={
    challenge:'Pause and let the owner use the normal site challenge. Do not work around protections.',
    sign_in:'Pause and let the owner use the normal signed in flow. Do not take credentials or reuse identity.',
    explicit_automation_refusal:'Stop the automated flow. Use an allowed manual route if available.',
    validation:'Check only the actual site validation and requested facts. Correct the private draft before new review.',
    generic_refusal:'Stop and inspect the exact site message. Do not guess that the cause was anti automation.',
  };
  return {...result,instruction:instructions[o.kind]};
}
