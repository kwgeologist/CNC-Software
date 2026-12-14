# CNC Lathe CAD/CAM v0.3.4 Test Report

| Check | Result |
| --- | --- |
| Linux Qt | 179 tests passed, retaining the prior 176 |
| Windows x64 compatibility | 179 tests passed with Windows x64 Python under Wine. Clean installation, both shortcuts, installed launch, reinstall, v0.3.3 upgrade, settings and project retention, and uninstall passed. |
| Native Windows and physical machining | Unverified |

The new tests verify that all 14 contact-sheet glyphs are cropped through the existing operation and playback icon entry points, that the original PNG bytes survive local import, and that an invalid replacement leaves the existing sheet intact. Synthetic pixel markers verify crop order and pixel preservation. A separate test checks the bundled original against GitHub’s asset SHA-256 and verifies that all fourteen shipped glyphs load.

The visual audit covered live Machining and Tool Library captures, 2D and 3D Simulation, zoomed tooling, facing, grooving, threading, stock setup and diagnostic inspection. The revised versioned contact sheet uses crops of the original PNG. The engineering plates use configured values and are schematic. The machining engine, stock simulation, and project model match v0.3.3 byte-for-byte. Machine-ready G-code export remains disabled.

The clean-install and reinstall checks verified the installed original PNG against the SHA-256 recorded by GitHub for the draft release asset. The split download was reassembled under Wine and matched Setup.exe byte-for-byte.
