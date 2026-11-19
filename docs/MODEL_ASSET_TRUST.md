# Model asset trust boundaries (v0.8.1)

The supported model is openai/whisper-large-v3 at revision
`06f233fe06e710322aca913c1bc4249a0d71fce1`. Checks run offline; only explicit approved preparation
downloads model assets. Existing local manifests/results are not rewritten by verification.

1. **Integrity:** `persianasr-model.json` records sizes/SHA-256. Comparing bytes to this file detects
   changes relative to that manifest. A forged bundle with its own matching manifest can pass this
   check; it does not establish an origin.
2. **Provenance:** model ID, revision and source in a bundle manifest are claims, not authenticated
   identity. Fixed Hub repo/revision during preparation is a separate provenance control.
3. **Trusted reference:** `backends/whisper-trusted-assets.json` is packaged with the code. On
   2026-10-22 the nine small processor/config files were retrieved over HTTPS from the exact pinned
   [official repository](https://huggingface.co/openai/whisper-large-v3/tree/06f233fe06e710322aca913c1bc4249a0d71fce1)
   and SHA-256 hashed. The weight hash/size were obtained independently from the pinned
   [Hub LFS metadata](https://huggingface.co/api/models/openai/whisper-large-v3/revision/06f233fe06e710322aca913c1bc4249a0d71fce1?blobs=true).
   No new weight download was used. These digests matched the existing local assets. This anchor
   assumes the official Hub repository, HTTPS and the project code/reference are trusted.
4. **Publisher authenticity:** no publisher signature/certificate has been verified. Matching the
   reference means matching the project-reviewed official-repository bytes; it is not independent
   cryptographic proof that OpenAI signed them. `publisher_signature_verified` is always false.

`verify_assets(directory)` remains a cheap size/config preflight. With `hashes=True`, it checks local
integrity. `trusted=True` additionally requires `hashes=True`, exact matching reference entries and
no extra root loader files; a .cache directory used by Hugging Face is permitted. Actual backend
loading, explicit CLI `models verify` and approved preparation require this stronger mode. Replacing
both config and self-generated manifest is therefore insufficient. Modified/third-party bundles
that passed the old integrity-only loader are deliberately rejected by the pinned real adapter.

The returned `verification` fields are recomputed; a manifest cannot assert success for itself:

```json
{
  "integrity": "sha256",
  "provenance": "manifest-claimed",
  "trusted_reference": "matched",
  "publisher_signature_verified": false
}
```

Without the stronger check, trusted_reference is `not-checked`. Without hash reading, integrity is
`size-only`. The CLI's legacy `verified: true` is retained for compatibility and means the explicit
checks succeeded; the accompanying fields define their scope. `models list` is a cheap availability
preflight, not proof of hash integrity, load success, accuracy or publisher authenticity.

Runtime still has the dependency risks described in [SECURITY.md](../SECURITY.md). Hash verification
is not a sandbox or a replacement for a patched runtime. This release does not protect against
concurrent file substitution after checking, or modification of the trusted code/reference itself.
