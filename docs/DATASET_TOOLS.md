# Local dataset bundles and overlap audits — 0.5

These commands build and inspect local PCM WAV/reference manifests without ASR, model weights,
network access, NumPy, Torch or FFmpeg. M2 real inference and M4 two-model benchmarking remain
incomplete. Dataset commands themselves do not download or run models. The separately authorized
checkpoint download is recorded in `MODEL_DOWNLOAD_STATUS.md`.

## Working demonstration

From the repository root in PowerShell:

```powershell
.\.venv312\Scripts\persianasr.exe dataset build --catalog examples/dataset-catalog.json --output outputs/my-dataset
.\.venv312\Scripts\persianasr.exe dataset audit --manifests outputs/my-dataset/manifest.jsonl --output outputs/my-dataset-audit
.\.venv312\Scripts\persianasr.exe evaluate --manifest outputs/my-dataset/manifest.jsonl --predictions examples/dataset-predictions.json --output outputs/my-dataset-scores --allow-synthetic --verify-audio
```

Each output directory must be new. The provided audio is the original generated tone, not recorded
speech. Its reference and supplied hypothetical prediction are empty; this tests file identity,
manifest compatibility and arithmetic only. No model predicted those strings. A resulting zero error
count is not a measured ASR accuracy result. Synthetic labels remain explicit in the scoring report.

## Build a bundle from your files

A UTF-8 JSON catalog is stored beside its audio directory. For example:

```json
{
  "schema_version":"1.0",
  "dataset":"my-persian-evaluation",
  "dataset_version":"v1",
  "data_kind":"recordings",
  "license":"the actual applicable terms, or unknown",
  "usage_basis":"the actual source/consent basis, or unknown",
  "samples":[
    {"sample_id":"lecture-001","audio_source":"clips/001.wav","reference":"متن مرجع واقعی","split":"test","domain":"lecture"}
  ]
}
```

These are field examples, not actual consent/license claims. Use `synthetic-fixture` for synthetic
software data and `unknown` when the source type is unknown. License and usage basis are supplied
declarations copied to the descriptor; software does not authenticate them or grant redistribution
rights. References are human-provided; the tool does not determine what was spoken.

Build requires nonempty, bounded input and unique catalog IDs. Audio paths must be relative to the
catalog directory; absolute, drive and parent-traversal paths are rejected. Resolved paths must remain
inside that local directory, including through symlinks/junctions. The source WAV is decoded and its
file SHA-256, measured duration, channels, sample rate, sample width and frame count are recorded.

The output contains:

```text
audio/000000-<hash-prefix>.wav   exact byte copies, generated safe names
manifest.jsonl                 ReferenceSample records understood by evaluate
dataset.json                   dataset/version/type/declarations and catalog/manifest hashes
audit.json                     detailed file/PCM/text findings and verification facts
REPORT.md                      concise human-readable audit status
```

All catalog rows are retained, even when duplicates are detected. Original reference text and source
files remain unchanged. Copies are rehashed; if a source changes between verification and copying,
no complete manifest/audit is published. A partially copied new directory can remain on such a failure
or a filesystem error. Existing directories/files are never overwritten, merged or cleaned up.

There is no automatic split assignment, speaker grouping or filtering of difficult samples. Supply
fixed split labels explicitly. Corpus versions and labels are declarations, not evidence of independence.

## Audit existing manifests together

```powershell
.\.venv312\Scripts\persianasr.exe dataset audit --manifests train/manifest.jsonl dev/manifest.jsonl test/manifest.jsonl --output outputs/overlap-review
```

The auditor uses the existing strict reference JSONL schema. Each manifest's relative audio paths
resolve from that manifest's directory. It opens all referenced local PCM WAVs, checks declared hashes
and durations (within one sample), and calculates actual fingerprints. Source manifest hashes are
recorded. Input order is identified by zero-based `manifest_index`, records by zero-based
`record_index` ignoring blank JSONL lines. Text-only records are reported as missing audio metadata.

Malformed JSON/schema, path containment, resource-limit and source-stability failures abort before
publishing reports. Missing/corrupted audio and identity/duration mismatches are ordinary audit
findings, so other valid records can still be checked and a reviewable report written.

## Findings and meanings

| Finding | Severity | What it establishes |
| --- | --- | --- |
| duplicate_sample_id | Error | IDs collide within/across the supplied manifests |
| duplicate_file | Error | Actual file bytes have the same SHA-256 |
| duplicate_pcm | Error | Different file bytes decode to identical PCM with the same rate/channels/width |
| repeated_reference | Warning | Nonempty normalized reference text repeats across different declared split labels |
| missing_audio / audio_unreadable | Error | Audio metadata or a usable referenced PCM WAV is unavailable |
| audio_hash_mismatch / audio_duration_mismatch | Error | Local bytes/duration disagree with manifest metadata |

Identical file-byte groups are not redundantly reported as PCM groups unless the PCM group also
contains a different file representation. `cross_split` compares supplied split strings exactly; it
does not infer training history. Findings identify every member. Counts refer to findings/groups,
not a count of unique affected samples. Repeated text may be legitimate speech by different speakers
and is never silently discarded or automatically judged to be audio leakage.

The `persianasr-pcm-v1` fingerprint hashes a version tag, sample rate, channel count, PCM width and
decoded PCM bytes. It ignores irrelevant WAV header metadata. Resampling, different quantization,
channel changes, lossy compression and near-duplicate recordings can evade this exact check. It is
not perceptual fingerprinting, speaker recognition or a proof that no training leakage exists.

The evaluator also rejects repeated PCM identities when `evaluate --verify-audio` is used, including
different WAV headers. Without that flag it does not open audio: only declared file-hash duplicates
are rejected. Audits are a separate review tool, not a hidden certification of benchmark results.

## Exit codes and resource controls

- **0:** operation finished and no structural error finding was detected; review warnings separately.
- **3:** reports/bundle were written, but structural errors were found. Review audit.json before use.
- **2:** invalid input, resource failure, unsafe path, unreadable build source or operational failure.

Code 3 deliberately preserves a reviewable manifest with all rows. Do not ignore it in scripts. A
normal evaluator refuses duplicate file hashes; PCM duplicates require its explicit audio verification.
`structural_checks_passed` does not certify spoken references, usage rights or training independence;
those unverified aspects remain false in the audit metadata.

Defaults: 10 MiB per catalog/manifest, 10,000 combined samples, 20,000 reference characters per row,
512 MiB combined referenced/copied audio, 10,000 findings; each WAV also has the existing 100 MiB,
one-hour, two-channel, 192 kHz limits. Repeated references to a file count repeatedly toward the byte
budget, matching bundle copy space. Override explicitly with `--limits configs/dataset-limits.json`.
Active limits, normalizer policy, fingerprint version and package version are recorded in each audit.
No near-duplicate all-pairs search or randomized partitioning takes place.

## Validation and current limits

Version 0.5 default suite: **213 passed, 9 optional tests deselected**. New coverage includes portable
copies/hashes, unchanged raw text, cross-set overlap, valid header-only differences, PCM interpretation,
duplicate IDs, duration/hash mismatches, missing/corrupted files, path/resource limits, refusal to
overwrite, changed-source copy failure, CLI exit status and the build/audit/evaluate chain. Ruff checks
passed. A missing import in a newly added CLI integration test was corrected before the final rerun.

No real dataset was downloaded, no model ran, and no dependency/tool installation was needed for
these features. Catalog and limits JSON schemas are supplied as `dataset-catalog.schema.json` and
`dataset-limits.schema.json`. Future research still needs verified licensed/consented Persian speech,
independent references, appropriate speaker/source partitioning and actual model predictions.
