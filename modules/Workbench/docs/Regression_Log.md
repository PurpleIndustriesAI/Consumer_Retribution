# Regression notes

Authoring model: Astra 6.2.

* During initial synthetic checks the CLI resolved its source imports from the wrong directory. The paths were corrected to the package source folder, then the CLI preview, held export and actual local export were rerun.
* Draft fingerprints initially depended only on rendered text. Text receipt now also binds the private source evidence pins, so replacing E1 cannot reuse a text review for an older original. The regression compares both fingerprints.
* Opaque RGB is required to avoid invisible alpha data. Tests reject ancillary PNG metadata, extra compressed payloads and RGBA.
* Nothing here claims that a machine detected or corrected any private element in a real image. Full size human review remains required.
* A manual copy of the separate synthetic redaction SHA was incomplete. The exact full independently supplied SHA was used in the recheck. The PNG passed only the container rules; its real unreviewed receipt was held.


## V2 review corrections

* The V1 viewer accepted an arbitrary digest of the correct shape. V2 hashes the exact UTF8 display text using Web Crypto. A saved but changed draft, unrelated zero digest, missing crypto and late digest completion all have separate fixtures. A late result cannot restore stale text.
* V1 called its local package public although local receipts cannot authenticate a signer. V2 separates private completion and release hold, and refuses both public commands before any input or output file access. Tests stage local declarations to prove behavior, never to certify their author.
* A V1 receipt could match image bytes while reporting another plan. V2 cross checks the separately supplied expected plan pin with the external receipt. Text and private release commitments also cover original, candidate and plan pins; missing and wrong plan cases hold.
