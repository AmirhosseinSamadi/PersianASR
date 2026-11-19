# Runtime security notes — reviewed 2026-10-22

## Scope and residual risk

The reference runtime retains Transformers **4.57.6** for the existing CPU Whisper contract.
It is inside the affected ranges of the selected advisories below. This milestone does **not**
claim that the dependency is patched, that this list is exhaustive, or that arbitrary model
directories are safe. The project is a local single-user development preview.

| Advisory | Reported fix | Project loading-path assessment |
|---|---|---|
| [CVE-2026-4372](https://github.com/advisories/GHSA-29pf-2h5f-8g72) | >=5.3.0 | Config-controlled attention/kernel loading is relevant to the model-initialization trust boundary; naming a Whisper class and using offline flags alone is insufficient evidence of safety. |
| [CVE-2026-5241](https://github.com/advisories/GHSA-fgcw-684q-jj6r) | >=5.5.0 | The nested LightGlue AutoModel path is not called by the named Whisper adapter. No generic AutoModel dispatch is exposed. |
| [CVE-2026-9856](https://github.com/advisories/GHSA-xrqw-3rrv-vx5w) | >=5.10.0 | Production transcription never saves a tokenizer/processor or accepts chat templates. The optional untrained test saves a generated model only. |

The [upstream config fix](https://github.com/huggingface/transformers/commit/a7f8e7ff37d87d1a1a0c8cf607971c607741452f)
filters internal config fields and restricts kernel loading. No compatible 4.x patched release is
identified by these advisories. A >=5.10.0 candidate would cross a major-version boundary and change
Hub/tokenizer dependencies; it has not been installed or certified in this milestone. No local
vendored patch or silent runtime substitution is applied.

Inspection of installed 4.57.6 source confirms that configuration accepts additional attributes
via setattr, and PreTrainedModel initialization calls the attention-implementation dispatcher,
including the Hub kernel branch. Whisper inherits this initialization; it is not categorically
outside that boundary. In the fresh reference installation the optional `kernels` package is
absent, and that branch raises ImportError before importing kernels. This is another current
environment restriction, not a patch or guarantee for installations that add packages later.

## Narrow defenses in this adapter

Before calling any Transformers loader, runtime verifies all ten selected asset files against both
the bundle's integrity manifest and an independently packaged, pinned-repository SHA-256 reference.
Forging config bytes and the adjacent manifest together fails this second check. Extra root loader
inputs (for example processor_config.json/tokenizer.json/Python modules) are rejected; only the
selected files, manifest and Hub's .cache metadata directory are permitted. Both loader calls use
`local_files_only=True` and explicitly `trust_remote_code=False`; weights use Safetensors.

These checks reduce exposure to substituted configs in the supported pinned bundle. They do not
patch Transformers, constrain every possible dependency behavior, eliminate filesystem races
between checking and loading, or protect a compromised code installation/trust reference. Do not
replace model files while loading. A malicious upload-to-code-execution path has not been proven
by this review; WAV uploads are not accepted as model bundles.

## Required follow-up

Before broader distribution, validate a current patched runtime in a separate clean environment:
imports, random-weight local save/load/generation, existing pretrained weight loading, Persian text
and timestamp/no-alignment contracts, saved-output regression, and dependency/advisory scan. Review
the complete transitive environment, not just these three advisories. Until then F07 is partially
resolved through reviewed boundaries/documentation, with the vulnerable version explicitly retained.

Local HTTP binding, upload controls and on-disk retention are unchanged. Do not expose Studio as a
public service. No dependency security claim establishes Persian ASR quality.
