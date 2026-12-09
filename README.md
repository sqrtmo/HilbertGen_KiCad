# HilbertGen_KiCad
Hilbert curve generator plugin for KiCad

The plugin aims to make PCB heaters easier and faster to develop.
At this point it is able to make only square shaped patterns.
Code is based on: https://www.youtube.com/watch?v=dSK-MW-zuAc

It draws the pattern on F.Cu (optionally with rounded corners and assigned to a net),
a frame on User.Drawings, and a label on User.Comments with the trace length,
resistance, current and power. It warns when the gap between runs is below the
IPC-2221 clearance for the working voltage.

# Requirements
- KiCad 10.0 or newer
- The KiCad API server enabled: **Preferences > Plugins > Enable KiCad API**

This plugin uses the KiCad IPC API ([kicad-python](https://docs.kicad.org/kicad-python/)).
On first use KiCad creates a Python environment for it and installs `kicad-python`
and `wxPython`, so the toolbar button can take a minute to appear.

# Installation
**Plugin and Content Manager (recommended):** in KiCad open *Plugin and Content Manager*,
search for "Hilbert Curve Generator" and install it.

**From a zip:** download `HilbertGen-x.y.z.zip` from the GitHub releases page, then in the
Plugin and Content Manager click *Install from File...* and select the zip.

**Manually:** copy this folder to `Documents/KiCad/10.0/plugins/` (note: `plugins`,
not `scripting/plugins`).

# Building the package
```
./build.sh
```
creates `dist/HilbertGen-<version>.zip` and prints the sha256 and sizes needed for the
KiCad addons repository.

# Troubleshooting
If the plugin fails, the error is written to `HilbertGen.log` in the system temp folder.

# License
MIT, see [LICENSE](LICENSE).

# todo
Add pattern edge fillets
