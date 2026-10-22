# Local audio inspection and preparation — 0.4

This release processes audio without running an ASR model. No weights, tools or datasets are
downloaded automatically. Audio remains local. Pretrained Persian inference still has not been
validated, and M2 acceptance remains pending the user's deferred checkpoint decision.

## Commands that work in the prepared environment

From the repository root in PowerShell:

```powershell
.\.venv312\Scripts\persianasr.exe audio tools
.\.venv312\Scripts\persianasr.exe audio inspect --input examples/sample.wav
.\.venv312\Scripts\persianasr.exe audio prepare --input examples/sample.wav --output outputs/my-audio --config configs/audio-preparation.json
.\.venv312\Scripts\persianasr.exe audio inspect --input outputs/my-audio/prepared.wav
```

Choose a new output directory for each preparation. `prepared.wav` and `preparation.json` are created
there. The original file is read only. As with previous releases, `transcribe --backend mock` on the
prepared WAV tests the workflow and produces explicitly simulated text, not actual recognition.

For a fresh installation, use Python 3.12 for the pinned optional NumPy/SciPy environment:

```powershell
python -m pip install -e ".[dev,audio]"
```

The optional `audio` extra installs NumPy 1.26.4 and SciPy 1.13.1; it needs neither Torch nor a model
checkpoint. These dependencies already exist in this computer's .venv312. The lightweight core still
decodes PCM WAV without them. Related optional audio tests skip if their dependencies are absent.

## Inspection meaning

Inspection validates the PCM WAV and hashes the original file. Per-channel statistics include peak,
RMS, dBFS, DC offset and counts of samples at integer full-scale endpoints. Calculations use float64
in bounded blocks, with no downmix first; opposite stereo channels therefore do not vanish from the
inspection statistics. Source channels/rate/width/frame count/duration are retained.

Exact digital silence has zero RMS and `rms_dbfs: null`, avoiding fabricated finite values or JSON
Infinity. The fixed -45 dBFS threshold is an engineering advisory for low-level signals. Full-scale
endpoints suggest possible saturation but do not prove clipped/distorted speech. These statistics are
not VAD, noise/music detection, an ASR accuracy score or a guarantee of intelligibility. No automatic
denoising, volume normalization, silence removal or speech fabrication takes place.

## Native PCM WAV preparation (actually tested)

Input: uncompressed 8-bit unsigned or 16/24/32-bit signed PCM WAV, within configured source limits.
Output: one-channel signed 16-bit PCM WAV, default 16 kHz. Supported target rates are 8, 16, 22.05,
24, 44.1 and 48 kHz, selected explicitly in the preparation configuration.

Stereo/multichannel input uses an arithmetic mean. Different rates use SciPy resample_poly. Quantization
rounds to nearest even and saturates to the int16 interval; no dither is added. Samples outside the
target range are counted before saturation and reported, including possible resampling overshoot.
This count is not a claim that the original recording was clipped. Channel cancellation or nonzero
samples quantizing to digital silence are reported rather than hidden. Listen to converted material
before relying on it; this release does not establish transcription improvements from conversion.

Source and output SHA-256, input/output metadata, transformation choices, optional library versions
and warnings are stored in preparation.json. The sidecar preserves original-input provenance;
subsequent transcription sees the prepared WAV and does not automatically import its sidecar.
Source size/mtime changes during inspection/preparation cause a failure before publishing conversion.
This stability check is not protection against an adversary deliberately restoring filesystem timestamps.

Configured limits bound source bytes/duration/channels/rate and output bytes. Native output size is
checked before allocating the resampled waveform. Resampling duration may round upward by at most
one target sample. Over-limit recordings fail rather than being trimmed. Filesystem write failures can
leave a partial new directory; the program never deletes or overwrites existing user files.

## Optional FFmpeg route (not exercised on this computer)

`audio tools` currently reports FFmpeg and ffprobe absent. No binary was installed. To use an already
installed, trusted pair of executables, explicitly select this engine:

```powershell
.\.venv312\Scripts\persianasr.exe audio prepare --engine ffmpeg --input recording.flac --output outputs/converted --config configs/audio-preparation.json
```

Optional `--ffmpeg` / `--ffprobe` arguments accept executable paths; scripts are refused. Missing tools
produce a clear error, with no engine/model/device fallback. This integration is implemented and tested
with simulated subprocess responses, but actual codec execution remains unverified here.

The audited input list is WAV, MP3, FLAC and OGG only. M4A/MP4 and playlists are refused. The selected
demuxer is fixed from the accepted extension. Only the first audio stream (`a:0`) is selected; source
stream index is retained. Local-file/pipe protocols are constrained, paths are separate process arguments,
and `shell=False` prevents shell interpretation. Remote URLs/network paths are not accepted inputs.

Probe duration is labeled metadata, not a measured sample count. Converted duration comes from actual
PCM frames. FFmpeg's default channel matrix/resampler and int16 conversion are recorded distinctly
from the native method; equivalence is not assumed. A pre-quantization excess count is unavailable and
is null. Tool versions are recorded; stderr is suppressed and failures report the processing stage.

The raw PCM output guard is above the acceptance limit: reaching it yields an oversized-output failure,
never a successful truncated recording. Byte budgets, process timeouts and validation of returned PCM
constrain conversion. Probe output requests only selected stream/container fields. These controls are not
an operating-system sandbox or a proof against decoder vulnerabilities; use trusted updated binaries.

The argument choices follow official [FFmpeg CLI documentation](https://ffmpeg.org/ffmpeg.html),
[ffprobe documentation](https://ffmpeg.org/ffprobe.html) and
[protocol whitelist documentation](https://ffmpeg.org/ffmpeg-protocols.html). Published tool behavior
and simulated contract tests are separate from local integration evidence.

## Verification evidence

- 190 default tests passed; 9 optional tests deselected.
- Two actual media-tool integration tests skipped because FFmpeg/ffprobe are not installed.
- Nine initial signal tests passed before conversion was added; they cover silence/full-scale values
  for all four PCM widths and stereo statistics before downmix.
- Native conversions verify 8 kHz stereo to 16 kHz mono across all widths, exact same-rate PCM16
  preservation, silence, channel cancellation, source/output hashes, limits and source-change rejection.
- Subprocess contract tests verify argument isolation, timeouts, missing tools, malformed metadata,
  first-stream selection and refusal of oversized/odd/empty PCM. They are not actual MP3/FLAC tests.
- Ruff check/format and dependency compatibility were checked. No ASR inference or model benchmark
  was run; earlier inference tests were not repeated because the ASR adapter was unchanged.

Run actual tool tests only once the binaries are available:

```powershell
.\.venv312\Scripts\python.exe -m pytest -q -m media_tools -rs
```

Their fixtures are generated locally and contain no speech/personal recordings. Successful integration
in a future environment should be recorded separately, including binary versions and codec behavior.
