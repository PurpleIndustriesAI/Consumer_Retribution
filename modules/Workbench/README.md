# Consumer Retribution Workbench

A private, local draft and evidence review tool for Reddit, Instagram, X, Threads, and Facebook. It turns the user's own facts, dates and requested remedy into one platform draft. It never publishes or contacts a platform.

## Contents

1. [Start a private draft](#start-a-private-draft)
2. [Stage evidence for private review](#stage-evidence-for-private-review)
3. [Platform formats](#platform-formats)
4. [Limits and anti features](#limits-and-anti-features)
5. [Verification and navigation](#verification-and-navigation)

## Start a private draft

Use Node.js 22.13 or newer from an approved local installation. No packages or account are required. Make an existing private case directory and copy [the synthetic intake example](examples/Example_Request.json) into it as Request.json. The example contains no real complaint, provider, person or evidence.

```text
node Run.mjs --mode preview --case-root "<private case folder>" --request Request.json
```

Keep the output JSON private. If desired, save it with an ordinary shell redirection to a file in the private case folder. Open [the offline viewer](ui/Review.html) to read the draft, evidence IDs and digests. The viewer accepts current local preview JSON only and recomputes SHA256 over the exact UTF8 text before displaying it. A mismatch or unavailable Web Crypto holds the preview. The viewer does not authenticate the preview source, evidence or owner identity.

Use the three labels honestly. **Verified in my records** requires a user asserted fact and a referenced evidence ID. **My account** preserves first hand observations or reports without independently certifying them. **My estimate** keeps estimates and uncertainty visible. A date is optional. The software sorts supplied dates rather than inventing dates, facts, legal conclusions or prices. Choose one platform per request. Tight budgets hold; shorten user supplied wording without erasing uncertainty.

## Stage evidence for private review

Keep the case, originals, redacted candidate and stage output roots separate and private. Use private local storage rather than synchronized folders or network shares. On POSIX use owner only roots. On Windows verify owner ACLs and local drive identity yourself; native Windows and macOS behavior is a separate acceptance step.

Stage records need the current local text attestation from the exact private preview. The receipt binds normalized UTF8 draft and evidence IDs with original, candidate and redaction plan digests. Make the declaration only after full text review and checking the references. See the [receipt guide](docs/Receipts.md). A role string and boolean fields are operator declarations; software cannot authenticate them.

For evidence, use the separate reviewed redaction workflow. Review the original and final OCR, enhanced rotated OCR, original meaning, metadata, identifiers and full resolution visible body. The request independently pins the expected original file, exact candidate PNG and redaction plan digest. The Workbench compares exact locally read file hashes, the external receipt and the supplied pins. It checks a narrow opaque RGB PNG structure. The comparison does not establish that the plan is correct or rerun redaction, and cannot judge whether a mask covers a letter.

```text
node Run.mjs --mode stage --case-root "<private case folder>" --request Request.json --text-review Text_Review.json --originals "<private originals>" --candidates "<redacted candidates>" --output "<private stage folder>"
```

For a text only draft, omit the originals and candidates flags. A successful private stage contains the draft, exact neutral candidate PNGs, Private_Stage_Manifest.json and Complete.json. A directory without the final marker is incomplete; existing stage directories are never overwritten. Original bytes, OCR and full input receipt bodies never enter the stage. The private manifest contains sensitive evidence fingerprints; keep the entire stage private.

**Public export is held.** A complete stage proves only that the local worker finished writing a private review set. This version has no trusted owner approval route. Both legacy export and public export CLI modes hold before reading or writing. Any future release path must authenticate owner approval of the exact platform, draft and evidence binding in a separately supported trusted channel, then reverify the current bytes. The binding digest is not a signature.

## Platform formats

The budgets below are conservative Workbench defaults, not current platform guarantees. Review the specific composer and community rules before deciding where to share. The output never inserts handles, links, hashtags, affiliations, or geotags.

| Platform | Draft | House limits |
|---|---|---|
| Reddit | Markdown heading and body suitable for manual review | 100 title units, 1800 body units, up to 3 cards |
| Instagram | Plain caption for optional separately reviewed cards | 800 caption units, up to 3 cards |
| X | Short plain draft with compact provenance labels | 240 conservative weighted units, one card |
| Threads | Short plain draft with compact provenance labels | 450 units, up to 2 cards |
| Facebook | Plain narrative and explicit remedy | 1200 units, one card |

Related source guidance: [Reddit community settings](https://support.reddithelp.com/hc/en-us/articles/15484546290068-Community-settings/), [X counting characters](https://docs.x.com/fundamentals/counting-characters), [Threads text sharing](https://about.fb.com/news/2023/07/introducing-threads-new-app-text-sharing/). Actual composer eligibility, visibility and community rules are outside the app.

## Limits and anti features

No publishing, logins, communications connector, account discovery, automation schedule, scraping, mass engagement, or personal targeting. No photo redaction, independently verified clearance or fake visual proof. No real user material is bundled. The public text guard catches obvious identifiers and URLs; it is not a complete privacy classifier. The owner is responsible for meaning, factual basis and full visual review. An account number is private by default, including partial account suffixes. Nothing proposes a legal conclusion.

The local prototype does not attest to who authored a JSON record. Its local attestation checks only compare declared values and exact bytes. Do not interpret any local record as authenticated clearance. V1 preview and attestation contracts must be rebuilt locally for V2; no prior public status is transferable. No managed installation, production rollout, or public repository is part of this package.

## Verification and navigation

Run `node --test tests/*.test.mjs`. See [categorized contents](docs/INDEX.html), the [LLM wiki](docs/LLM_Wiki.md), [mind map](docs/Mind_Map.canvas), [regression notes](docs/Regression_Log.md), [Qwen4 guide](docs/Qwen4_35B.md), and [manual drafting skill](skills/Consumer_Complaint_Draft/SKILL.md).

Authoring model: Astra 6.2.
