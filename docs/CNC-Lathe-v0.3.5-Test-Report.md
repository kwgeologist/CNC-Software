# CNC Lathe CAD/CAM v0.3.5 Test Report

| Check | Result |
| --- | --- |
| Linux Qt | 187 passed |
| Windows x64 Python under Wine | 187 passed |
| Windows installer under Wine | Clean installation, both shortcuts, launch, reinstall, v0.3.4 upgrade, settings and project retention, and uninstall passed |
| Native Windows and physical machine testing | Unverified |

The new tests cover canvas activation without a default preview or commit, Apply and Cancel, Escape, single-click selection at three zoom levels, multiple and window selection, existing rectangle and curve parameters, in-place Apply, mouse resizing, keyboard movement, undo/redo, rounded rectangle recovery and save/reopen. The existing suites exercise direct drawing and preserve the prior 179 regressions.

The Drawing screenshot audit includes a clean creation panel, freehand dimension feedback, newly selected geometry, in-place numerical Apply and circle parameters. The machining engine, stock simulation and project data model are unchanged from v0.3.4. Machine-ready export remains disabled.

See the [Windows architecture and security report](CNC-Lathe-v0.3.5-Windows-Compatibility.md) for environment limitations, the x86 runtime blocker and the separate security findings.

The audit verified 100 PE images as AMD64. All eight independently extractable portable parts passed checksum checks and the extracted executable passed the application smoke test under Wine.
