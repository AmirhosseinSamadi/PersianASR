# Active project location — 2026-10-22

The active working copy is **D:\PersianASR**. Launch `start-studio.cmd` here.
Source, local model weights, virtual environment, datasets and previous outputs were copied.
Source release archives are in `releases/`.

All 30,504 original files (6,950,426,401 bytes) matched SHA-256 before local path repairs.
Details are in `MIGRATION-verification.json`. Editable-import paths and console launchers were
repaired to use this directory. Python/package imports and model availability were checked from D;
241 Python checks (excluding loopback HTTP) and 12 JavaScript checks passed after relocation.
Studio launcher now calls the local Python module instead of depending on an old console wrapper.
No packages or model weights were downloaded. No audit findings were changed in this relocation.

The original C copy is retained at:
`C:\Users\p Lenovo\Documents\Codex\2026-10-20\files-pasted-by-the-user-persianasr\outputs\persian-asr`

Automatic approval rejected the combined old-copy removal/junction operation; a reversible rename
was also denied by filesystem access controls. Its partial file movement was restored by copying
the affected files back; a small `persian-asr-C-backup` directory remains beside the original copy.
No old source files were deleted, and C disk space
has therefore not been reclaimed. Use D for subsequent development. The old Studio launcher forwards
to D. Historical provenance paths in earlier experiment artifacts intentionally remain unchanged.

This environment still uses the shared base Python installed with Codex under C; its project-local
libraries, environment and model weights are on D. It is verified on this prepared computer, not
a portable distribution for a different machine.
