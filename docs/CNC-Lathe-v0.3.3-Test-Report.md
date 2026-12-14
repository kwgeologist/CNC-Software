# CNC Lathe CAD/CAM v0.3.3 Test Report

| Check | Result |
| --- | --- |
| Linux Qt | 176 passed, preserving the prior 173 tests |
| Windows x64 compatibility | 176 passed with Windows x64 Python under Wine. Final installer checks passed for clean installation, both shortcuts, installed launch, reinstall, v0.3.2 upgrade, settings and project retention, and uninstall. |
| Native Windows and physical cutting | Unverified |

New checks cover tool width and orientation preview updates, distinct tool solids for every supported type, cylindrical stock dimension updates, draft values in collapsed sections, the default 3D view, adaptive close-up tessellation, and synchronization of diagnostic selection with the corresponding remaining-stock frame. The prior 173 tests include CAD geometry, recoverable projects, machining, accessibility, interference and visualization invariance.

The 20-image visual audit inspected captured machining, simulation, stock setup, tool library and diagnostic views. The capture set includes each supported tool type and all five operation families. Facing, grooving and threading use separate offline examples. Roughing and finishing use the supplied spoke project. The spoke insert sensitivity results and existing limits are in the [visualization guide](CNC-Lathe-v0.3.3-Visualization-Guide.md).

The machining, stock-simulation and project model source files match the v0.3.2 release byte-for-byte. The tool and fixture graphics remain illustrative. Machine-ready G-code remains disabled.

The smaller installer ZIPs were reassembled with Windows cmd under Wine and matched Setup.exe byte-for-byte.
