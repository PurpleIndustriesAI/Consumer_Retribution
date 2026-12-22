/* Author model: Astra 6.2. Private preview only. No IO, archive processing or platform actions. */
import { createHash } from 'node:crypto';

const h = (s) => createHash('sha256').update(JSON.stringify(s)).digest('hex');
const PIN = /^[a-f0-9]{64}$/u;
const pin = (v) => typeof v === 'string' && PIN.test(v) && v !== '0'.repeat(64);
const ID = /^[CEF][1-9][0-9]{0,4}$/u;
const HOUSE = Object.freeze({
  reddit: { title:100, body:1800, cards:3 },
  instagram: { title:85, body:800, cards:3 },
  x: { title:60, body:240, cards:1 },
  threads: { title:75, body:450, cards:2 },
  facebook: { title:100, body:1200, cards:1 },
});
const TOPIC = Object.freeze({
  service_outage:'Service interruption',
  repair_status:'Repair status discrepancy',
  billing_dispute:'Disputed service charge',
});
const REQUEST = Object.freeze({
  restore_service:['Please verify and restore my service.','What helped you get service restored?','Please restore my service.','Any steps that got service restored?'],
  itemized_review:['Please provide an itemized written review of the disputed charge.','What process helped you get an itemized billing review?','I’m asking for an itemized review.','What worked to get an itemized review?'],
  explain_repair:['Please explain what was tested and confirm whether another repair visit is needed.','How did you get an accurate repair record in a similar situation?','Please explain what was checked.','What helped clarify a repair status?'],
  scoped_refund:['Please confirm whether the affected service charge is eligible for a refund and explain the amount in writing.','What helped you get a written decision for an affected charge?','I’m asking for a written refund decision.','What helped you get a written decision?'],
});
const KIND = Object.freeze({
  service_stopped:['My service stopped working.','My service stopped.'],
  service_working:['My service started working again.','My service returned.'],
  support_contacted:['I contacted support.','I contacted support.'],
  appointment_completed_status:['The appointment status showed completed.','The status showed completed.'],
  my_equipment_not_tested:['I did not see my equipment tested during the visit.','I did not see my equipment tested.'],
  repair_status_unconfirmed:['I still cannot confirm what repair or testing was done.','I cannot confirm the repair.'],
  charge_shown:['My bill shows a charge','Bill shows a charge'],
  payment_recorded:['My records show a payment','My records show a payment'],
  credit_pending:['A credit was listed as pending, not received','Credit listed pending, not received'],
  credit_posted:['My records show a credit posted','My records show a posted credit'],
  time_spent:['I recorded','I recorded'],
});
const MONEY = Object.freeze({
  charge_shown:['billing_record','billed_line','shown'],
  payment_recorded:['payment_record','settled_payment','settled'],
  credit_pending:['pending_credit_notice','pending_credit','pending'],
  credit_posted:['posted_credit_record','posted_credit','posted'],
});
const AMOUNT = new Set(Object.keys(MONEY));
const LEGACY_MONEY_KEYS = ['schema','policy_id','reviewer_role','status','case_id','revision','fact_id','evidence_id',
  'original_sha256','claim_type','settlement_state','scope','currency','day','amount_minor'];
const MONEY_KEYS = [...LEGACY_MONEY_KEYS,'source_row','source_row_review'];
const EXHIBIT_MATCH = Object.freeze({
  service_stopped:'support_notice',service_working:'support_notice',support_contacted:'support_notice',
  appointment_completed_status:'appointment_status',time_spent:'time_log',
});
const MONEY_SCOPE = Object.freeze({
  charge_shown:'A billed charge needs reconciliation.',
  payment_recorded:'I cannot confirm a settled payment for this entry.',
  credit_pending:'I cannot confirm the status of a possible pending credit.',
  credit_posted:'I cannot confirm that a credit posted.',
});
const SUBJECT = Object.freeze({ disputed_line:'the disputed line', affected_period:'the affected billing period', equipment:'the equipment' });
const TAGS = Object.freeze({verified:'My records:',claimed:'My account:',estimated:'My estimate:'});
const EXHIBIT = Object.freeze({billing_record:'Redacted billing record',payment_record:'Redacted payment record',
  pending_credit_notice:'Redacted pending credit notice',posted_credit_record:'Redacted posted credit record',
  support_notice:'Redacted support notice',appointment_status:'Redacted appointment status',time_log:'Redacted time log'});
const CHECKS = ['owner_full_resolution_verified','original_ocr_reviewed','output_ocr_reviewed','enhanced_rotated_ocr_reviewed',
  'meaning_preserved_verified','metadata_stripped_verified','identifiers_and_body_checked'];
const REQUIREMENT = ['schema','case_id','revision','reviewed_on','platform','organization','organization_reviewed',
  'topic','remedy','media_intent','facts','evidence','prior'];
const officialName = /^[A-Za-z][A-Za-z0-9 &'().]{1,44}[A-Za-z0-9)]$/u;
const illegalOrganization = /(?:[0-9]{3}|www[.]|[.](?:com|org|net|gov|shop|ai|io)(?:$|\W)|[0-9]+\s+\w+\s+(?:st|rd|ave|way|dr|street|road)\b)/iu;

export class Hold extends Error {
  constructor(code){ super(code); this.code=code; this.name='Hold'; }
}
function req(ok,code='INVALID_INPUT') { if (!ok) throw new Hold(code); }
function exact(v,ks) {
  req(v !== null && typeof v==='object' && !Array.isArray(v) &&
    Object.keys(v).length===ks.length && ks.every(k=>Object.hasOwn(v,k)));
}
function local(v,prefix) { return typeof v==='string' && ID.test(v) && v.startsWith(prefix); }
function date(v) {
  req(typeof v==='string' && /^20[0-9]{2}-[0-9]{2}-[0-9]{2}$/u.test(v),'DATE_REVIEW');
  const t=Date.parse(v+'T00:00:00Z');
  req(Number.isFinite(t) && new Date(t).toISOString().slice(0,10)===v,'DATE_REVIEW');
  return v;
}
const order = (a,b) => a<b?-1:a>b?1:0;
const houseCount = (v,platform) => platform==='x'
  ? [...v].reduce((total,c)=>total+(c.codePointAt(0)<128?1:2),0) : [...v].length;
const fmtDay = d => new Date(d+'T00:00:00Z').toLocaleDateString('en-US',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric'});
const fmtUSD=n=>'$'+Math.floor(n/100).toLocaleString('en-US')+'.'+String(n%100).padStart(2,'0')+' USD';

function parseMoneyReceipt(r) {
  if(r===null) return null;
  // An exact older declaration can be retained privately, but it is never a canonical row proof.
  const modern=(typeof r==='object'&&r!==null&&
     (Object.hasOwn(r,'source_row')||Object.hasOwn(r,'source_row_review')));
  const keys=modern?MONEY_KEYS:LEGACY_MONEY_KEYS;
  exact(r,keys);
  req(keys.filter(k=>!['revision','amount_minor','source_row','source_row_review'].includes(k)).every(k=>
    typeof r[k]==='string'&&r[k].length<=80&&/^[a-zA-Z0-9_.-]+$/u.test(r[k]))
    &&Number.isSafeInteger(r.revision)&&r.revision>0&&r.revision<=1000000
    &&Number.isSafeInteger(r.amount_minor)&&r.amount_minor>0&&r.amount_minor<=100000000,'EVIDENCE_REVIEW');
  if(modern) req((r.source_row===null||typeof r.source_row==='number')&&
    (r.source_row_review===null||(typeof r.source_row_review==='string'&&
      /^[a-zA-Z0-9_.-]{1,80}$/u.test(r.source_row_review))),'EVIDENCE_REVIEW');
  const ord=modern&&Number.isSafeInteger(r.source_row)&&r.source_row>=1&&r.source_row<=100000
    &&r.source_row_review==='owner_compared_canonical_source_row'?r.source_row:null;
  const ordered=keys.map(k=>r[k]);
  return {r: Object.fromEntries(keys.map((k,i)=>[k,ordered[i]])),ord,
          hash:h(['complaint_typed_monetary_receipt.v2',ordered])};
}

function matchesMoney(e,x,input) {
  const [evidenceKind,claimType,state]=MONEY[x.kind];
  if(e.kind!==evidenceKind || !e.money || e.money.ord===null) return false;
  const r=e.money.r;
  return r.schema==='complaint_monetary_evidence_receipt.v2'&&r.policy_id==='private_source_row_compared_v2'
    &&r.reviewer_role==='owner'&&r.status==='operator_review_attested'
    &&r.case_id===input.case_id&&r.revision===input.revision&&r.fact_id===x.fact_id
    &&r.evidence_id===e.evidence_id&&r.original_sha256===e.original_sha256
    &&r.claim_type===claimType&&r.settlement_state===state&&r.scope===x.scope&&r.currency==='USD'
    &&r.day===x.day&&r.amount_minor===x.amount_minor;
}

function evidenceMap(evidence, media) {
  req(Array.isArray(evidence)&&evidence.length<=16,'EVIDENCE_REVIEW');
  const map=new Map(), derivatives=new Set(), selectedOriginals=new Set();
  for(const x of evidence) {
    exact(x,['evidence_id','kind','original_sha256','selected','redaction','monetary_review']);
    req(local(x.evidence_id,'E')&&!map.has(x.evidence_id)&&typeof x.kind==='string'&&Object.hasOwn(EXHIBIT,x.kind)&&pin(x.original_sha256)
      && typeof x.selected==='boolean','EVIDENCE_REVIEW');
    if(x.selected) {
      req(media==='reviewed_exhibits','EVIDENCE_SELECTION');
      const r=x.redaction;
      req(typeof r==='object' && r!==null && !Array.isArray(r),'EVIDENCE_REVIEW');
      exact(r,['schema','policy_id','reviewer_role','status','evidence_id','original_sha256','redacted_sha256',
        'plan_sha256','public_file_name',...CHECKS]);
      req(r.schema==='evidence_redaction_receipt.v1'&&r.policy_id==='opaque_defaults_v1'&&r.reviewer_role==='owner'
        &&r.status==='operator_review_attested'&&r.evidence_id===x.evidence_id&&r.original_sha256===x.original_sha256
        &&pin(r.redacted_sha256)&&r.redacted_sha256!==x.original_sha256&&pin(r.plan_sha256)
        &&r.public_file_name==='Evidence_'+x.evidence_id+'.png'&&CHECKS.every(k=>r[k]===true)
        &&!derivatives.has(r.redacted_sha256)&&!selectedOriginals.has(r.original_sha256),'EVIDENCE_REVIEW');
      derivatives.add(r.redacted_sha256);
      selectedOriginals.add(r.original_sha256);
    } else req(x.redaction===null,'EVIDENCE_SELECTION');
    map.set(x.evidence_id,{...x,money:parseMoneyReceipt(x.monetary_review)});
  }
  return map;
}

function canonicalCoordinate(e,input) {
  if(!e.money || e.money.ord===null) return null;
  const r=e.money.r;
  if(r.schema!=='complaint_monetary_evidence_receipt.v2'||r.policy_id!=='private_source_row_compared_v2'
    ||r.reviewer_role!=='owner'||r.status!=='operator_review_attested'||r.case_id!==input.case_id||r.revision!==input.revision
    ||r.evidence_id!==e.evidence_id||r.original_sha256!==e.original_sha256) return null;
  return JSON.stringify([e.original_sha256,e.money.ord]);
}

function factsFrom(facts,map,reviewedOn,input) {
  req(Array.isArray(facts)&&facts.length>=1&&facts.length<=12,'FACT_REVIEW');
  const seen = new Set(), propositions = new Map(), links=[], staged=[];
  const usedCoordinates=new Map();
  for(const e of map.values()){
    const coordinate=canonicalCoordinate(e,input);
    if(coordinate!==null) usedCoordinates.set(coordinate,(usedCoordinates.get(coordinate)??0)+1);
  }
  for(const x of facts){
    exact(x,['fact_id','kind','status','day','scope','amount_minor','time_minutes','evidence_ids']);
    req(local(x.fact_id,'F')&&!seen.has(x.fact_id)&&typeof x.kind==='string'&&Object.hasOwn(KIND,x.kind)
      &&typeof x.status==='string'&&Object.hasOwn(TAGS,x.status),'FACT_REVIEW');
    seen.add(x.fact_id);
    if(x.day!==null) req(date(x.day)<=reviewedOn,'DATE_REVIEW');
    req(x.day!==null || x.status!=='verified','DATE_REVIEW');
    req(Array.isArray(x.evidence_ids)&&x.evidence_ids.length<=3&&new Set(x.evidence_ids).size===x.evidence_ids.length
      &&x.evidence_ids.every(e=>map.has(e))&&(x.status!=='verified'||AMOUNT.has(x.kind)||x.evidence_ids.length>0),'EVIDENCE_REFERENCE');
    let effective=x.status, proofIds=[];
    if(AMOUNT.has(x.kind)) {
      req(typeof x.scope==='string'&&Object.hasOwn(SUBJECT,x.scope)&&Number.isSafeInteger(x.amount_minor)&&x.amount_minor>0
        &&x.amount_minor<=100000000&&x.time_minutes===null&&x.status!=='estimated','AMOUNT_REVIEW');
      proofIds=x.evidence_ids.filter(id=>{
        const evidence=map.get(id);
        const coordinate=canonicalCoordinate(evidence,input);
        return coordinate!==null&&usedCoordinates.get(coordinate)===1&&matchesMoney(evidence,x,input);
      }).sort(order);
      // Exactly one reviewed original row coordinate for one fact, not a local alias.
      if(x.status==='verified'&&proofIds.length!==1) effective='unconfirmed';
    } else if(x.kind==='time_spent') {
      req((x.scope==='active_time'||x.scope==='elapsed_wait')&&x.amount_minor===null
        &&Number.isSafeInteger(x.time_minutes)&&x.time_minutes>0&&x.time_minutes<=86400,'TIME_REVIEW');
      if(x.status==='verified') req(x.evidence_ids.some(e=>map.get(e).kind==='time_log'),'EVIDENCE_REFERENCE');
    } else {
      req(x.scope===null&&x.amount_minor===null&&x.time_minutes===null&&x.status!=='estimated','FACT_REVIEW');
    }
    if(x.kind==='my_equipment_not_tested'||x.kind==='repair_status_unconfirmed') req(x.status==='claimed','FACT_REVIEW');
    if(x.kind==='appointment_completed_status'&&x.status==='verified')
      req(x.evidence_ids.some(e=>map.get(e).kind==='appointment_status'),'EVIDENCE_REFERENCE');
    staged.push({x,effective,proofIds});
  }
  // Do not allow one dated/valued pending/posted version to validate an unresolved opposite version.
  // When both have distinct reviewed canonical rows they describe ledger states, not the allocation of one credit.
  const creditGroups=new Map();
  for(const row of staged) {
    const {x}=row;
    if(x.kind!=='credit_pending'&&x.kind!=='credit_posted') continue;
    const key=JSON.stringify([x.day,x.scope,x.amount_minor]);
    if(!creditGroups.has(key)) creditGroups.set(key,[]);
    creditGroups.get(key).push(row);
  }
  for(const group of creditGroups.values()) {
    if(new Set(group.map(r=>r.x.kind)).size>1&&group.some(r=>r.proofIds.length!==1))
      for(const row of group) { row.effective='unconfirmed'; row.proofIds=[]; }
  }
  for(const {x,effective,proofIds} of staged) {
    const evidenceIds=[...x.evidence_ids].sort(order);
    // Display requires a compatible role, even for reported facts. Financial exhibits also require an exact reviewed row.
    const safeForDisplay=effective==='unconfirmed'?[]:
       AMOUNT.has(x.kind) ? (proofIds.length===1?proofIds:[]) :
       evidenceIds.filter(id=>EXHIBIT_MATCH[x.kind]===map.get(id).kind);
    links.push({fact_id:x.fact_id,claim_type:x.kind,claimed_status:x.status,effective_status:effective,
      day:x.day,scope:x.scope,amount_minor:x.amount_minor,time_minutes:x.time_minutes,
      evidence_ids:evidenceIds,exhibitable_evidence_ids:safeForDisplay,matched_monetary_proof_ids:proofIds,
      matched_canonical_source_rows:proofIds.map(id=>map.get(id).money.ord)});
    const canonical=[x.day,x.kind,effective,x.scope,effective==='unconfirmed'?null:x.amount_minor,x.time_minutes];
    const key=JSON.stringify(canonical);
    if(!propositions.has(key)) propositions.set(key,{...x,status:effective,key,evidence_ids:[]});
    const item=propositions.get(key);
    item.evidence_ids=[...new Set([...item.evidence_ids,...safeForDisplay])].sort(order);
  }
  const rows=[...propositions.values()].sort((a,b)=>order(a.day??'9999',b.day??'9999')||order(a.key,b.key));
  req(rows.some(x=>x.status!=='estimated'),'FACT_REVIEW');
  return {rows,links:links.sort((a,b)=>order(a.fact_id,b.fact_id))};
}

function factText(x, compact, ids) {
  if(x.status==='unconfirmed') {
    const dateLabel=x.day?fmtDay(x.day)+' ':'';
    return dateLabel+'Needs reconciliation: '+MONEY_SCOPE[x.kind];
  }
  const pair=KIND[x.kind];
  let words=pair[compact?1:0];
  if(x.status==='claimed') {
    if(x.kind==='charge_shown') words='I report seeing a charge';
    if(x.kind==='payment_recorded') words='I report making a payment';
    if(x.kind==='credit_pending') words='I report a pending credit, not a credit received';
    if(x.kind==='credit_posted') words='I report seeing a posted credit';
  }
  if(AMOUNT.has(x.kind)) words+=' of '+fmtUSD(x.amount_minor)+' for '+SUBJECT[x.scope]+'.';
  if(x.kind==='time_spent') {
    const time=x.time_minutes+' minute'+(x.time_minutes===1?'':'s');
    const scope=x.scope==='active_time' ? 'actively handling this' : 'of elapsed waiting, not active work';
    words=(x.status==='estimated'?'I estimate about ':x.status==='verified'?'My notes record ':'I report spending ')+time+' '+scope+'.';
  }
  const safeRefs=[...new Set(x.evidence_ids.filter(e=>ids.has(e)).map(e=>ids.get(e)))].sort((a,b)=>a-b);
  const exhibits=safeRefs.length ? ' (Exhibit'+(safeRefs.length>1?'s ':' ')+safeRefs.join(', ')+')' : '';
  const dateLabel=x.day ? fmtDay(x.day)+' ' : '';
  return dateLabel+TAGS[x.status]+' '+words+exhibits;
}

export function composePlatformDraft(input) {
  exact(input,REQUIREMENT);
  req(input.schema==='complaint_platform_compose.v3'&&local(input.case_id,'C')
    && Number.isSafeInteger(input.revision)&&input.revision>0 && input.revision<=1000000,
  'CASE_REVIEW');
  req(typeof input.organization==='string'&&officialName.test(input.organization)&&!illegalOrganization.test(input.organization)
    &&input.organization_reviewed===true,'ORGANIZATION_REVIEW');
  const p=input.platform;
  req(['text_only','reviewed_exhibits'].includes(input.media_intent)&&typeof p==='string'&&Object.hasOwn(HOUSE,p)
    &&typeof input.topic==='string'&&Object.hasOwn(TOPIC,input.topic)
    &&typeof input.remedy==='string'&&Object.hasOwn(REQUEST,input.remedy),'PLATFORM_REVIEW');
  const reviewedOn=date(input.reviewed_on);
  const emap=evidenceMap(input.evidence,input.media_intent);
  const {rows:facts,links}=factsFrom(input.facts,emap,reviewedOn,input);
  const mentioned=new Set(links.flatMap(x=>x.evidence_ids));
  const admissible=new Set(facts.flatMap(x=>x.evidence_ids));
  const candidates=[...emap.values()].filter(v=>v.selected).sort((a,b)=>order(a.evidence_id,b.evidence_id));
  req(candidates.length<=HOUSE[p].cards&&candidates.every(e=>mentioned.has(e.evidence_id))&&
    (input.media_intent!=='reviewed_exhibits'||candidates.length>0),'EVIDENCE_SELECTION');
  const selected=candidates.filter(e=>admissible.has(e.evidence_id));
  const ids=new Map(selected.map((e,i)=>[e.evidence_id,i+1]));
  const pins=[...emap.values()].sort((a,b)=>order(a.evidence_id,b.evidence_id)).map(x=>({
    id:x.evidence_id, classification:x.kind, original_sha256:x.original_sha256,
    redacted_sha256:x.selected?x.redaction.redacted_sha256:null, plan_sha256:x.selected?x.redaction.plan_sha256:null,
    monetary_receipt_sha256:x.money?x.money.hash:null, exhibit_admitted:ids.has(x.evidence_id),
  }));
  const moneyReconcile=facts.some(x=>x.status==='unconfirmed');
  const requestKey=moneyReconcile?'itemized_review':input.remedy;
  const material=h(['complaint_material.v2',facts.filter(x=>x.status!=='estimated').map(x=>x.key)]);
  const binding={policy:'complaint_platform_compose.v3',case_id:input.case_id,revision:input.revision,platform:p,
    organization:input.organization,reviewed_on:reviewedOn,topic:input.topic,requested_remedy:input.remedy,
    effective_remedy:requestKey,media_intent:input.media_intent,claims:links,evidence:pins};
  const privateReview={
    material:{schema:'complaint_private_material.v2',case_id:input.case_id,organization:input.organization,
      revision:input.revision,material_sha256:material},
    exact_draft_sha256:null, evidence_binding_sha256:h(['complaint_evidence_binding.v3',binding]),
    evidence_pins:pins,claim_evidence_links:links,monetary_reconciliation_required:moneyReconcile,
    excluded_exhibits:candidates.filter(e=>!ids.has(e.evidence_id)).map(e=>e.evidence_id),
    organization_role_verified_by_this_module:false,attachments_verified_by_this_module:false,
    requires_final_owner_readback:true,
    notice:selected.length?'This variant expects separately reviewed exhibits. Recheck exact final bytes or choose text only.':
      'Text variant. No image or other private evidence is promised as attached.',
  };
  if(input.prior!==null) {
    exact(input.prior,['schema','case_id','organization','revision','material_sha256']);
    req(input.prior.schema==='complaint_private_material.v2'&&input.prior.case_id===input.case_id
      &&input.prior.organization===input.organization&&Number.isSafeInteger(input.prior.revision)
      &&input.prior.revision>=1&&input.prior.revision<input.revision&&pin(input.prior.material_sha256),'PRIOR_REVIEW');
    if(input.prior.material_sha256===material) return {status:'NO_MATERIAL_UPDATE',preview:null,may_send:false,
      may_publish:false,private_review:privateReview};
  }
  const title=TOPIC[input.topic]+' with '+input.organization;
  const reviewUpdate=input.prior!==null;
  const lead=(reviewUpdate?'Update on my experience with ':'I’m sharing my experience with ')+input.organization+'.';
  const compact=p==='x'||p==='threads', request=REQUEST[requestKey];
  const leadParts={
    reddit:[lead,'','What happened'],
    instagram:[TOPIC[input.topic]+' with '+input.organization,lead,''],
    x:[(reviewUpdate?'Update: ':'')+title],
    threads:[lead],
    facebook:[lead,'','What happened'],
  };
  const tailParts={
    reddit:['','What I’m asking for',request[0],'',request[1]],
    instagram:['',request[0],request[1]],
    x:[request[2],request[3]],
    threads:[request[2],request[3]],
    facebook:['','What I’m asking for',request[0],'',request[1]],
  };
  const care=facts.some(f=>f.kind==='my_equipment_not_tested')
    ? [compact?'I cannot rule out other checks.':'I do not know whether other checks were performed.'] : [];
  const extras=selected.length ? ['',...selected.map((e,i)=>'Exhibit '+(i+1)+': '+EXHIBIT[e.kind])] : [];
  const body=[...leadParts[p],...facts.map(x=>factText(x,compact,ids)),...care,...extras,...tailParts[p]].join('\n')+'\n';
  req(houseCount(title,p)<=HOUSE[p].title&&houseCount(body,p)<=HOUSE[p].body,'DRAFT_BUDGET');
  const preview={platform:p,title:p==='reddit'?title:null,body};
  privateReview.exact_draft_sha256=h(['complaint_platform_draft.v3',preview]);
  return {status:reviewUpdate?'MATERIAL_UPDATE_DRAFT':'INITIAL_PRIVATE_DRAFT',may_send:false,may_publish:false,preview,
    private_review:privateReview};
}
