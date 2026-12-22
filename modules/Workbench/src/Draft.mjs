// Model provenance: Astra 6.2. Local data only. No publishing or online lookup.
import { createHash } from "node:crypto";

export const POLICY = "consumer_complaint_private_stage_v2";
export const EVIDENCE_POLICY = "opaque_defaults_v1";
export const SHA256 = /^[a-f0-9]{64}$/u;
export const EID = /^E(?:0|[1-9][0-9]{0,5})$/u;
export const PLATFORM = Object.freeze({
  reddit: { title: 100, body: 1800, cards: 3, ext: "md", compact: false },
  instagram: { title: 85, body: 800, cards: 3, ext: "txt", compact: false },
  x: { title: 60, body: 240, cards: 1, ext: "txt", compact: true },
  threads: { title: 75, body: 450, cards: 2, ext: "txt", compact: true },
  facebook: { title: 100, body: 1200, cards: 1, ext: "txt", compact: false },
});
const MARK = Object.freeze({ verified: "Verified in my records", claimed: "My account", estimated: "My estimate" });
export class Hold extends Error {
  constructor(code) { super(code); this.name = "Hold"; this.code = code; }
}
export const hold = (code) => { throw new Hold(code); };
export const sha = (data) => createHash("sha256").update(data).digest("hex");
export const keys = (v, expected) => v !== null && typeof v === "object" && !Array.isArray(v) &&
  Object.keys(v).length === expected.length && expected.every((k) => Object.hasOwn(v, k));
export const digestOK = (x) => typeof x === "string" && SHA256.test(x);
const filename = /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}$/u;
const device = /^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/iu;
export function localName(x) {
  return typeof x === "string" && filename.test(x) && !device.test(x) && !x.endsWith(".");
}

const secretPat = [
  /@|(?:https?|mailto):|www\./iu,
  /\b[0-9](?:[() +.\p{Pd}:_]*[0-9]){5,}\b/u,
  /\b(?:ssn|social security|account(?:\s*(?:number|no\.?|#))|passcode|password|otp|routing number)\b\s*[:#-]/iu,
  /\b[0-9]{1,5}\s+[\p{L}][\p{L} .]{1,45}\s+(?:street|st|avenue|ave|road|rd|lane|ln|boulevard|blvd|drive|dr|court|ct|way)\b/iu,
  /\b(?:apartment|apt|suite|unit|floor)\s*[#:]?\s*[0-9][0-9a-z]*\b/iu,
  /(?:^|\s)#[\p{L}\p{N}_]/u,
];
const measure = (str, platform) => platform === "x" ? [...str].reduce((sum, c) => sum + (c.codePointAt(0) < 128 ? 1 : 2), 0) : [...str].length;

function safeText(value, limit) {
  if (typeof value !== "string") hold("TEXT_FORMAT");
  if (!value.isWellFormed()) hold("TEXT_FORMAT");
  const text = value.normalize("NFKC").trim();
  if (text.length < 1 || measure(text, "") > limit || /[\p{Cc}\p{Cf}<>\[\]\u0060]/u.test(text)) hold("TEXT_FORMAT");
  if (secretPat.some((pattern) => pattern.test(text))) hold("PRIVATE_TEXT_HELD");
  return text;
}
function day(value) {
  if (value === null) return null;
  if (typeof value !== "string" || !/^20[0-9]{2}-[0-9]{2}-[0-9]{2}$/u.test(value)) hold("FACT_DATE");
  const t = Date.parse(value + "T00:00:00Z");
  if (!Number.isFinite(t) || new Date(t).toISOString().slice(0, 10) !== value) hold("FACT_DATE");
  return value;
}
function noSpecialMarkdown(text) {
  return text.replaceAll(/([\\_*~|])/gu, "\\$1");
}
function idsFor(x, known) {
  if (!Array.isArray(x) || x.length > 5 || x.some((id) => typeof id !== "string" || !known.has(id)) ||
      new Set(x).size !== x.length) hold("EVIDENCE_REFERENCE");
  return x;
}

export function compose(request) {
  if (!keys(request, ["schema", "platform", "title", "organization", "facts", "remedy", "evidence"]) ||
      request.schema !== "complaint_draft_request.v2" || typeof request.platform !== "string" ||
      !Object.hasOwn(PLATFORM, request.platform) || !Array.isArray(request.facts) || request.facts.length < 1 ||
      request.facts.length > 16 || !Array.isArray(request.evidence)) hold("REQUEST_SCHEMA");
  const p = request.platform, cfg = PLATFORM[p];
  if (request.evidence.length > cfg.cards) hold("EVIDENCE_COUNT_LIMIT");
  const title = safeText(request.title, cfg.title), org = safeText(request.organization, 80);
  const remedy = safeText(request.remedy, 260), map = new Map();
  for (const e of request.evidence) {
    if (!keys(e, ["id", "originalFile", "redactedFile", "reviewFile", "originalSha256", "redactedSha256", "expectedPlanSha256"]) ||
        typeof e.id !== "string" || !EID.test(e.id) || map.has(e.id) ||
        !localName(e.originalFile) || !localName(e.reviewFile) ||
        e.redactedFile !== "Evidence_" + e.id + ".png" || !digestOK(e.originalSha256) ||
        !digestOK(e.redactedSha256) || !digestOK(e.expectedPlanSha256) ||
        e.originalSha256 === e.redactedSha256) hold("EVIDENCE_SCHEMA");
    map.set(e.id, e);
  }
  const facts = request.facts.map((x, index) => {
    if (!keys(x, ["status", "text", "date", "evidenceIds"]) || typeof x.status !== "string" || !Object.hasOwn(MARK, x.status)) hold("FACT_SCHEMA");
    const ids = idsFor(x.evidenceIds, map);
    if (x.status === "verified" && ids.length === 0) hold("VERIFIED_REQUIRES_EVIDENCE");
    return { status: x.status, text: safeText(x.text, 600), date: day(x.date), ids, index };
  });
  const cited = new Set(facts.flatMap((x) => x.ids));
  if ([...map.keys()].some((id) => !cited.has(id))) hold("EVIDENCE_NOT_REFERENCED");
  const chronological = facts.sort((a, b) => (a.date ?? "9999") < (b.date ?? "9999") ? -1 : (a.date ?? "9999") > (b.date ?? "9999") ? 1 : a.index - b.index);
  const safe = p === "reddit" ? noSpecialMarkdown : (field) => field;
  const render = chronological.map((x) => {
    const status = cfg.compact ? { verified: "Records", claimed: "My account", estimated: "Estimate" }[x.status] : MARK[x.status];
    const time = x.date ? x.date + " " : "";
    const evidence = x.ids.length ? " (evidence " + x.ids.join(", ") + ")" : "";
    return time + status + ": " + safe(x.text) + evidence;
  });
  const body = cfg.compact
    ? [safe(org) + ":", ...render, "Request: " + safe(remedy)].join("\n") + "\n"
    : [safe(title), "", "Company: " + safe(org), "", ...render, "", "Requested resolution: " + safe(remedy)].join("\n") + "\n";
  if (measure(body, p) > cfg.body) hold("DRAFT_LENGTH_LIMIT");
  return { schema: "complaint_preview.v2", policy_id: POLICY, platform: p, title: cfg.compact ? null : title,
    draft: body, draft_sha256: sha(body), evidence_ids: [...map.keys()],
    evidence_binding_sha256: sha(JSON.stringify([...map.values()].map(
      ({ id, originalSha256, redactedSha256, expectedPlanSha256 }) => [id, originalSha256, redactedSha256, expectedPlanSha256],
    ))),
    editor_units: measure(body, p), editor_budget: cfg.body, output_ext: cfg.ext };
}

const ownerChecks = [
  "owner_full_resolution_verified", "original_ocr_reviewed", "output_ocr_reviewed",
  "enhanced_rotated_ocr_reviewed", "meaning_preserved_verified", "metadata_stripped_verified", "identifiers_and_body_checked",
];

// These checks only compare local declarations. The owner label is never an authenticated identity.
export function checkTextAttestation(review, preview) {
  if (!keys(review, ["schema", "policy_id", "platform", "draft_sha256", "evidence_binding_sha256", "reviewer_role", "status",
      "owner_full_text_verified", "identifiers_and_evidence_checked"]) ||
      review.schema !== "complaint_text_review.v2" || review.policy_id !== POLICY ||
      review.platform !== preview.platform || review.draft_sha256 !== preview.draft_sha256 ||
      review.evidence_binding_sha256 !== preview.evidence_binding_sha256 ||
      review.reviewer_role !== "owner" || review.status !== "operator_review_attested" ||
      review.owner_full_text_verified !== true || review.identifiers_and_evidence_checked !== true) hold("TEXT_REVIEW_HELD");
}

export function checkEvidenceAttestation(review, entry, original, redacted) {
  if (review === null || typeof review !== "object" || Array.isArray(review) ||
      review.schema !== "evidence_redaction_receipt.v1" || review.policy_id !== EVIDENCE_POLICY ||
      review.reviewer_role !== "owner" || review.status !== "operator_review_attested" ||
      !ownerChecks.every((key) => Object.hasOwn(review, key) && review[key] === true)) hold("EVIDENCE_REVIEW_HELD");
  if (review.evidence_id !== entry.id || review.public_file_name !== entry.redactedFile ||
      !digestOK(review.original_sha256) || !digestOK(review.redacted_sha256) ||
      review.original_sha256 !== entry.originalSha256 || original !== entry.originalSha256 ||
      review.redacted_sha256 !== entry.redactedSha256 || redacted !== entry.redactedSha256 || original === redacted) hold("EVIDENCE_DIGEST_HELD");
  if (!digestOK(review.plan_sha256) || review.plan_sha256 !== entry.expectedPlanSha256) hold("EVIDENCE_PLAN_HELD");
}

// Commitment only. A digest is not a signature or evidence of owner authorization.
export function releaseReviewBinding(preview, evidence) {
  return sha(JSON.stringify(["consumer_complaint_release_review.v2", POLICY, preview.platform,
    preview.draft_sha256, preview.evidence_binding_sha256,
    evidence.map(({ id, original_sha256, sha256, plan_sha256 }) => [id, original_sha256, sha256, plan_sha256]),
  ]));
}
