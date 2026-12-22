// Model provenance: Astra 6.2. Only explicit local files and digest-bound review records.
import { constants } from "node:fs";
import { lstat, mkdir, open, realpath } from "node:fs/promises";
import { dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import { crc32, inflateSync } from "node:zlib";
import { checkEvidenceAttestation, checkTextAttestation, compose, hold, localName, POLICY, releaseReviewBinding, sha } from "./Draft.mjs";

const uid = process.getuid ? BigInt(process.getuid()) : null;
const noFollow = process.platform === "win32" ? 0 : constants.O_NOFOLLOW ?? 0;
const LIMITS = { request: 128 * 1024, review: 64 * 1024, image: 8 * 1024 ** 2, original: 24 * 1024 ** 2 };
const norm = (s) => process.platform === "win32" ? s.toLowerCase() : s;
const same = (a, b) => a.dev === b.dev && a.ino === b.ino && a.size === b.size && a.ctimeNs === b.ctimeNs && a.mtimeNs === b.mtimeNs;

async function directory(value) {
  if (typeof value !== "string" || !isAbsolute(value) || value.startsWith("\\\\") || value.startsWith("//")) hold("ROOT_SCOPE");
  const root = resolve(value), exact = await realpath(root), st = await lstat(root, { bigint: true });
  if (norm(root) !== norm(exact) || !st.isDirectory() ||
      uid !== null && (st.uid !== uid || (st.mode & 0o077n) !== 0n)) hold("ROOT_SCOPE");
  if (uid !== null) {
    let child = root, parent = dirname(root);
    while (parent !== child) {
      const info = await lstat(parent, { bigint: true });
      if (!info.isDirectory() || info.uid !== uid && info.uid !== 0n ||
          (info.mode & 0o022n) !== 0n && (info.mode & 0o1000n) === 0n) hold("ROOT_SCOPE");
      child = parent; parent = dirname(parent);
    }
  }
  return root;
}
function inside(a, b) {
  const diff = relative(a, b);
  return diff === "" || !isAbsolute(diff) && diff !== ".." && !diff.startsWith(".." + sep);
}
function disjoint(roots) {
  for (let i = 0; i < roots.length; i++) for (let j = i + 1; j < roots.length; j++) {
    if (inside(roots[i], roots[j]) || inside(roots[j], roots[i])) hold("ROOTS_OVERLAP");
  }
}
function regular(st) {
  if (!st.isFile() || st.nlink !== 1n || uid !== null &&
      (st.uid !== uid || (st.mode & 0o022n) !== 0n)) hold("FILE_SCOPE");
}
async function ordinary(root, name, limit, missing) {
  if (!localName(name)) hold("FILE_SCOPE");
  const path = join(root, name);
  try {
    const before = await lstat(path, { bigint: true });
    regular(before);
    if (before.size < 1n || before.size > BigInt(limit)) hold("FILE_BOUNDS");
    const fd = await open(path, constants.O_RDONLY | noFollow);
    try {
      const checked = await fd.stat({ bigint: true });
      regular(checked);
      if (!same(checked, before)) hold("FILE_CHANGED_DURING_READ");
      const data = Buffer.alloc(Number(before.size));
      let at = 0;
      while (at < data.length) {
        const { bytesRead } = await fd.read(data, at, data.length - at, at);
        if (bytesRead === 0) hold("FILE_CHANGED_DURING_READ");
        at += bytesRead;
      }
      const after = await fd.stat({ bigint: true });
      const stillNamed = await lstat(path, { bigint: true });
      regular(stillNamed);
      if (!same(after, before) || !same(stillNamed, before)) hold("FILE_CHANGED_DURING_READ");
      return data;
    } finally { await fd.close(); }
  } catch (error) {
    if (error.code === "ENOENT") hold(missing);
    throw error;
  }
}
async function readJson(root, name, limit, missing) {
  const bytes = await ordinary(root, name, limit, missing);
  try { return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)); }
  catch { hold("JSON_FORMAT"); }
}

const sig = Buffer.from("89504e470d0a1a0a", "hex");
const allowed = new Set(["IHDR", "IDAT", "IEND"]);
export function screenPng(bytes) {
  // Deliberately narrow structural container check. It cannot confirm visible privacy.
  if (!bytes.subarray(0, 8).equals(sig)) hold("PUBLIC_IMAGE_HELD");
  let i = 8, count = 0, dataCount = 0, ended = false, type, rows, stride;
  const compressed = [];
  const once = new Set();
  while (i < bytes.length && !ended) {
    if (++count > 4096 || i + 12 > bytes.length) hold("PUBLIC_IMAGE_HELD");
    const n = bytes.readUInt32BE(i), end = i + 12 + n;
    type = bytes.toString("ascii", i + 4, i + 8);
    if (end > bytes.length || !allowed.has(type) || count === 1 && type !== "IHDR" ||
        (type !== "IDAT" && once.has(type))) hold("PUBLIC_IMAGE_HELD");
    if (crc32(bytes.subarray(i + 4, end - 4)) !== bytes.readUInt32BE(end - 4)) hold("PUBLIC_IMAGE_HELD");
    if (type === "IHDR") {
      if (n !== 13 || count !== 1) hold("PUBLIC_IMAGE_HELD");
      const w = bytes.readUInt32BE(i + 8), h = bytes.readUInt32BE(i + 12);
      const bitDepth = bytes[i + 16], color = bytes[i + 17];
      if (w < 1 || h < 1 || w > 8192 || h > 8192 || w * h > 16000000 ||
          bitDepth !== 8 || color !== 2 || bytes[i + 18] || bytes[i + 19] || bytes[i + 20]) hold("PUBLIC_IMAGE_HELD");
      rows = h; stride = w * 3 + 1;
    }
    if (type === "IDAT") { dataCount += n; compressed.push(bytes.subarray(i + 8, end - 4)); }
    if (type === "IEND") { if (n !== 0 || dataCount < 1) hold("PUBLIC_IMAGE_HELD"); ended = true; }
    once.add(type); i = end;
  }
  if (!ended || i !== bytes.length || type !== "IEND") hold("PUBLIC_IMAGE_HELD");
  let scan;
  try { scan = inflateSync(Buffer.concat(compressed, dataCount), { info: true, maxOutputLength: rows * stride + 1 }); }
  catch { hold("PUBLIC_IMAGE_HELD"); }
  if (scan.engine.bytesWritten !== dataCount || scan.buffer.length !== rows * stride) hold("PUBLIC_IMAGE_HELD");
  for (let row = 0; row < rows; row++) if (scan.buffer[row * stride] > 4) hold("PUBLIC_IMAGE_HELD");
}

async function saveNew(root, name, content) {
  const fd = await open(join(root, name), constants.O_CREAT | constants.O_EXCL | constants.O_WRONLY | noFollow, 0o600);
  try { await fd.writeFile(content); await fd.sync(); }
  finally { await fd.close(); }
}
async function syncFolder(root) {
  if (process.platform === "win32") return;
  const fd = await open(root, constants.O_RDONLY | (constants.O_DIRECTORY ?? 0) | noFollow);
  try { await fd.sync(); } finally { await fd.close(); }
}

export async function previewLocal({ caseRoot, requestFile }) {
  const privateRoot = await directory(caseRoot);
  return compose(await readJson(privateRoot, requestFile, LIMITS.request, "REQUEST_MISSING"));
}

export async function stageLocal({ caseRoot, requestFile, textReviewFile, originalRoot, redactedRoot, outputRoot }) {
  const privateRoot = await directory(caseRoot), destination = await directory(outputRoot);
  disjoint([privateRoot, destination]);
  const req = await readJson(privateRoot, requestFile, LIMITS.request, "REQUEST_MISSING");
  const preview = compose(req);
  if (!textReviewFile) hold("TEXT_REVIEW_MISSING");
  const textProof = await readJson(privateRoot, textReviewFile, LIMITS.review, "TEXT_REVIEW_MISSING");
  checkTextAttestation(textProof, preview);
  const chosen = [];
  if (req.evidence.length) {
    if (!originalRoot || !redactedRoot) hold("EVIDENCE_ROOTS_REQUIRED");
    const source = await directory(originalRoot), candidates = await directory(redactedRoot);
    disjoint([privateRoot, destination, source, candidates]);
    for (const e of req.evidence) {
      const review = await readJson(privateRoot, e.reviewFile, LIMITS.review, "EVIDENCE_REVIEW_MISSING");
      const original = await ordinary(source, e.originalFile, LIMITS.original, "EVIDENCE_ORIGINAL_MISSING");
      const redacted = await ordinary(candidates, e.redactedFile, LIMITS.image, "EVIDENCE_REDACTED_MISSING");
      const digest = sha(redacted);
      const sourceDigest = sha(original);
      checkEvidenceAttestation(review, e, sourceDigest, digest);
      screenPng(redacted);
      chosen.push({ id: e.id, file: e.redactedFile, original_sha256: sourceDigest, sha256: digest,
        plan_sha256: e.expectedPlanSha256, content: redacted });
    }
  }
  // Only local declarations and file integrity have been checked. No owner identity or clearance is inferred.
  const binding = releaseReviewBinding(preview, chosen);
  // An exact duplicate never overwrites a prior directory. Completion is the final ordinary marker.
  const folder = "Private_Stage_" + preview.platform + "_" + binding.slice(0, 16);
  const current = join(destination, folder);
  try { await mkdir(current, { mode: 0o700 }); }
  catch (error) { if (error.code === "EEXIST") hold("EXPORT_EXISTS"); throw error; }
  await syncFolder(destination);
  const draft = "Private_Draft." + preview.output_ext;
  await saveNew(current, draft, preview.draft);
  const items = chosen.map(({ content: _content, ...item }) => item);
  for (const e of chosen) await saveNew(current, e.file, e.content);
  const manifest = { schema: "complaint_private_stage.v2", policy_id: POLICY, platform: preview.platform,
    visibility: "PRIVATE_REVIEW_ONLY", local_attestation_status: "UNVERIFIED_LOCAL_ATTESTATIONS",
    release_status: "HELD_AUTHENTICATED_OWNER_APPROVAL_REQUIRED",
    draft_file: draft, draft_sha256: preview.draft_sha256, evidence_binding_sha256: preview.evidence_binding_sha256,
    release_binding_sha256: binding, evidence: items };
  const packed = JSON.stringify(manifest, null, 2) + "\n";
  await saveNew(current, "Private_Stage_Manifest.json", packed);
  await syncFolder(current);
  await saveNew(current, "Complete.json", JSON.stringify({ status: "PRIVATE_STAGE_COMPLETE", release_status: manifest.release_status, manifest_sha256: sha(packed) }) + "\n");
  await syncFolder(current);
  return { status: "PRIVATE_STAGE_COMPLETE", visibility: manifest.visibility,
    local_attestation_status: manifest.local_attestation_status, release_status: manifest.release_status,
    platform: preview.platform, folder, draft_sha256: preview.draft_sha256,
    release_binding_sha256: binding, evidence_ids: chosen.map((x) => x.id) };
}
