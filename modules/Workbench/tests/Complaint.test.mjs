// Model provenance: Astra 6.2. All cases and owner attestations are synthetic test fixtures.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdir, mkdtemp, readFile, readdir, realpath, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { crc32, deflateSync } from "node:zlib";
import { compose, POLICY, sha } from "../src/Draft.mjs";
import { stageLocal, previewLocal } from "../src/Local_Export.mjs";

const cli = fileURLToPath(new URL("../Run.mjs", import.meta.url));
const err = (code) => (x) => x.code === code;
const encode = (x) => JSON.stringify(x) + "\n";
const id = "E1";
const publicName = "Evidence_E1.png";
const reviewName = "Privacy_E1.json";
const reqName = "Request.json";
const textName = "Text_Review.json";
function chunk(type, data) {
  const name = Buffer.from(type, "ascii"), raw = Buffer.concat([name, data]), length = Buffer.alloc(4), crc = Buffer.alloc(4);
  length.writeUInt32BE(data.length); crc.writeUInt32BE(crc32(raw));
  return Buffer.concat([length, raw, crc]);
}
function png(color, metadata = false, tail = false, rgba = false) {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(1, 0); header.writeUInt32BE(1, 4); header[8] = 8; header[9] = rgba ? 6 : 2;
  const stream = deflateSync(Buffer.from([0, ...color]));
  return Buffer.concat([Buffer.from("89504e470d0a1a0a", "hex"), chunk("IHDR", header),
    ...(metadata ? [chunk("tEXt", Buffer.from("Comment\0synthetic metadata"))] : []),
    chunk("IDAT", tail ? Buffer.concat([stream, Buffer.from("after")]) : stream), chunk("IEND", Buffer.alloc(0))]);
}
const source = png([30, 60, 90]);
const candidate = png([0, 0, 0]);
const plan = sha("synthetic neutral redaction plan");
const flags = ["owner_full_resolution_verified", "original_ocr_reviewed", "output_ocr_reviewed",
  "enhanced_rotated_ocr_reviewed", "meaning_preserved_verified", "metadata_stripped_verified", "identifiers_and_body_checked"];
const receiptFor = (original, redacted, change = {}) => ({
  schema: "evidence_redaction_receipt.v1", policy_id: "opaque_defaults_v1", evidence_id: id,
  original_sha256: sha(original), redacted_sha256: sha(redacted), plan_sha256: plan, public_file_name: publicName,
  reviewer_role: "owner", status: "operator_review_attested", ...Object.fromEntries(flags.map((x) => [x, true])), ...change,
});
function intake(platform = "reddit") {
  return { schema: "complaint_draft_request.v2", platform, title: "Help with a service refund", organization: "Example Service",
    facts: [
      { status: "claimed", text: "I reported an outage.", date: "2026-01-03", evidenceIds: [] },
      { status: "verified", text: "My receipt shows a charge.", date: "2026-01-02", evidenceIds: [id] },
      { status: "estimated", text: "About one day offline.", date: null, evidenceIds: [] },
    ], remedy: "Please review a full refund.", evidence: [
      { id, originalFile: "Private_Original.png", redactedFile: publicName, reviewFile: reviewName, originalSha256: sha(source), redactedSha256: sha(candidate), expectedPlanSha256: plan },
    ] };
}
const textProof = (preview, edits = {}) => ({
  schema: "complaint_text_review.v2", policy_id: POLICY, platform: preview.platform, draft_sha256: preview.draft_sha256,
  evidence_binding_sha256: preview.evidence_binding_sha256, reviewer_role: "owner", status: "operator_review_attested",
  owner_full_text_verified: true, identifiers_and_evidence_checked: true, ...edits,
});
async function fixture(t, { request = intake(), redacted = candidate, changes = {} } = {}) {
  request.evidence[0].redactedSha256 = sha(redacted);
  const base = await realpath(await mkdtemp(join(tmpdir(), "complaint-local-fixture-")));
  t.after(() => rm(base, { force: true, recursive: true }));
  const [caseRoot, originalRoot, redactedRoot, outputRoot] = ["Case", "Originals", "Candidates", "Out"].map((x) => join(base, x));
  for (const path of [caseRoot, originalRoot, redactedRoot, outputRoot]) await mkdir(path, { mode: 0o700 });
  const store = (name, value) => writeFile(join(caseRoot, name), encode(value), { mode: 0o600 });
  await store(reqName, request);
  await store(textName, textProof(compose(request)));
  await writeFile(join(originalRoot, request.evidence[0].originalFile), source, { mode: 0o600 });
  await writeFile(join(redactedRoot, publicName), redacted, { mode: 0o600 });
  await store(reviewName, receiptFor(source, redacted, changes));
  return { caseRoot, originalRoot, redactedRoot, outputRoot, requestFile: reqName, textReviewFile: textName, store };
}

test("all five local renderers preserve facts, ordering, remedy and evidence label", () => {
  for (const p of ["reddit", "instagram", "x", "threads", "facebook"]) {
    const a = compose(intake(p)), b = compose(intake(p));
    assert.deepEqual(a, b);
    assert.equal(a.platform, p);
    assert.ok(a.draft.indexOf("2026-01-02") < a.draft.indexOf("2026-01-03"));
    assert.match(a.draft, /(?:Verified in my records|Records): My receipt shows a charge/u);
    assert.match(a.draft, /My account: I reported an outage/u);
    assert.match(a.draft, /(?:My estimate|Estimate): About one day offline/u);
    assert.match(a.draft, /evidence E1/u);
    assert.match(a.draft, /Please review a full refund/u);
    assert.equal(a.draft_sha256, sha(a.draft));
  }
});

test("unverified facts cannot be silently upgraded and short limits hold instead of truncating", () => {
  const bad = intake(); bad.facts[1].evidenceIds = [];
  assert.throws(() => compose(bad), err("VERIFIED_REQUIRES_EVIDENCE"));
  const invalid = intake(); invalid.facts[0].status = "probably";
  assert.throws(() => compose(invalid), err("FACT_SCHEMA"));
  const long = intake("x"); long.facts[0].text = "Failure reported repeatedly. ".repeat(15);
  assert.throws(() => compose(long), err("DRAFT_LENGTH_LIMIT"));
});

test("public prose blocks obvious private identifiers, URLs and mentions", () => {
  for (const input of ["demo@example.invalid", "account number: 9087 6543", "１２３４５６７８",
    "call 555.123.4567", "55 Oak Road", "apartment 42B", "mention @example", "https://example.invalid", "#TagPeople"]) {
    const bad = intake(); bad.facts[0].text = input;
    assert.throws(() => compose(bad), err("PRIVATE_TEXT_HELD"));
  }
});

test("preview is private JSON, does not read evidence or write an output", async (t) => {
  const f = await fixture(t);
  await rm(join(f.originalRoot, "Private_Original.png"));
  const p = await previewLocal(f);
  assert.equal(p.policy_id, POLICY);
  assert.equal(p.evidence_ids[0], id);
  assert.deepEqual(await readdir(f.outputRoot), []);
});

test("private staging checks exact local declarations and rejects changed text", async (t) => {
  const f = await fixture(t);
  await rm(join(f.caseRoot, textName));
  await assert.rejects(stageLocal(f), err("TEXT_REVIEW_MISSING"));
  const request = intake(), preview = compose(request);
  await f.store(textName, textProof(preview, { owner_full_text_verified: false }));
  await assert.rejects(stageLocal(f), err("TEXT_REVIEW_HELD"));
  await f.store(textName, textProof(preview));
  request.facts[0].text = "I later reported another outage.";
  await f.store(reqName, request);
  await assert.rejects(stageLocal(f), err("TEXT_REVIEW_HELD"));
  assert.deepEqual(await readdir(f.outputRoot), []);
});

test("replacing any evidence digest behind the same ID invalidates historical text attestation", async (t) => {
  const f = await fixture(t), request = intake();
  const old = compose(request);
  for (const pin of ["originalSha256", "redactedSha256", "expectedPlanSha256"]) {
    const revised = structuredClone(request);
    revised.evidence[0][pin] = "7".repeat(64);
    const rec = compose(revised);
    assert.equal(rec.draft_sha256, old.draft_sha256);
    assert.notEqual(rec.evidence_binding_sha256, old.evidence_binding_sha256);
    await f.store(reqName, revised);
    await assert.rejects(stageLocal(f), err("TEXT_REVIEW_HELD"));
  }
  assert.deepEqual(await readdir(f.outputRoot), []);
});

test("missing, altered or unverified evidence holds before a private stage is written", async (t) => {
  const f = await fixture(t);
  await rm(join(f.caseRoot, reviewName));
  await assert.rejects(stageLocal(f), err("EVIDENCE_REVIEW_MISSING"));
  await f.store(reviewName, receiptFor(source, candidate, { status: "rendered_unreviewed" }));
  await assert.rejects(stageLocal(f), err("EVIDENCE_REVIEW_HELD"));
  await f.store(reviewName, receiptFor(source, candidate, { policy_id: "wrong_policy" }));
  await assert.rejects(stageLocal(f), err("EVIDENCE_REVIEW_HELD"));
  await f.store(reviewName, receiptFor(source, candidate, { enhanced_rotated_ocr_reviewed: false }));
  await assert.rejects(stageLocal(f), err("EVIDENCE_REVIEW_HELD"));
  await f.store(reviewName, receiptFor(source, candidate));
  await rm(join(f.redactedRoot, publicName));
  await assert.rejects(stageLocal(f), err("EVIDENCE_REDACTED_MISSING"));
  await writeFile(join(f.redactedRoot, publicName), png([1, 1, 1]), { mode: 0o600 });
  await assert.rejects(stageLocal(f), err("EVIDENCE_DIGEST_HELD"));
  assert.deepEqual(await readdir(f.outputRoot), []);
});

test("expected plan pin is required and local evidence receipt must match it", async (t) => {
  const missing = intake(); delete missing.evidence[0].expectedPlanSha256;
  assert.throws(() => compose(missing), err("EVIDENCE_SCHEMA"));
  const f = await fixture(t);
  const receipt = receiptFor(source, candidate);
  delete receipt.plan_sha256;
  await f.store(reviewName, receipt);
  await assert.rejects(stageLocal(f), err("EVIDENCE_PLAN_HELD"));
  await f.store(reviewName, receiptFor(source, candidate, { plan_sha256: "0".repeat(64) }));
  await assert.rejects(stageLocal(f), err("EVIDENCE_PLAN_HELD"));
  assert.deepEqual(await readdir(f.outputRoot), []);
});

test("ordinary reviewed bytes with extra metadata or compressed trailing data are refused", async (t) => {
  for (const b of [png([0, 0, 0], true), png([0, 0, 0], false, true), png([0, 0, 0, 0], false, false, true)]) {
    const f = await fixture(t, { redacted: b });
    await assert.rejects(stageLocal(f), err("PUBLIC_IMAGE_HELD"));
    assert.deepEqual(await readdir(f.outputRoot), []);
  }
});

test("private stage contains exact draft and PNG and cannot imply authenticated clearance", async (t) => {
  const f = await fixture(t);
  await assert.rejects(stageLocal({ ...f, outputRoot: f.caseRoot }), err("ROOTS_OVERLAP"));
  const result = await stageLocal(f), folder = join(f.outputRoot, result.folder);
  assert.equal(result.status, "PRIVATE_STAGE_COMPLETE");
  assert.equal(result.visibility, "PRIVATE_REVIEW_ONLY");
  assert.equal(result.local_attestation_status, "UNVERIFIED_LOCAL_ATTESTATIONS");
  assert.equal(result.release_status, "HELD_AUTHENTICATED_OWNER_APPROVAL_REQUIRED");
  assert.match(result.folder, /^Private_Stage_/u);
  assert.deepEqual((await readdir(folder)).sort(), ["Complete.json", "Private_Draft.md", publicName, "Private_Stage_Manifest.json"].sort());
  assert.deepEqual(await readFile(join(folder, publicName)), candidate);
  assert.equal(sha(await readFile(join(folder, "Private_Draft.md"))), result.draft_sha256);
  const manifest = await readFile(join(folder, "Private_Stage_Manifest.json"), "utf8");
  const m = JSON.parse(manifest);
  assert.equal(m.release_status, result.release_status);
  assert.deepEqual(m.evidence, [{ id, file: publicName, original_sha256: sha(source), sha256: sha(candidate), plan_sha256: plan }]);
  assert.ok(!manifest.includes("Private_Original") && !manifest.includes("reviewer_role"));
  assert.equal(m.release_binding_sha256, result.release_binding_sha256);
  assert.equal(m.release_binding_sha256, sha(JSON.stringify(["consumer_complaint_release_review.v2", POLICY,
    "reddit", m.draft_sha256, m.evidence_binding_sha256, [[id, sha(source), sha(candidate), plan]]])));
  const checkpoint = JSON.parse(await readFile(join(folder, "Complete.json"), "utf8"));
  assert.equal(checkpoint.manifest_sha256, sha(manifest));
  assert.equal(checkpoint.release_status, result.release_status);
  await assert.rejects(stageLocal(f), err("EXPORT_EXISTS"));
});

test("actual CLI supports private preview and staging and holds public export", async (t) => {
  const f = await fixture(t);
  const base = ["--case-root", f.caseRoot, "--request", reqName];
  const privateView = spawnSync(process.execPath, [cli, "--mode", "preview", ...base], { encoding: "utf8" });
  assert.equal(privateView.status, 0);
  assert.equal(JSON.parse(privateView.stdout).schema, "complaint_preview.v2");
  const noReview = spawnSync(process.execPath, [cli, "--mode", "stage", ...base, "--output", f.outputRoot], { encoding: "utf8" });
  assert.equal(noReview.status, 3);
  assert.deepEqual(JSON.parse(noReview.stdout), { status: "HELD", code: "TEXT_REVIEW_MISSING" });
  assert.deepEqual(await readdir(f.outputRoot), []);
  const staged = spawnSync(process.execPath, [cli, "--mode", "stage", ...base, "--output", f.outputRoot,
    "--text-review", textName, "--originals", f.originalRoot, "--candidates", f.redactedRoot], { encoding: "utf8" });
  assert.equal(staged.status, 0);
  const stagedResult = JSON.parse(staged.stdout);
  assert.equal(stagedResult.status, "PRIVATE_STAGE_COMPLETE");
  assert.equal(stagedResult.release_status, "HELD_AUTHENTICATED_OWNER_APPROVAL_REQUIRED");
  assert.deepEqual(await readFile(join(f.outputRoot, stagedResult.folder, publicName)), candidate);
  const rootsBefore = await readdir(f.outputRoot);
  for (const mode of ["export", "public-export"]) {
    const refused = spawnSync(process.execPath, [cli, "--mode", mode, ...base, "--output", f.outputRoot,
      "--text-review", textName, "--originals", f.originalRoot, "--candidates", f.redactedRoot], { encoding: "utf8" });
    assert.equal(refused.status, 3);
    assert.deepEqual(JSON.parse(refused.stdout), { status: "HELD", code: "AUTHENTICATED_OWNER_APPROVAL_REQUIRED" });
    // Identical hold before input path resolution or filesystem I/O.
    const missing = spawnSync(process.execPath, [cli, "--mode", mode], { encoding: "utf8" });
    assert.equal(missing.stdout, refused.stdout);
  }
  assert.deepEqual(await readdir(f.outputRoot), rootsBefore);
});

test("old review JSON and caller added authority fields cannot authorize staging or release", async (t) => {
  const f = await fixture(t), p = compose(intake());
  await f.store(textName, textProof(p, { schema: "complaint_text_review.v1" }));
  await assert.rejects(stageLocal(f), err("TEXT_REVIEW_HELD"));
  await f.store(textName, textProof(p, { authenticated_owner: true }));
  await assert.rejects(stageLocal(f), err("TEXT_REVIEW_HELD"));
  assert.deepEqual(await readdir(f.outputRoot), []);
});
