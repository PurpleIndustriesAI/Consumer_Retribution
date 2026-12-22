// Model provenance: Astra 6.2. Offline tests of the reviewed preview's own script.
import assert from "node:assert/strict";
import { createHash, webcrypto } from "node:crypto";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";
import { test } from "node:test";
const source = new URL("../ui/Review.html", import.meta.url);
const hash = (s, format = "base64") => createHash("sha256").update(s, "utf8").digest(format);

test("private preview page hashes its exact script and style and accepts no remote routes", async () => {
  const html = await readFile(source, "utf8");
  const [, script] = html.match(/<script>([\s\S]*?)<\/script>/u);
  const [, css] = html.match(/<style>([\s\S]*?)<\/style>/u);
  assert.ok(html.includes("script-src 'sha256-" + hash(script) + "'"));
  assert.ok(html.includes("style-src 'sha256-" + hash(css) + "'"));
  assert.match(html, /default-src 'none'/u);
  assert.match(html, /form-action 'none'/u);
  assert.doesNotMatch(script, /(?:fetch\(|XMLHttpRequest|WebSocket|navigator\.sendBeacon|innerHTML)/u);
  assert.doesNotMatch(html, /<script\s+src|<iframe|loading="lazy"|<button/iu);
});
async function harness(crypto) {
  const html = await readFile(source, "utf8");
  const script = html.match(/<script>([\s\S]*?)<\/script>/u)[1];
  const ids = new Map();
  let handle;
  for (const k of ["picked", "status", "draft", "platform", "budget", "evidence", "digest", "binding"]) {
    const node = { textContent: "" };
    Object.defineProperty(node, "innerHTML", { set() { assert.fail("HTML parsing is prohibited"); } });
    ids.set(k, node);
  }
  const picker = ids.get("picked");
  picker.addEventListener = (name, cb) => { assert.equal(name, "change"); handle = cb; };
  runInNewContext(script, { document: { getElementById: (k) => ids.get(k) }, crypto, TextEncoder });
  return {
    read: k => ids.get(k).textContent,
    select(content) { picker.files = [{ size: 512, text: async () => JSON.stringify(content) }]; return handle(); },
  };
}
const draft = "<img src=bad> Reviewed literal draft with café and 🐙\n";
const preview = (wording = draft) => ({ schema: "complaint_preview.v2", policy_id: "consumer_complaint_private_stage_v2",
  platform: "reddit", draft: wording, draft_sha256: hash(wording, "hex"), evidence_binding_sha256: "1".repeat(64),
  evidence_ids: ["E1"], editor_units: 55, editor_budget: 1800 });
const empty = "No private draft selected.";

test("preview rehashes exact UTF8, uses literal text and cannot grant owner approval", async () => {
  const ui = await harness(webcrypto);
  await ui.select(preview());
  assert.equal(ui.read("draft"), draft);
  assert.equal(ui.read("evidence"), "E1");
  assert.equal(ui.read("digest"), hash(draft, "hex"));
  assert.match(ui.read("status"), /owner identity remain unauthenticated/u);
  await ui.select({ ...preview(), platform: "unknown" });
  assert.equal(ui.read("draft"), empty);
  assert.match(ui.read("status"), /not a valid private Workbench preview/u);
});

test("changed draft and unrelated all zero digest never render the selected text", async () => {
  const ui = await harness(webcrypto);
  for (const p of [{ ...preview(), draft: "Changed after digest creation." }, { ...preview(), draft_sha256: "0".repeat(64) }]) {
    await ui.select(p);
    assert.equal(ui.read("draft"), empty);
    assert.equal(ui.read("digest"), "Unavailable");
    assert.match(ui.read("status"), /Text digest mismatch/u);
  }
});

test("unavailable or rejected crypto keeps preview held", async () => {
  for (const crypto of [undefined, { subtle: { async digest() { throw new Error("fixture"); } } }]) {
    const ui = await harness(crypto);
    await ui.select(preview());
    assert.equal(ui.read("draft"), empty);
    assert.match(ui.read("status"), /integrity check is unavailable/u);
  }
});

test("late digest cannot overwrite a newly selected valid preview", async () => {
  let finish, entered;
  const ready = new Promise(r => { entered = r; });
  const crypto = { subtle: { async digest(alg, bytes) {
    if (new TextDecoder().decode(bytes) === draft) {
      entered();
      await new Promise(r => { finish = r; });
    }
    return webcrypto.subtle.digest(alg, bytes);
  } } };
  const ui = await harness(crypto);
  const stale = ui.select(preview());
  await ready;
  assert.equal(ui.read("draft"), empty);
  const second = "Second draft has its own digest.\n";
  await ui.select(preview(second));
  finish(); await stale;
  assert.equal(ui.read("draft"), second);
  assert.equal(ui.read("digest"), hash(second, "hex"));
});
