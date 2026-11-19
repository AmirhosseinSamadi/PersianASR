# PersianASR Studio — Phase 9B-3 playground

Three independent vanilla HTML/CSS layouts. Start with [index.html](index.html).
Design decision and screenshot gallery: [DESIGN_REVIEW.md](DESIGN_REVIEW.md).

From `D:\PersianASR`, preview with:

```powershell
.venv312/Scripts/python.exe -m http.server 8913 --bind 127.0.0.1 --directory design/explorations/phase9b
```

Open [the comparison launcher](http://127.0.0.1:8913/index.html), then A, B or C.
The HTML files can also be opened directly. Clipboard availability depends on the
browser; a manual copy dialog is the fallback. Serving on loopback is recommended.
Stop the preview with Ctrl+C. No dependency installation or build is required.

All text, times and history entries are synthetic. `tone.wav` is a generated
144-second quiet beep/silence track, unrelated to the transcript. The B waveform
is explicitly schematic. No production scripts, APIs, local storage, microphone,
inference, models or GPU are used. Edits disappear on reload/close; the status says so.

Shared `base.css` and `prototype.js` provide palette, native controls, in-memory
editing/search/selection, playback of the local tone track, copy, fixture download,
and native modal dialogs. Each direction has its own HTML and layout stylesheet.
History rows only demonstrate presentation and acknowledge that no session loads.
TXT/JSON downloads contain synthetic in-memory edits. SRT/VTT is disabled with an
adjacent reason. This is a design playground, not a substitute application.

`build_prototypes.py` regenerates the three HTML files and generates the tone file
only if absent. It writes exclusively into this folder. `verify_artifacts.py`
checks HTML links/labels, screenshot sizes, palette contrast and the 220-file
baseline. Browser evidence is stored in the JSON files beside this README.

No production redesign is integrated or approved by these artifacts.
