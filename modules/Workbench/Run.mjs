// Model provenance: Astra 6.2. Explicit local preview and private stage. Public export remains held.
import { resolve } from "node:path";
import { parseArgs } from "node:util";
import { Hold } from "./src/Draft.mjs";
import { stageLocal, previewLocal } from "./src/Local_Export.mjs";

try {
  const { values: v } = parseArgs({ options: {
    help: { type: "boolean" }, mode: { type: "string" }, "case-root": { type: "string" },
    request: { type: "string" }, "text-review": { type: "string" }, originals: { type: "string" },
    candidates: { type: "string" }, output: { type: "string" },
  } });
  if (v.help) console.log("node Run.mjs --mode preview|stage --case-root <private folder> --request <JSON>" +
    " [--text-review <private JSON> --originals <private folder> --candidates <redacted folder> --output <owner private folder>]. Public export is held pending separate authenticated owner approval.");
  else {
    // No existing supported signer or trusted ingress in the local runtime. Stop before any file read or write.
    if (v.mode === "export" || v.mode === "public-export") throw new Hold("AUTHENTICATED_OWNER_APPROVAL_REQUIRED");
    if (!["preview", "stage"].includes(v.mode) || !v["case-root"] || !v.request || v.mode === "stage" && !v.output) throw new Hold("ARGS");
    const input = { caseRoot: resolve(v["case-root"]), requestFile: v.request };
    const report = v.mode === "preview" ? await previewLocal(input) :
      await stageLocal({ ...input, textReviewFile: v["text-review"], outputRoot: resolve(v.output),
        originalRoot: v.originals ? resolve(v.originals) : undefined, redactedRoot: v.candidates ? resolve(v.candidates) : undefined });
    console.log(JSON.stringify(report));
  }
} catch (error) {
  console.log(JSON.stringify({ status: "HELD", code: error instanceof Hold ? error.code : "LOCAL_IO_HELD" }));
  process.exitCode = 3;
}
